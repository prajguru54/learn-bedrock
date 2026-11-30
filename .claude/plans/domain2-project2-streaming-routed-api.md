# Plan: Domain 2 / Project 2 — genai-api-gateway-service

**Status:** Draft. No code or AWS resources created. Awaiting approval to start M1.  
**Study guide source:** `docs/domain/aip-c01-domain2-study-guide.html` → "Project 2: A streaming, resilient, routed GenAI API"  
**Build after:** Chapters 2 to 4 (Tasks 2.2, 2.3 gateway ideas, 2.4)  
**Format reference:** `.claude/plans/domain1-project1-genai-model-gateway.md`, `.claude/plans/domain1-project2-doc-knowledge-platform.md`  
**Effort (study guide):** 2–3 weeks. M1–M3 give a local streaming app. Every later milestone is an increment. This is the largest Domain 2 project.

---

## Decisions (proposed defaults — change any before M1)

| # | Question | Default |
|---|---|---|
| 1 | Region | `ap-southeast-2`. **M1 preflight** confirms API Gateway response streaming and Lambda streaming exist there. |
| 2 | Streaming fallback | If REST API streaming + Lambda Web Adapter misbehaves: (a) Lambda function URL with response streaming (loses usage plans on that path), or (b) Node.js handler. Decide at M4 only if needed. |
| 3 | IaC | CDK (Python). Hand-built first, codified in M8. |
| 4 | Python | 3.12. Chat app is a container image (Lambda Web Adapter). |
| 5 | Relation to Domain 1 P1 | The router here is a **new, small** module. Do not import code from `genai-model-gateway` (AGENTS.md: projects independent). Reuse the ideas, not the files. |
| 6 | Tests | Unit tests for router/fallback with a fake client (the guide asks for them). No tests for infra. |
| 7 | Prompts | 30 sample prompts (10 simple, 10 hard, 10 in between), synthetic. |

---

## Problem statement

A company rolls out an internal assistant to three client kinds: a **web chat**, a **nightly report script**, and a **partner integration**. Version 1 called the largest model for everything from one Lambda. Symptoms:

- Chat feels dead for ten seconds before text appears.
- The report script fails whenever it sends more than a handful of requests at once.
- A throttling spell became an afternoon of error pages.
- "What is the holiday policy?" costs as much as a legal analysis.

Requirements:
1. Chat shows first words within a couple of seconds and streams to the end.
2. Report jobs are accepted at once, run in the background at a controlled pace, fetched later. A bad job does not block others.
3. Each request routes to a small or large model by simple rules; the route is logged.
4. Each client has its own rate and daily quota; a malformed request never reaches a model.
5. When the primary fails or throttles, the user gets the next rung of a fallback ladder or a clear "we saved your request".
6. One trace shows where a slow request spent time.

---

## Exam skills practiced

| Skill | Description | Where practiced |
|---|---|---|
| 2.2.1 | Lambda on-demand vs Provisioned Throughput (written comparison from your numbers) | M1 |
| 2.2.3 | Router and fallback send simple requests to a small model | M2, M8 |
| 2.4.1 | Sync chat + SQS job API, request validation | M4, M5 |
| 2.4.2 | Token streaming through API Gateway | M3, M4 |
| 2.4.3 | SDK retries, usage plans, fallback ladder, X-Ray | M6, M7, M8 |
| 2.4.4 | Content-based routing with logged routes | M2, M8 |
| 2.5.1 | Streaming, token limits, timeouts | M3, M4, M7 |

Not built here (cover by reading/paper): WebSockets, Amplify, OpenAPI sketch (stretch), token budgeting snippet.

---

## Architecture

