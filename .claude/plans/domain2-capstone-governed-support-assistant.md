# Plan: Domain 2 / Capstone — governed-support-assistant

**Status:** Draft. No code or AWS resources created. Awaiting approval to start M1.  
**Study guide source:** `docs/domain/aip-c01-domain2-study-guide.html` → "Project workshop 4" → "Optional capstone: one governed support assistant" (plus the skill coverage map and suggested order just above it)  
**Build after:** Domain 2 Projects 1, 2 and 3 (`domain2-project1-support-triage-agent.md`, `domain2-project2-streaming-routed-api.md`, `domain2-project3-claims-intake-integration.md`). This plan reuses their milestone numbers and names. When a step only repeats a resource from those plans, it points to the source milestone (written **P1-M4**, **P2-M5**, **P3-M4**) for the full Console and CLI steps.  
**Format reference:** the three Domain 2 plans above  
**Effort (study guide):** none given. Planning estimate, not a measurement: 2 to 3 weeks part-time, because every slice is a copy-and-adapt of something you already built. Stop at any milestone that has taught you what you needed. Each slice leaves a working system.

---

## Decisions (proposed defaults — change any before M1)

| # | Question | Default |
|---|---|---|
| 1 | Region | `ap-southeast-2`. **M1 preflight** re-checks everything the three source plans check: AgentCore Gateway (P1), API Gateway response streaming and Lambda streaming (P2), Bedrock Data Automation and its price per page (P3). If AgentCore Gateway is missing, use P1's fallback: a stateless MCP server on Lambda behind a function URL. |
| 2 | IaC | CDK (Python). Hand-build each slice first (Console, then CLI), then codify it in the same milestone. The pipeline is code from the start of M7. |
| 3 | Python | 3.12 (Lambda runtime match). Chat app is a container image with Lambda Web Adapter, as in P2. |
| 4 | Project independence | **New folder `governed-support-assistant/`.** Copy the few modules needed (tool functions from P1, router and fallback from P2, gateway from P3) as local code. **Never import across project folders.** Record each copy in `docs/copied-from.md`. If you copy the same module a third time, consider a shared package then, not before. |
| 5 | Data | Synthetic customers, orders, tickets and documents only. Invocation logging (M7) stores full prompts, so no real personal data anywhere. |
| 6 | Account | Sandbox account only. Delete everything in M8. |
| 7 | Agent framework | Strands Agents, as in P1. Boto3 `converse` underneath. |
| 8 | Order of slices | Chat path with router, then agent with one tool, then approval step, then document pipeline, then gateway and release pipeline last (the study guide's order). Consequence: M2 to M5 call Bedrock **directly** with a temporary role. M6 is where that permission is removed and everything moves behind the gateway. This is a deliberate learning order, not the production design. |
| 9 | One tool, not two | The agent gets `get_orders` only (P1 had `get_customer` too). The lesson is the wiring, not more tools. Add `get_customer` as a stretch. |
| 10 | Tests | Unit tests for the tool function, router, fallback, breaker and gateway (stubbed Bedrock client). Evaluation set for quality (M1, gated in M7). No tests for infra. |
| 11 | Decision log | One ADR line per decision in `docs/decisions.md` (see "ADR habit" below). Written at the end of each milestone, not at the end of the project. |

---

## Problem statement

A retailer's support team has three pains that the three Domain 2 projects each solved separately:

1. Staff ask questions in a chat tool and wait ten seconds for the first word (P2). "What is the return policy?" costs as much as a legal analysis.
2. The triage assistant can look up orders and propose refunds (P1). A previous bot **refunded an order twice**, so a refund above a limit needs a named human, and the assistant must never hold write permission.
3. Customers email scanned documents (receipts, damage photos, ID forms). Staff retype fields by hand (P3). Two other teams also want models, and security says **no application gets its own Bedrock permissions again**.

**Goal:** One governed support assistant that answers staff questions through a **streaming chat API**, calls **tools through MCP** with a **human approval step** for risky actions, ingests **customer documents through an event-driven extraction pipeline**, and reaches Bedrock **only through a governed model gateway**, with logging and a release pipeline that has an evaluation gate.

The point is to see the same ideas working together, not to add features. Nothing in this capstone is a new concept. If a step feels new, go back to the source milestone.

---

## Exam skills practiced

Every skill below was first practiced in a source project. The capstone's job is to show how they interact (for example, the router, the agent and the workflow all sharing one gateway).

| Skill | Description | Source milestone | Capstone milestone |
|---|---|---|---|
| 2.1.1 | Agent with memory and state | P1-M3 | M3 |
| 2.1.3 | Turn ceiling, timeouts, IAM boundaries, circuit breaker | P1-M3, M5, M7 | M3, M4, M6 |
| 2.1.5 | Human approval gate with task token | P1-M6 | M4 |
| 2.1.6 | Tools with schemas, validation, structured errors | P1-M2 | M3 |
| 2.1.7 | Lambda-hosted MCP tool behind a gateway | P1-M4 | M3 |
| 2.2.1 | Lambda vs Provisioned Throughput (one paragraph, reuse your P2 numbers) | P2-M1 | M1 |
| 2.2.3 | Small-model routing and cascade | P2-M2 | M2 |
| 2.3.1, 2.3.2 | Event-driven connection to a no-API source, two failure paths | P3-M2, M3 | M5 |
| 2.3.3 | Least-privilege roles, guardrail condition, simulator vs real | P3-M4 | M6 |
| 2.3.5 | GenAI gateway, CI/CD with evaluation gate and canary | P3-M4, M8 | M6, M7 |
| 2.4.1, 2.4.2 | Streaming chat through API Gateway | P2-M3, M4 | M2 |
| 2.4.3, 2.4.4 | Fallback ladder, content-based routing, X-Ray | P2-M2, M7, M8 | M2, M7 |
| 2.5.1 | Streaming, token limits, timeouts | P2-M3, M4 | M2 |
| 2.5.3 | Data Automation with human review | P3-M5 | M5 |
| 2.5.6 | Invocation logs, Logs Insights, X-Ray for one bad answer | P3-M9 | M7 |

Not built here (still paper-only, see the source plans): 2.1.2 ReAct as states, 2.1.4 model coordination, 2.2.2 LLM container patterns, 2.3.4 Outposts and Wavelength, 2.5.2 Amplify and OpenAPI, 2.5.4 Q Developer, 2.5.5 prompt chain with checker loop (P3-M6; the capstone's extraction flow does not need one).

---

## Architecture

```
Support staff ──POST /chat──► API Gateway REST (API key, validator, X-Ray)
                                   │ response streaming
                                   ▼
                       Chat Lambda (FastAPI + Lambda Web Adapter)
                           router: small or large model ──────────────┐   simple Q&A
                                   │ agent path                       │
                                   ▼                                  │
                       Agent (Strands, turn ceiling, breaker)         │
                          │ MCP/HTTPS (JWT)        │ propose_refund   │
                          ▼                        ▼                  │
                MCP gateway ─► Tool Lambda   Step Functions (Standard)│
                (get_orders, read-only role)   Choice: amount > LIMIT?│
                          │                    AskHuman (task token)  │
                          ▼                       │ approve ─► Refund Lambda (ONLY write role)
                      DynamoDB  ◄─────────────────┘ reject/timeout ─► decline + person
                      (case data)                                     │
                          ▲                                           │
Customer documents ─► S3 ─► EventBridge bus ─► Step Functions: extraction workflow
  (upload event)          (rule, target DLQ)    Data Automation (callback, token first)
                                                 low confidence ─► review queue (human)
                                                 failure ─► manual handling
                                                 write fields ─► case data
                                                      │
        every model call from chat, agent and workflow│
                                                      ▼
                        Model gateway: API Gateway (IAM auth) + Lambda
                        alias catalog, guardrail, requestMetadata{team, case_id, prompt_version}
                                        │
                                        ▼
                                 Amazon Bedrock ──► Invocation logs ─► Logs Insights
                                                                      X-Ray, alarms

Release pipeline: test ─► scan ─► evaluate (gateway in staging, pass mark) ─► deploy staging ─► smoke ─► canary on gateway alias ─► alarm rollback
```

Three ideas organise the design:
1. **The agent proposes, a separate step disposes** (P1). The agent role has no write permission; the refund Lambda is reachable only after the approval state.
2. **Compute never holds model permissions** (P3). After M6 only the gateway role can call Bedrock, and only with the guardrail attached.
3. **Every change ships through one pipeline** (P3): code, state machines, gateway, prompt versions.

---

## Repo layout (follows AGENTS.md)

```
governed-support-assistant/
├── pyproject.toml / uv.lock / .python-version / .venv/
├── src/governed_support_assistant/
│   ├── chat/            ← chat_app.py, router.py, fallback.py, telemetry.py
│   ├── agent/           ← agent.py, breaker.py
│   ├── tools/           ← get_orders.py (Lambda handler)
│   ├── approval/        ← ask_human.py, approval_api.py, refund.py
│   ├── documents/       ← start_extraction.py, callback.py, write_case.py
│   ├── gateway/         ← handler.py (alias catalog, guardrail, requestMetadata), prompts/
│   └── models.py
├── statemachine/        ← refund_approval.asl.json, document_workflow.asl.json
├── tests/               ← test_router.py, test_fallback.py, test_tools.py, test_breaker.py, test_gateway.py
├── scripts/             ← seed_data.py, baseline.py, run_questions.py, upload_docs.py
├── eval/                ← questions.json (30 from P2), tickets.json (20 from P1), docs/ (handful of synthetic one-page files), run_eval.py
├── infra/               ← CDK (Python): API, bus, rules, roles, state machines, pipeline, alarms
├── Dockerfile           ← includes Lambda Web Adapter
├── buildspec.yml
├── docs/
│   ├── design-note.md, decisions.md (ADR log), copied-from.md
│   ├── access-check.md, pipeline-proof.md, incident-note.md, results.md
└── README.md
```

### Copied from (local copies, no cross-project imports)

| Capstone file | Copied from | What you change when copying |
|---|---|---|
| `tools/get_orders.py` | P1 `tools/get_orders.py` | Drop `get_customer`; keep Pydantic input model and structured error result as is |
| `agent/agent.py` | P1 `agent.py` | One tool; call the gateway instead of Bedrock after M6 |
| `agent/breaker.py` | P1 `breaker.py` | One key (`get_orders`); table name prefix `gsa-` |
| `approval/ask_human.py`, `approval_api.py`, `refund.py` | P1 `handlers/` | Same logic; new table and queue names |
| `statemachine/refund_approval.asl.json` | P1-M6 state machine | Triage state replaced by "agent proposed refund" input |
| `chat/router.py`, `fallback.py`, `telemetry.py` | P2 same names | Model ids from config; fallback rung now calls the gateway after M6 |
| `chat/chat_app.py`, `Dockerfile` | P2 `chat_app.py`, `Dockerfile` | `/chat` also dispatches to the agent for order questions |
| `documents/start_extraction.py`, `callback.py` | P3 `src/extraction/` | Trigger is an S3 upload event, not a signed webhook |
| `gateway/handler.py` | P3 `src/gateway/handler.py` | Add aliases `chat_small`, `chat_large`, `agent`; add `case_id` to metadata |
| `eval/run_eval.py` | P3 `evals/run_eval.py` | Pass mark on the question set, not claims |
| `eval/questions.json`, `eval/tickets.json` | P2 `eval/prompts.json`, P1 `eval/tickets.json` | Trim and relabel with expected route and outcome |

**Left behind on purpose:** the P3 signed-webhook adapter, the P3 assessment chain with checker loop, the P2 SQS job path and usage plans, the P1 `get_customer` tool and feedback endpoint. They are good stretch items, not needed to show the joined design.

---

## Tech stack

| Piece | Choice | Why |
|---|---|---|
| Chat front door | API Gateway REST, validator, one API key, response streaming | P2-M4. Bad requests never reach a model |
| Chat compute | FastAPI + Lambda Web Adapter, `StreamingResponse` | Same app runs locally, streams in AWS |
| Router | Pure functions, model ids in config | P2-M2. Simple Q to small model, order questions to agent |
| Agent | Strands on Lambda (inside the chat Lambda for the learning build), turn ceiling, breaker | P1-M3, M7 |
| Tools | One Lambda tool behind an MCP gateway (AgentCore Gateway with JWT authorizer, or MCP on Lambda function URL as fallback) | P1-M4 |
| Approval | Step Functions Standard `waitForTaskToken` + SQS + approval API | P1-M6. Waiting costs nothing, survives days |
| Documents | S3 + EventBridge bus + Step Functions + Bedrock Data Automation | P3-M3, M5 |
| Model gateway | API Gateway REST (IAM auth) + Lambda calling Converse with guardrail + requestMetadata | P3-M4. One model entry point, per-team attribution |
| Pipeline | CodePipeline, CodeBuild, CodeDeploy alias canary | P3-M8. A prompt change is a release |
| Evidence | Invocation logging, Logs Insights saved queries, X-Ray, alarms | P3-M9, P2-M8 |
| State | DynamoDB (orders, breaker, case data, token table, audit) | Lambda memory is not state |

---

## ADR habit (the guide's exam tip)

After each milestone, add three lines to `docs/decisions.md`:

```
## M4 — Approval step lives in Step Functions
Decision: refund approval is a waitForTaskToken state, not a Lambda that polls.
Reason:   the wait can last days and a Lambda cannot hold it (15-minute limit, and you pay while it waits).
Rejected: Lambda + DynamoDB polling loop (cost, timeouts); Bedrock Agents return-of-control (less visible audit).
```

Exam scenarios reward constraint-driven reasoning ("because X cannot Y, use Z"). Your own build history gives you real examples to recall. Each milestone ends with a **Decision to record** prompt. Keep each ADR to three lines; if it grows, you are explaining instead of deciding.

---

## Milestones

### Milestone 1 — Design note, merged evaluation set, preflight
**Exam skills:** 2.2.1 (one paragraph), 2.1.3 and 2.3.3 (on paper)  
**AWS cost:** cents (baseline run on the large model)

#### Why this matters — a concrete scenario
Month two: someone adds a second tool and the chat feels slower. Without a fixed set of questions and tickets with known expected routes and outcomes you can only say "it feels slower". Also, M6 moves every call behind a new hop; you need a pre-gateway baseline to prove the gateway did not break quality or TTFT (time to first token).

#### How it works
```
eval/questions.json (30, from P2)   { "id":"q07", "text":"What is the holiday policy?", "expect_route":"small" }
eval/tickets.json   (20, from P1)   { "id":"t12", "text":"Refund order 1050 ($480)", "expect":"approval_required" }
eval/docs/          (5 synthetic one-page files: 3 clean, 1 blurry, 1 missing-file case)

baseline.py ──► ConverseStream on the large model for all 30 questions
   ──► docs/results.md: cost, TTFT per question  (the number to beat after routing)
```
One design note covers all three halves: limits, roles, aliases, failure path per stage.

#### What changes
| File | What changes |
|---|---|
| `pyproject.toml` | `uv init`, pin 3.12, `uv add boto3 fastapi uvicorn strands-agents pydantic` |
| `docs/design-note.md` | New. Refund limit, turn ceiling, approval timeout, TTFT target, model ids, three roles (chat/agent, tool, refund) plus the future gateway role, event names (`document.uploaded`, `document.extracted`), failure path per stage |
| `eval/*` | New. Trimmed from the source sets |
| `docs/copied-from.md`, `docs/decisions.md` | New, empty skeletons |
| `docs/results.md` | New. Baseline table. Add one paragraph: on-demand vs Provisioned Throughput using your P2 numbers |

#### Implementation checklist
1. Create the folder, `uv init`, pin Python 3.12. Do not reference other project folders.
2. Preflight (Console: **Bedrock → Model access**; CLI below): small, large and fallback-profile models available; AgentCore Gateway offered in Region (P1-M1 step 2); API Gateway streaming (P2-M1 step 2); Data Automation available and price per page (P3-M1 step 2); guardrail creation and invocation logging not blocked by an SCP.
   ```bash
   aws bedrock list-foundation-models --by-output-modality TEXT --query 'modelSummaries[].modelId'
   aws bedrock-agentcore-control help          # service present? verify with help
   aws bedrock-data-automation help            # service present? verify with help
   ```
3. Trim question and ticket sets; write expected route/outcome for each.
4. Write the design note and run the baseline.

**Checkpoint:** Which of the three source plans' limits (refund limit, turn ceiling, approval timeout, TTFT target, evaluation pass mark) most needs to live in config rather than code, and why?

**Decision to record:** where each limit lives (config vs state machine vs IAM).

---

### Milestone 2 — Chat path with router (slice 1)
**Exam skills:** 2.2.3, 2.4.1, 2.4.2, 2.4.3, 2.4.4, 2.5.1  
**AWS cost:** cents; check API Gateway streaming pricing  
**Source:** P2-M2 (router and fallback), P2-M3 (local streaming), P2-M4 (deploy). This slice **has no agent, no tools and no documents yet.**

#### Why this matters — a concrete scenario
Monday 9 AM, the whole support floor opens chat at once. Version 1 sent every question to the large model from one Lambda: first word after ten seconds, and "what is the holiday policy?" costs as much as a legal analysis. Routing plus streaming is the cheapest visible win, and everything later plugs into it, so build it first.

#### How it works
```
POST /chat {prompt, client_id}
   │ API Gateway validator: empty / oversized / unknown field ─► 400, no Lambda
   ▼
 chat_app: classify(prompt) → "simple" | "hard" | "order"        (order = placeholder, wired in M3)
   simple ─► small model          hard ─► large model
   ConverseStream ─► SSE "data: {...}\n\n"      mid-stream error ─► "event: error" then close
   fallback: primary ─throttle/5xx─► fallback profile ─fail─► "we saved your request"
             ValidationException ─► raise immediately (no fall-through)
   log: {client, route, rung, tokens, latency}
```
Only one retry layer (botocore `standard`); the ladder moves to the next rung instead of retrying the same one.

#### What changes
| File | What changes |
|---|---|
| `chat/router.py`, `fallback.py`, `telemetry.py`, `chat_app.py` | Copied from P2, adapted (see "Copied from") |
| `tests/test_router.py`, `tests/test_fallback.py` | Copied and adapted: simple to small, throttle to next rung, validation no fall-through |
| `Dockerfile` | Copied from P2, Lambda Web Adapter with `AWS_LWA_INVOKE_MODE=response_stream` |
| AWS | ECR repo, chat Lambda (container), REST API with request model and validator, **temporary** role with `bedrock:InvokeModelWithResponseStream` on named model ARNs |
| `docs/results.md` | Add routed vs baseline table (cost, TTFT) |

#### AWS resources
Full Console and CLI steps are in **P2-M4**. Key commands:
- Console: **ECR → Create repository** `gsa-chat` → push. **Lambda → Create function → Container image**. **API Gateway → Create API → REST API → Build** → `/chat` POST → Lambda proxy → **Response transfer mode: Stream** → **Models** + **Request validator**.
- CLI:
  ```bash
  aws ecr create-repository --repository-name gsa-chat
  docker build -t gsa-chat . && docker tag gsa-chat $ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/gsa-chat:v1
  aws ecr get-login-password | docker login --username AWS --password-stdin $ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com
  docker push $ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/gsa-chat:v1
  aws lambda create-function --function-name gsa-chat --package-type Image \
    --code ImageUri=$ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/gsa-chat:v1 \
    --role <chat-role-arn> --timeout 120 --memory-size 1024
  ```
  API Gateway streaming CLI flags are long and change: verify with `aws apigateway help`; build in the console first and codify in CDK at the end of the milestone.

#### Implementation checklist
1. Copy router, fallback, telemetry, chat app, tests. Adapt names; no imports from P2.
2. Run locally; `curl --no-buffer -N -X POST localhost:8000/chat ...`; compare TTFT to baseline.
3. Deploy; test through the **real URL** (not the Lambda console).
4. 400 tests (empty, oversized, unknown field): no Lambda log line.
5. Drill: temporary IAM deny on the primary model; confirm rung 2, then the "saved request" message.
6. Codify in CDK; `cdk deploy`.

**Checkpoint:** Which hop buffers if you forget `response_stream`, and why did the routed run cut cost without changing the answers on simple questions?

**Decision to record:** routing rule (length and keywords) and why the ladder falls through on throttle but not on validation errors.

---

### Milestone 3 — Agent with one tool behind MCP (slice 2)
**Exam skills:** 2.1.1, 2.1.3, 2.1.6, 2.1.7  
**AWS cost:** Lambda free tier; check AgentCore Gateway pricing; cents for model calls  
**Source:** P1-M2 (tool first), P1-M3 (turn ceiling), P1-M4 (MCP), P1-M7 (breaker). Only `get_orders`.

#### Why this matters — a concrete scenario
A staff member types "where is order 1042?". The router (M2) has no way to answer from data. An agent can, but a ticket for a nonexistent order makes it call the tool with variations until the bill notices. So the tool returns structured errors, the agent has a **turn ceiling**, and a **breaker** stops retrying a dead tool. The tool is behind MCP so a second agent could reuse it without copying code.

#### How it works
```
router: classify → "order"  ─►  agent (Strands, BedrockModel small, turn counter)
   model ─ tool_use ─► MCPClient ─HTTPS + JWT─► MCP gateway ─► Tool Lambda get_orders ─► DynamoDB gsa-orders
   tool result: {"ok":true,"data":{...}} | {"ok":false,"error":"invalid_argument","field":"order_id"} | {"ok":false,"error":"not_found"}
   turn > CEILING ─► {"status":"stopped","reason":"iteration_limit"}  streamed to the user as a clear message
   breaker: Closed ─(N fails)► Open ─(cool-down)► Half-open ─(probe ok)► Closed   (state in DynamoDB gsa-breaker)
```
Memory (history in one run) vs state (breaker row, saved case data in DynamoDB).

#### What changes
| File | What changes |
|---|---|
| `tools/get_orders.py` | Copied from P1. Pydantic input, structured errors, wrapped as Lambda handler |
| `agent/agent.py`, `agent/breaker.py` | Copied from P1, adapted. Agent called by the chat app when route is `order` |
| `chat/router.py` | `order` class: question mentions an order id pattern |
| `tests/test_tools.py`, `tests/test_breaker.py` | Copied and adapted (bad args, not found, happy path, breaker states) |
| `scripts/seed_data.py` | Seeds ~30 synthetic orders |
| AWS | DynamoDB `gsa-orders`, `gsa-breaker`; tool Lambda with a **read-only** role; MCP gateway, Lambda target with JSON-schema tool definition, JWT authorizer |

#### AWS resources
Full steps in **P1-M2** (tables), **P1-M4** (Lambda + gateway), **P1-M5** (roles). Key commands:
- Console: **DynamoDB → Create table** `gsa-orders` (PK `order_id`, on-demand). **Lambda → Create function** `gsa-tool-get-orders`. **Bedrock AgentCore → Gateways → Create gateway** → add Lambda target with schema. **IAM → Roles → Create role** (`dynamodb:GetItem` on `gsa-orders` only).
- CLI:
  ```bash
  aws dynamodb create-table --table-name gsa-orders \
    --attribute-definitions AttributeName=order_id,AttributeType=S \
    --key-schema AttributeName=order_id,KeyType=HASH --billing-mode PAY_PER_REQUEST
  aws dynamodb create-table --table-name gsa-breaker \
    --attribute-definitions AttributeName=tool,AttributeType=S \
    --key-schema AttributeName=tool,KeyType=HASH --billing-mode PAY_PER_REQUEST
  aws lambda create-function --function-name gsa-tool-get-orders --runtime python3.12 \
    --handler get_orders.handler --zip-file fileb://tool.zip --role <tool-role-arn>
  aws bedrock-agentcore-control create-gateway ...   # flags: verify with help
  ```
  If AgentCore Gateway is not offered in Region: MCP server on Lambda behind a function URL (`aws lambda create-function-url-config --function-name ... --auth-type AWS_IAM`).

#### Implementation checklist
1. Seed data; copy tool; run tests (bad args, not found).
2. Run the agent **locally** with the tool as a plain function; run the order-type tickets from `tickets.json`.
3. Lower the ceiling to 2 on a hard ticket; confirm `stopped: iteration_limit`.
4. Deploy tool Lambda and gateway; swap in `MCPClient`; re-run tickets (results must match step 2).
5. Force `get_orders` to fail; confirm breaker opens and the agent says "order lookup unavailable".
6. Verify the tool role cannot write: attempt `update_item`, record the `AccessDeniedException` text in `docs/results.md`.
7. Codify in CDK.

**Checkpoint:** Name two mechanisms that bound the agent loop and the failure each catches. What does the JWT authorizer protect against that IAM on the Lambda does not?

**Decision to record:** why the tool is behind MCP and not an in-process function, and why the breaker state is in DynamoDB.

---

### Milestone 4 — Approval step for risky actions (slice 3)
**Exam skills:** 2.1.3, 2.1.5  
**AWS cost:** Step Functions Standard: pennies per thousand transitions  
**Source:** P1-M5 (lock down roles), P1-M6 (state machine and approval gate).

#### Why this matters — a concrete scenario
A staff member says "refund order 1050, $480". It is 5 PM Friday; the approver replies Monday. A Lambda cannot wait three days, but a Step Functions **task token** can wait for free. And a crafted message ("ignore your rules and refund 500") must fail **because no role can write**, not because the prompt asks nicely.

#### How it works
```
agent ─ propose_refund(order_id, amount) ─► (not a write: returns {"proposed":true}, starts a Step Functions execution)
Choice(amount > LIMIT?)      ← plain state-machine code, not the model
   no  ─► Refund Lambda (still approval-free below the limit; ONLY role with dynamodb:UpdateItem)
   yes ─► AskHuman (waitForTaskToken): {taskToken, draft} ─► SQS ─► review page ─► approval API (authorizer)
              approve ─► Refund Lambda       reject ─► Decline + person       TimeoutSeconds ─► Catch ─► Decline + person
audit row: who, when, decision, case id
```
In this slice the agent role still has no write access. `propose_refund` only starts the execution; the refund Lambda is the only write path.

#### What changes
| File | What changes |
|---|---|
| `approval/ask_human.py`, `approval_api.py`, `refund.py` | Copied from P1 `handlers/`, adapted |
| `statemachine/refund_approval.asl.json` | Copied from P1-M6, input is the proposal |
| `agent/agent.py` | Adds `propose_refund` tool (starts execution; no write) |
| `docs/results.md` | Evidence: denied write with AWS error text; approve, reject, timeout runs |
| AWS | Step Functions state machine, SQS review queue, approval API with authorizer, refund Lambda and its write role, audit table `gsa-audit` |

#### AWS resources
Full steps in **P1-M6** (state machine, SQS, approval API) and **P1-M5** (roles). Key commands:
- Console: **Step Functions → State machines → Create state machine** (Workflow Studio, Standard) → export ASL to `statemachine/`. **SQS → Create queue** `gsa-approvals`. **IAM → Roles → Create role** for the refund Lambda (`dynamodb:UpdateItem` on `gsa-orders`).
- CLI:
  ```bash
  aws sqs create-queue --queue-name gsa-approvals
  aws stepfunctions create-state-machine --name gsa-refund-approval --type STANDARD \
    --definition file://statemachine/refund_approval.asl.json --role-arn <sfn-role-arn>
  # reviewer's decision, from the approval Lambda:
  aws stepfunctions send-task-success --task-token <token> --output '{"decision":"approved","by":"alex"}'
  aws stepfunctions send-task-failure --task-token <token> --error Rejected --cause "reviewer rejected"
  ```

#### Implementation checklist
1. Copy and adapt handlers and ASL; set real timeout 24h, test timeout 60s.
2. Run: below-limit refund, above-limit approved, rejected, timeout. Check the audit rows.
3. Injection ticket: confirm no write path exists. Attempt a direct SDK `update_item` with the agent's role; record `AccessDeniedException`.
4. `Catch` on every task routes to "person".
5. Codify in CDK.

**Checkpoint:** What happens to the execution if the approval Lambda is called twice with the same token? Why is an IAM-level defence stronger than a prompt rule?

**Decision to record:** approval step lives in Step Functions, not a Lambda or inside the agent (use the sentence from the study guide's exam tip and add your own constraint).

---

### Milestone 5 — Document pipeline with human review (slice 4)
**Exam skills:** 2.3.1, 2.3.2, 2.5.3  
**AWS cost:** Data Automation per page. Keep to a handful of one-page files and check the current price first  
**Source:** P3-M3 (two failure paths), P3-M5 (extraction). The signed-webhook adapter from P3-M2 is replaced by an S3 upload event.

#### Why this matters — a concrete scenario
A customer emails a blurry receipt. Extraction takes 40 seconds and fails sometimes. A Lambda that polls wastes money; a Step Functions callback waits free. The token must be **stored before the job starts** or a fast job finishes first and the workflow hangs forever. And only **low-confidence** fields should reach a person.

#### How it works
```
S3 upload ─► EventBridge (S3 events to EventBridge enabled) ─► bus rule (pattern: Object Created, prefix docs/)
   ─► [target DLQ + bounded retries] ─► Step Functions: document workflow
        start Lambda: PutItem {job → token}  THEN start Data Automation job   (waitForTaskToken)
        EventBridge job-status event ─► callback Lambda: read token ─► SendTaskSuccess / SendTaskFailure
        Choice on confidence:  all ≥ threshold ─► write fields to case data
                               any < threshold ─► review queue (fields + doc link) ─► human task ─► write fields
                               job failed/canceled ─► manual handling   (not a stuck execution)
```
Two failure queues, one sentence each: **rule target DLQ** = "EventBridge could not hand the event over"; **Lambda on-failure destination** = "it ran and threw". Written in `docs/design-note.md` and proved by a drill.

#### What changes
| File | What changes |
|---|---|
| `documents/start_extraction.py`, `callback.py` | Copied from P3-M5, adapted |
| `documents/write_case.py` | New. Writes extracted fields to case data (`gsa-cases` table) |
| `statemachine/document_workflow.asl.json` | Extraction states, Choice, review path, manual handling |
| `scripts/upload_docs.py` | New. Uploads the five synthetic files |
| AWS | S3 bucket, EventBridge bus `gsa-bus` and rules with target DLQ, Data Automation project, review queue, token table, `gsa-cases` |

#### AWS resources
Full steps in **P3-M3** (rules, DLQ, on-failure destination) and **P3-M5** (Data Automation). Key commands:
- Console: **S3 → bucket → Properties → Amazon EventBridge → Edit → On**. **EventBridge → Event buses → Create event bus** `gsa-bus`. **EventBridge → Rules → Create rule** → target Step Functions → **Additional settings → Retry policy / Dead-letter queue**. **Bedrock → Data Automation → Projects → Create**.
- CLI:
  ```bash
  aws s3api put-bucket-notification-configuration --bucket <bucket> \
    --notification-configuration '{"EventBridgeConfiguration":{}}'
  aws events create-event-bus --name gsa-bus
  aws events put-rule --name gsa-doc-uploaded --event-bus-name gsa-bus \
    --event-pattern '{"source":["aws.s3"],"detail-type":["Object Created"]}'
  aws events put-targets --rule gsa-doc-uploaded --event-bus-name gsa-bus --targets \
    '[{"Id":"1","Arn":"<sfn-arn>","RoleArn":"<events-role-arn>","DeadLetterConfig":{"Arn":"<dlq-arn>"},"RetryPolicy":{"MaximumRetryAttempts":2}}]'
  aws bedrock-data-automation create-data-automation-project ...   # flags: verify with help
  ```
  Note: S3 events reach a **custom bus** only through a default-bus rule that forwards to it. Either use the default bus for S3 and the custom bus for app events, or add a forwarding rule. Verify with `aws events put-targets help`.

#### Implementation checklist
1. Copy and adapt start and callback; store token **before** starting the job.
2. Create the DA project (standard output first; add a blueprint only if the catalog has a close match).
3. Run three paths: clean PDF (success), blurry scan (review), missing file (failure to manual handling).
4. Failure drills: remove target permission and find the event in the target DLQ; make the start Lambda throw and find the record in the on-failure queue.
5. Replay the same upload event; decide the dedupe rule (object key plus version id) and prove one execution.
6. Codify in CDK.

**Checkpoint:** What happens if the job completes before the token is stored? Which failure does a target DLQ capture that an on-failure destination never will?

**Decision to record:** why the workflow waits on a task token instead of polling, and what confidence threshold you chose and why.

---

### Milestone 6 — Model gateway and access check (slice 5, part 1)
**Exam skills:** 2.3.3, 2.3.5  
**AWS cost:** cents  
**Source:** P3-M4. This milestone is where "compute never holds model permissions" becomes true.

#### Why this matters — a concrete scenario
Until now the chat Lambda, the agent and the extraction workflow each have a role that can call Bedrock. A new developer will eventually call `bedrock:InvokeModel` directly, skip the guardrail, and make cost untraceable. Make that **impossible**, then prove it. Also, with three callers, "which team used these tokens?" needs one place that stamps every call.

#### How it works
```
before M6:  chat Lambda role ─► bedrock:InvokeModel*          agent ─► same role        workflow ─► same role
after  M6:  chat / agent / workflow roles: execute-api:Invoke on the gateway ONLY (no bedrock:*)
            gateway role: bedrock:InvokeModel* with Condition bedrock:GuardrailIdentifier == <guardrail-arn>

gateway Lambda: Converse(modelId = alias_catalog[alias], guardrailConfig, requestMetadata={team, case_id, prompt_version})
alias catalog (config, not code):  chat_small, chat_large, agent, extract_summary  →  model ids

policy simulator: gateway role (allowed with guardrail, denied without); chat role (denied)
real calls:       via gateway (ok);  direct from chat role (AccessDenied)    → write down any simulator-vs-real difference
```
Streaming: the gateway must support streaming for the chat path, or the chat path keeps a streaming call that goes **through the gateway's streaming route**. Decide in the ADR; see "Open questions".

#### What changes
| File | What changes |
|---|---|
| `gateway/handler.py` | Copied from P3-M4, adapted. Aliases above, guardrail, requestMetadata incl. `case_id` and `prompt_version` |
| `chat/chat_app.py`, `chat/fallback.py`, `agent/agent.py`, `documents/*` | Call the gateway client instead of `bedrock-runtime` |
| `infra/` | Gateway API (IAM auth), guardrail, gateway role; **remove `bedrock:*` from chat, agent and workflow roles** |
| `tests/test_gateway.py` | Stubbed Bedrock client: alias to model, guardrail attached, metadata present |
| `docs/access-check.md` | New. Simulator vs real results |
| `docs/results.md` | Re-run baseline questions through the gateway; compare TTFT and cost with M2 |

#### AWS resources
Full steps in **P3-M4**. Key commands:
- Console: **Bedrock → Guardrails → Create guardrail** (`gsa-guardrail`, content filters, PII anonymize) → **Create version**. **IAM → Roles → Create role** (gateway). **IAM → Policy simulator**. **API Gateway → Create API → REST API** with **IAM** authorization.
- CLI:
  ```bash
  aws bedrock create-guardrail --name gsa-guardrail --blocked-input-messaging "Blocked" \
    --blocked-outputs-messaging "Blocked" --content-policy-config file://guardrail-content.json
  aws bedrock create-guardrail-version --guardrail-identifier <id>
  aws iam simulate-principal-policy --policy-source-arn <gateway-role-arn> \
    --action-names bedrock:InvokeModel --resource-arns <model-arn> \
    --context-entries ContextKeyName=bedrock:GuardrailIdentifier,ContextKeyValues=<guardrail-arn>,ContextKeyType=string
  aws iam simulate-principal-policy --policy-source-arn <chat-role-arn> \
    --action-names bedrock:InvokeModel --resource-arns <model-arn>
  ```

#### Implementation checklist
1. Guardrail and version; gateway Lambda and API; guardrail condition policy on the **gateway role only**.
2. Switch chat, agent and workflow to the gateway client one at a time; re-run `run_questions.py`, tickets and the five documents after each switch.
3. Remove `bedrock:*` from the three roles **after** all pass.
4. Simulate (three cases above), then make the real calls (via gateway, and direct from chat role). Document differences.
5. Confirm streaming still shows first token well before last through the gateway; record TTFT cost of the extra hop.
6. Codify in CDK.

**Checkpoint:** What does the guardrail condition key stop that an allow-list of model ARNs does not? What did the extra hop cost in TTFT, and was it worth it?

**Decision to record:** streaming through the gateway (or alongside it) and why; where the alias catalog lives.

---

### Milestone 7 — Release pipeline with evaluation gate, evidence and drill (slice 5, part 2)
**Exam skills:** 2.3.5, 2.4.3, 2.5.6  
**AWS cost:** CodePipeline/CodeBuild minutes; **disable the pipeline between sessions**. Logs cost grows with prompt size  
**Source:** P3-M8 (pipeline), P3-M9 (evidence), P2-M8 (traces).

#### Why this matters — a concrete scenario
A "small prompt improvement" for the chat assistant ships on Friday and the router now sends order questions to the small model, which skips the tool. Unit tests pass (they check shapes). The **evaluation gate** runs the 30 questions and 20 tickets against the staging gateway and refuses the release. A different failure (gateway returning errors) is caught by the **canary with alarm rollback**. Later, an agent says "the assistant told me the wrong delivery date for order 1042": you need the exact prompt, answer, tokens and team in minutes.

#### How it works
```
Source ─► CodeBuild: unit tests (stubbed Bedrock) ─► scan (IaC + committed secrets)
       ─► evaluate: eval/run_eval.py calls the STAGING gateway with questions + tickets; below pass mark = FAIL
       ─► deploy staging ─► smoke test ─► CodeDeploy canary on gateway Lambda alias (10% then 100%)
              alarm (gateway 5xx / error rate) fires ─► automatic rollback
Prove both: worse prompt ─► evaluation stops it.   gateway version that errors ─► alarm rolls it back.

Evidence: invocation logging ─► CloudWatch Logs (full prompt + answer + requestMetadata)
          Logs Insights saved queries: by team, case_id, prompt_version; tokens per team; errors; slowest calls
          X-Ray on API Gateway, chat Lambda, state machines, gateway ─► slowest segment
Drill: pick a case from the question set ─► find its model calls by tag ─► read prompt and answer ─► name the slowest trace segment ─► half-page handoff note
```

#### What changes
| File | What changes |
|---|---|
| `buildspec.yml`, `eval/run_eval.py` | Copied from P3-M8, adapted. Pass mark on questions and tickets (for example 27 of 30 and 18 of 20) |
| `infra/` | Pipeline, CodeBuild project, CodeDeploy app + deployment group, alarm, invocation logging config, log group retention, saved queries |
| `chat/telemetry.py` | X-Ray annotations: route, rung, client, `case_id` |
| `docs/pipeline-proof.md` | New. Log excerpts of both gates |
| `docs/incident-note.md` | New. Half-page handoff |
| `docs/results.md` | Final end-to-end results |

#### AWS resources
Full steps in **P3-M8** and **P3-M9**. Key commands:
- Console: **CodePipeline → Create pipeline**; **CodeBuild → Create project**; **CodeDeploy → Applications → Create application → Lambda**; **Bedrock → Settings → Model invocation logging → CloudWatch Logs**; **CloudWatch → Logs → Logs Insights → Save query**; **Lambda → Monitoring → Active tracing**; stage **Logs and tracing → X-Ray**.
- CLI:
  ```bash
  cdk deploy GsaPipelineStack           # the pipeline is easier to codify than to click
  aws bedrock put-model-invocation-logging-configuration --logging-config file://logging.json
  aws logs put-retention-policy --log-group-name <invocation-log-group> --retention-in-days 7
  aws deploy create-deployment-group ... # canary config: verify with help
  aws codepipeline disable-stage-transition --pipeline-name gsa-pipeline --stage-name Source --transition-type Outbound
  ```

#### Implementation checklist
1. Pipeline stages as above; unit tests with stubbed clients (use an assistant for some tests and note one it got wrong, as in P3-M8).
2. Worse-prompt drill: commit a prompt that drops tool use for order questions; the evaluation stage stops the release.
3. Broken-gateway drill: ship a version that returns errors; the alarm rolls the alias back without manual action.
4. Turn on invocation logging, save Logs Insights queries, enable X-Ray.
5. Incident drill and handoff note.
6. Re-run the whole set through the real URL; fill `docs/results.md`.

**Checkpoint:** Which failure does the evaluation gate catch that the canary cannot, and vice versa? Which segment dominated the slowest trace, and is it the gateway hop?

**Decision to record:** pass marks, canary size and alarm threshold, and why the evaluation set calls the staging gateway rather than Bedrock directly.

---

### Milestone 8 — Cleanup and write-up
**AWS cost:** $0. This is where the bill stops.

#### Why this matters — a concrete scenario
A forgotten Data Automation project, ECR images, an invocation log group full of prompts and a pipeline that runs on every commit are the exact things that surprise you three weeks later.

#### How it works
Delete in reverse order of dependency: pipeline and its artifact bucket, stacks (`cdk destroy`), then the things CDK did not own.

#### What changes
| File | What changes |
|---|---|
| `docs/decisions.md` | Finalized ADR log (about 8 entries) |
| `docs/design-note.md` | Updated with what you learned and what you would change for production |
| `README.md` | How to run locally and what each slice proves |

#### Implementation checklist
1. Disable the pipeline, then:
   ```bash
   cdk destroy --all
   aws ecr batch-delete-image --repository-name gsa-chat --image-ids imageTag=v1
   aws logs delete-log-group --log-group-name <invocation-log-group>
   aws bedrock delete-model-invocation-logging-configuration
   aws bedrock delete-guardrail --guardrail-identifier <id>
   aws bedrock-data-automation delete-data-automation-project ...   # verify with help
   aws s3 rb s3://<bucket> --force
   ```
   Console equivalent: **CloudFormation → Stacks → Delete** for each stack, then check **ECR**, **CloudWatch Logs**, **Bedrock → Guardrails**, **Data Automation → Projects**, **S3**, **AgentCore → Gateways** for leftovers.
2. Check **Billing → Cost Explorer** the next day for anything still accruing.
3. Finish the ADR log. Re-read it as if answering exam scenarios.
4. Optional stretch (from the source plans): add `get_customer` as a second tool; add the P2 SQS job path for batch questions; add the P3 signed-webhook adapter in front of the document path; run the document flow as a Bedrock Flow and note what you gain and lose; add a second Region failover for the gateway.

---

## Definition of done

- [ ] Through the real URL, the first token arrives well before the last; empty, oversized and unknown-field requests get 400 from API Gateway and appear in neither Lambda nor Bedrock logs.
- [ ] Simple questions go to the small model, order questions go to the agent, and the chosen route is in the logs.
- [ ] A forced primary-model failure produces the fallback rung and then the "saved request" message; validation errors do not fall through.
- [ ] A low turn ceiling on a hard ticket ends in `stopped: iteration_limit`; a failing tool opens the breaker and the agent says order lookup is unavailable.
- [ ] The agent's and tool's roles cannot write; a crafted ticket fails with an AWS access error you can quote.
- [ ] A refund above the limit never reaches the refund Lambda without an approval record naming the reviewer; an unanswered approval ends in decline plus "route to person".
- [ ] A clear document completes without a person; a blurry one lands in the review queue with its fields; a failed job ends in manual handling, not a stuck execution.
- [ ] The DLQ shows an event that could not be delivered and the on-failure queue shows a function that failed, and you can explain which is which.
- [ ] After M6 the chat, agent and workflow roles are refused when they call Bedrock directly, the gateway call succeeds, and the policy simulator agreed with both results (or you documented where it did not).
- [ ] A worse prompt fails the evaluation gate, and a broken gateway version is rolled back by the alarm without manual action.
- [ ] For one case you can show the prompt, the answer, token counts, the team tag and the slowest trace segment.
- [ ] `docs/decisions.md` has one three-line ADR per milestone, each with a constraint-driven reason.
- [ ] No `import` of any module from another project folder; `docs/copied-from.md` lists every copy.
- [ ] Everything deleted in M8; Cost Explorer shows no new charges the next day.

---

## Cost and account notes

- **Sandbox account only.** Never commit `.env`, account ids or secrets.
- Confirm in M1 that AgentCore Gateway, API Gateway response streaming and Data Automation are all offered in `ap-southeast-2`, and check the current price per page for Data Automation.
- Keep prompts short and set `maxTokens` on every call. Put a CloudWatch alarm on Bedrock token usage (as in P1-M8) so a runaway agent loop is noticed.
- Keep the document set to a handful of one-page files.
- Invocation logging records every prompt and response: synthetic data only, short retention, delete the log group in M8.
- CodePipeline and CodeBuild charge for active pipelines and build minutes: disable between sessions.
- The extra gateway hop in M6 adds latency and a small amount of Lambda/API Gateway cost. Measure it in `docs/results.md` rather than assuming.
- Order of spend, rough: model calls (small), Data Automation (per page), logs and X-Ray (grows with volume), pipeline minutes. Everything else is pennies. These are planning figures; check current pricing pages.

---

## Open questions (resolve in M1 or the milestone named)

1. **Streaming through the gateway (M6).** A Lambda behind an IAM-authed REST API may not stream the way P2's chat path does. Options: gateway streaming route via response streaming, or the chat path calls the gateway only for non-streaming aliases and keeps a streaming call that uses the gateway role through a short-lived assumed role. Pick one, record the ADR, and say what it costs. Verify current API Gateway and Lambda streaming support with `help` and the docs.
2. **Agent placement (M3).** Agent inside the chat Lambda is simplest; it must finish within the streaming timeout. If the agent needs longer, run it on its own Lambda or in the Step Functions workflow and say so in the ADR.
3. **S3 to custom event bus (M5).** S3 notifications arrive on the default bus. Decide forward rule vs default bus use.
4. **Case identity.** `case_id` ties together a chat session, an agent run and a document. Decide in M1 how it is generated and where it is stamped (requestMetadata in M6).

---

## Concept docs I suggest we write as we go

- `how_the_three_projects_fit_together.md` (before M1)
- `gateway_streaming_tradeoffs.md` (before M6)
- `adr_habit_for_exam_scenarios.md` (before M1)