```
Web chat ──POST /chat──┐
Report script ─POST /jobs─┤► API Gateway REST API
Partner app ──POST /chat──┘    (API key, usage plan, request validator, X-Ray)
        │ /chat: Lambda proxy, response streaming
        ▼
 Chat Lambda (FastAPI + Lambda Web Adapter): router → ConverseStream → fallback ladder
        │
        ▼
 Bedrock: small model | large model | cross-Region fallback profile

 /jobs: API GW AWS integration ──► SQS job queue (+DLQ) ──► Worker Lambda (max concurrency cap)
                                                                  │ router + Converse
                                                                  ▼
                                                        DynamoDB job status + result
 GET /jobs/{id} ─► Status Lambda ─► DynamoDB

 Both paths log: client, route, rung, input/output tokens, latency → CloudWatch metrics + X-Ray
```

Two paths share one **router module**. The usage plan sits in front of everything, so a partner over its rate gets a 429 from API Gateway before touching model quota.

---

## Repo layout (follows AGENTS.md)

```
genai-api-gateway-service/
├── pyproject.toml / uv.lock / .python-version / .venv/
├── src/genai_api_gateway_service/
│   ├── router.py        ← classify(), pick_model(), next_rung()
│   ├── fallback.py      ← ladder: model → fallback model → "saved request"
│   ├── chat_app.py      ← FastAPI /chat with StreamingResponse
│   ├── worker.py        ← SQS worker, partial batch response
│   ├── status.py        ← GET /jobs/{id}
│   ├── telemetry.py     ← structured logs + per-client metrics
│   └── models.py
├── tests/               ← test_router.py, test_fallback.py (fake client)
├── scripts/             ← baseline.py, load_partner.py, send_jobs.py
├── eval/prompts.json    ← 30 prompts
├── infra/               ← CDK (Python)
├── Dockerfile           ← includes Lambda Web Adapter
├── docs/design-note.md
└── README.md
```

---

## Tech stack

| Piece | Choice | Why |
|---|---|---|
| Front door | API Gateway **REST** API + validator + API keys + usage plans | Only REST has usage plans, validators and response streaming together |
| Chat compute | FastAPI on Lambda, Lambda Web Adapter, `StreamingResponse` | Python route to streaming; same app runs locally |
| Streaming integration | Response transfer mode `STREAM`, `AWS_LWA_INVOKE_MODE=response_stream` | Keeps auth/throttling on the streamed route |
| Jobs | SQS + DLQ + worker Lambda, max concurrency on mapping | Cap keeps you under model quota |
| Retries | botocore `standard` mode, **one** retry layer | Avoids retry multiplication |
| Observability | X-Ray, structured logs (route, rung), per-client metrics | One trace per request |
| State | DynamoDB job table | Status endpoint needs somewhere to look |

---

## Milestones

### Milestone 1 — Design note, baseline, Provisioned Throughput comparison
**Exam skills:** 2.2.1, 2.2.3  
**AWS cost:** cents (30 prompts on the large model)

#### Why this matters — a concrete scenario
Finance asks why the holiday-policy question costs as much as a legal analysis. Without a baseline (cost and time-to-first-token per prompt on the large model) you can't show the routed system is cheaper. You also can't answer "should we buy Provisioned Throughput?" without your own traffic numbers.

#### How it works
```
eval/prompts.json (30) ──► baseline.py ──► ConverseStream on large model
     records per prompt: input/output tokens, cost, time-to-first-token (TTFT), total latency
     ──► docs/baseline.md   (the number to beat)

PT comparison: on-demand monthly cost at your volume
   vs  model units × hourly price × hours committed   → half-page verdict
```

#### What changes
| File | What changes |
|---|---|
| `eval/prompts.json` | New. 10 simple / 10 in between / 10 hard |
| `scripts/baseline.py` | New. Records cost and TTFT |
| `docs/design-note.md` | New. Clients, limits, models, ladder, TTFT target |
| `docs/provisioned-throughput.md` | New. Half page, with your numbers |

#### Implementation checklist
1. `uv init`, pin 3.12, `uv add boto3 fastapi uvicorn`.
2. Preflight: model access (small, large, cross-Region profile); streaming support in Region.
3. Write prompts and the baseline script.
4. Write design note and PT comparison; check current pricing pages first.

**Checkpoint:** At what steady traffic would PT beat on-demand, and why does a nightly job not qualify?

---

### Milestone 2 — Router and fallback, tested locally
**Exam skills:** 2.2.3, 2.4.3, 2.4.4  
**AWS cost:** $0 (fake client)

#### Why this matters — a concrete scenario
At 3 PM the primary model throttles. Without a ladder, users see errors. But a **validation error** (empty prompt) must *not* fall through to the next model, or you pay for three failures of the same bad input.

#### How it works
```
classify(prompt) → "simple" | "hard"      (length, keywords like "analyze", "contract")
pick_model(class) → small | large
fallback chain:  primary ─throttle/5xx─► fallback profile ─fail─► "saved your request"
                 ValidationException ─► raise immediately (no fall-through)
logged: {client, route, rung, tokens, latency}
```

#### What changes
| File | What changes |
|---|---|
| `router.py`, `fallback.py`, `telemetry.py` | New |
| `tests/test_router.py`, `tests/test_fallback.py` | New. Simple→small; throttle→next rung; validation→no fall-through |

#### Implementation checklist
1. Pure functions, model IDs from env/config (not hard-coded in logic).
2. Fake Bedrock client raising `ThrottlingException`.
3. Tests as listed.
4. Retry rule: botocore `standard` retries are the **only** retry layer; the ladder moves to the next rung, it doesn't retry the same one.

**Checkpoint:** Why can retries at three layers turn one throttle into dozens of calls?

---

### Milestone 3 — Streaming chat app, local
**Exam skills:** 2.4.2, 2.5.1  
**AWS cost:** cents

#### Why this matters — a concrete scenario
"Dead for ten seconds" is a **time-to-first-token** problem, not a latency problem. Streaming doesn't make the model faster; it makes the first word appear sooner.

#### How it works
```
POST /chat {prompt, client_id}
  router → ConverseStream → for each contentBlockDelta: yield "data: {...}\n\n"   (SSE)
  mid-stream failure → yield "event: error\ndata: {...}\n\n" and close
curl --no-buffer shows tokens arriving progressively
```

#### What changes
| File | What changes |
|---|---|
| `chat_app.py` | New. `/chat`, `/health` |
| `docs/baseline.md` | Add local TTFT row |

#### Implementation checklist
1. FastAPI `StreamingResponse` with an async generator over `converse_stream`.
2. Required `maxTokens`; reject empty prompt in Pydantic.
3. `curl --no-buffer -N -X POST localhost:8000/chat ...`; record TTFT.
4. Force an error mid-stream; confirm the error event.

---

### Milestone 4 — Deploy the chat path
**Exam skills:** 2.4.1, 2.4.2, 2.5.1  
**AWS cost:** Lambda/API Gateway pennies; check API Gateway streaming pricing

#### Why this matters — a concrete scenario
Streaming works on your laptop and buffers in production because one hop (API Gateway integration mode, Lambda invoke mode) isn't streaming. You only know by testing the **real URL**, not the Lambda console.

#### How it works
```
Docker image = app + Lambda Web Adapter (AWS_LWA_INVOKE_MODE=response_stream)
ECR ──► Lambda (container) ──► API Gateway REST: integration "Lambda proxy",
        response transfer mode STREAM, streaming Lambda URI (…/response-streaming-invocations)
Request validator + model: reject empty prompt / oversized prompt / unknown field with 400
```

#### What changes
| File | What changes |
|---|---|
| `Dockerfile` | New. Web Adapter layer |
| AWS | ECR repo, Lambda, REST API, request model/validator |

#### AWS resources
- Console: **ECR → Create repository** `gas-chat` → push (view **Push commands**). **Lambda → Create function → Container image**. **API Gateway → Create API → REST API → Build** → resource `/chat` POST → integration Lambda proxy → **Integration request → Response transfer mode: Stream** → **Models** + **Request validator: Validate body**.
- CLI:
  ```bash
  aws ecr create-repository --repository-name gas-chat
  docker build -t gas-chat . && docker tag gas-chat $ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/gas-chat:v1
  aws ecr get-login-password | docker login --username AWS --password-stdin $ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com
  docker push $ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/gas-chat:v1
  aws lambda create-function --function-name gas-chat --package-type Image \
    --code ImageUri=...:v1 --role <role-arn> --timeout 120 --memory-size 1024
  ```
  API Gateway CLI steps are long; use console first, codify in M8. Confirm current streaming flags with `aws apigateway help`.

#### Implementation checklist
1. Build/push image; create function (IAM: `bedrock:InvokeModelWithResponseStream` on specific model ARNs).
2. Create REST API, validator, deploy stage.
3. Test through the real URL with `curl --no-buffer`.
4. 400 tests: empty, oversized, unknown field; confirm no Lambda log line.

**Checkpoint:** Which hop buffers if you forget `response_stream`?

---

### Milestone 5 — Job path (SQS)
**Exam skill:** 2.4.1  
**AWS cost:** negligible

#### Why this matters — a concrete scenario
The report script sends 200 requests at once; the model quota allows 10 concurrent. Synchronous calls fail. A queue plus **capped worker concurrency** turns a burst into a steady drain, and poison messages go to a DLQ instead of looping forever.

#### How it works
```
POST /jobs ──API GW AWS integration──► SQS (visibility timeout ≥ 6× worker timeout, DLQ after 3 receives)
SQS ──event source mapping (maximumConcurrency=N, batch, ReportBatchItemFailures)──► Worker Lambda
   success → DynamoDB {job_id, status: done, result}
   failure of one record → returned in batchItemFailures → only that message retries
GET /jobs/{id} → Status Lambda → DynamoDB
```

#### What changes
| File | What changes |
|---|---|
| `worker.py`, `status.py` | New |
| AWS | SQS queue + DLQ, worker/status Lambdas, `jobs` DynamoDB table, API resources `/jobs`, `/jobs/{id}` |
| `scripts/send_jobs.py` | New. 200 jobs, 3 poison |

#### AWS resources
- Console: **SQS → Create queue → Standard** `gas-jobs`, **Visibility timeout** (≥ 6× worker timeout), **Dead-letter queue → Enabled → Maximum receives 3**. **Lambda → worker → Add trigger → SQS → Report batch item failures ✓ → Maximum concurrency N**.
- CLI:
  ```bash
  aws sqs create-queue --queue-name gas-jobs-dlq
  aws sqs create-queue --queue-name gas-jobs --attributes '{"VisibilityTimeout":"180","RedrivePolicy":"{\"deadLetterTargetArn\":\"<dlq-arn>\",\"maxReceiveCount\":\"3\"}"}'
  aws lambda create-event-source-mapping --function-name gas-worker --event-source-arn <queue-arn> \
    --batch-size 5 --function-response-types ReportBatchItemFailures \
    --scaling-config MaximumConcurrency=5
  ```

#### Implementation checklist
1. Worker with partial batch response.
2. Send 200 jobs (3 poison); expect 197 done, 3 in DLQ, quota never exceeded.
3. Status endpoint returns pending/done/failed.

**Checkpoint:** Why must visibility timeout exceed the function timeout?

---

### Milestone 6 — Clients and limits
**Exam skill:** 2.4.3  
**AWS cost:** $0

#### Why this matters — a concrete scenario
The partner app has a bug and loops. Without per-client limits it eats the web chat's model quota. A usage plan gives each client its own rate, burst and daily quota, enforced **before** Lambda or Bedrock are touched.

#### How it works
```
x-api-key → usage plan (web: 20 rps/ report: 5 rps / partner: 2 rps + 1000/day quota)
over limit → 429 from API Gateway (no Lambda invoke, no model tokens)
```

#### What changes
| File | What changes |
|---|---|
| AWS | 3 usage plans, 3 API keys, methods require API key |
| `scripts/load_partner.py` | New |

#### Implementation checklist
1. Console: **API Gateway → Usage plans → Create** ×3 → add stage → **API keys → Create**. CLI: `aws apigateway create-usage-plan`, `create-api-key`, `create-usage-plan-key`.
2. Hammer as partner; observe 429s while web still streams.

**Checkpoint:** Why is an API key not authentication?

---

### Milestone 7 — Resilience drill
**Exam skills:** 2.4.3, 2.5.1  
**AWS cost:** cents

#### Why this matters — a concrete scenario
You find out the ladder is broken during a real outage. A drill (break the primary on purpose) finds it on a Tuesday.

#### How it works
```
primary (role denied or injected ThrottlingException) ─► fallback profile answers, response marked degraded:true
fallback also fails ─► {"degraded":true,"message":"we saved your request"} + job enqueued
retry counting: confirm only ONE layer retries (log attempt counts)
```

#### What changes
| File | What changes |
|---|---|
| `fallback.py`, `chat_app.py` | `degraded` flag; "saved request" path enqueues a job |
| `docs/resilience-drill.md` | New. What you broke, what users saw |

#### Implementation checklist
1. Break primary via IAM deny on that model ARN (temporary).
2. Verify rung 2, then rung 3.
3. Confirm total Bedrock attempts per request is bounded.

---

### Milestone 8 — Observability, cost, IaC, comparison
**Exam skills:** 2.4.3, 2.4.4, 2.2.3  
**AWS cost:** X-Ray/CloudWatch small

#### Why this matters — a concrete scenario
A request takes 9 seconds. Is it API Gateway, cold start, the model, or the fallback? One trace answers it; without it you guess.

#### How it works
```
X-Ray active tracing on stage + Lambdas; annotate trace: route, rung, client
Metrics (per client): tokens in/out; dashboard: p95 TTFT, share per route, degraded share, tokens per client
re-run 30 prompts → compare cost and TTFT with baseline.md
```

#### What changes
| File | What changes |
|---|---|
| `telemetry.py` | X-Ray annotations, EMF metrics |
| `infra/` | CDK for everything (API, queue, Lambdas, plans, dashboard, alarm) |
| `docs/results.md` | Routed vs baseline table |

#### Implementation checklist
1. Enable tracing (Console: stage → **Logs and tracing → X-Ray**; Lambda → **Monitoring → Active tracing**).
2. Dashboard, alarm on tokens per client.
3. `cdk deploy`; re-run prompts; write results.
4. Open one trace; name the dominant segment.

---

### Milestone 9 — Cleanup and written follow-ups
`cdk destroy`. Delete ECR images. Write: half page "Lambda vs Fargate at 10× traffic" (stretch), OpenAPI sketch of `/chat` and `/jobs`, token-budget check against 5 prompts.

---

## Definition of done

- [ ] Through the real URL the first token arrives well before the last; a forced mid-stream failure ends with an error event.
- [ ] Empty/oversized/unknown-field requests get 400 from API Gateway and appear in neither Lambda nor Bedrock logs.
- [ ] 200 jobs finish within model quota, poison messages in the DLQ, no duplicated work in a batch.
- [ ] Partner is throttled at its own rate; other clients unaffected.
- [ ] Primary forced to fail → next rung answers, marked degraded, dashboard shows it.
- [ ] Routed 30-prompt cost is measurably below the large-only baseline with no worse hard-prompt answers.
- [ ] One trace, one dominant segment named.

---

## Cost and account notes

- Streaming through API Gateway has its own pricing; check first.
- Alarm on tokens per client. Delete API, queue, functions, table, ECR images when done.
- Never commit `.env`, API keys, or account ids.

---

## Concept docs I suggest we write as we go

- `streaming_through_api_gateway.md` (before M4)
- `sqs_lambda_concurrency_and_visibility.md` (before M5)
- `retry_layers_and_fallback_ladders.md` (before M2)
