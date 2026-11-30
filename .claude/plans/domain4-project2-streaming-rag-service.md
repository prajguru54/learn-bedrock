# Plan: Domain 4 / Project 2 — streaming-rag-service

**Status:** Draft. No code or AWS resources created. Awaiting approval of the Decisions table before M1.  
**Study guide source:** `docs/domain/aip-c01-domain4-study-guide.html` → "Project 2: A low-latency streaming RAG service" (Project workshop 2, Chapter 2, Task 4.2), plus the skill coverage map, "What the projects leave out" and "Suggested order and effort" in the closing workshop  
**Build after:** Chapter 2 (Task 4.2, Optimize application performance) and its labs  
**Format reference:** `.claude/plans/domain3-project1-safety-gateway.md`, `.claude/plans/domain1-project3-prompt-governance-service.md`  
**Sibling plans:** `.claude/plans/domain4-project1-cost-aware-gateway.md`, `.claude/plans/domain4-project3-genai-observability.md`, `.claude/plans/domain4-capstone-tuned-observed-service.md`  
**Effort (study guide):** about 3 to 4 days for this project (the guide's estimate for a developer who has finished Chapter 2). Planning estimate, not a measurement: M1-M8 run locally against a managed Knowledge Base, with M9 (autoscaling) the only milestone that needs the deployed stack. The guide says Chapter 2 is mostly vocabulary, so if you are short on time, read it and build P1 and P3 first. Stop at any milestone once it has taught you what you needed and keep the benchmark results.

---

## Decisions (proposed defaults — change any before M1)

| # | Question | Default |
|---|---|---|
| 1 | Region | `ap-southeast-2`. **M1 preflight** confirms the answer model, the small classifier model, the Knowledge Base features (Retrieve, metadata filters, reranking), batch inference, and whether latency-optimized inference is offered for your model. Each is **unverified, check current docs before implementing**: support differs by model and Region, and cross-Region inference profile IDs may be needed. Keep every resource in one Region so you do not add network latency. |
| 2 | Models | A small, fast model for intent classification and tuning runs; one target model for the final full benchmark. Exact IDs chosen in M1. Confirm both support `ConverseStream`. |
| 3 | Retrieval store | Bedrock **Knowledge Base** queried with `Retrieve` (guide default, least code). Quick-create store or the Region's managed option; **not** OpenSearch Serverless (minimum OCU charge can exceed the rest of the project). If you want index settings to tune for 4.2.2, the alternative is pgvector on Aurora or OpenSearch for one day, deleted the same day. |
| 4 | IaC | CDK (Python), matching the Domain 2 and Domain 3 plans (guide default). Console and CLI first, codified in M9. |
| 5 | Python | 3.12. FastAPI, `boto3`, `uv`, `httpx` for the benchmark client. |
| 6 | Compute | ECS on Fargate behind an Application Load Balancer, a long-lived container that fits streaming, with Application Auto Scaling target tracking on a custom metric. Alternatives: Lambda with response streaming (streaming limits are **unverified, check current docs**), ECS on EC2, EKS. App Runner is closed to new customers. Step Functions is not used on the online path. |
| 7 | Interface | FastAPI returning Server-Sent Events (`StreamingResponse`, `text/event-stream`). WebSocket only if the browser must send mid-stream. The ALB idle timeout (default 60 seconds) must exceed your longest answer. |
| 8 | Answer cache and pre-computed set | DynamoDB table keyed by a hash of the normalized question, with a TTL attribute. No server to run, nothing idle in on-demand mode. |
| 9 | Relation to Domain 1 | The guide says to copy chunking and retrieval modules from `doc-knowledge-platform/` if you built it. Per `AGENTS.md`, write the small pieces you need here. Copy by hand if you want the older shape, never import across folders. |
| 10 | Corpus | 100 to 300 help articles: public documentation you may copy, or **synthetic** articles generated for a fictional software product. No real customer data. |
| 11 | Targets | From the guide: first words visible in under 1.5 seconds, p95 TTFT under 3 seconds at launch-day traffic, a bill that does not triple. You pick the benchmark concurrency levels (1 and 10) and the load-test ceiling; the TTFT target and concurrency are yours to set in M1. |
| 12 | Quality scoring for the A/B test | A short rubric plus an LLM judge on a different small model. Domain 5 covers judges properly; a minimal one is enough here. |
| 13 | Tests | Unit tests with fakes for the normalizer, cache key, variant assignment, semaphore and 429 behaviour, EMF line shape, retrieval hit-rate computation. The benchmark and load tests are the integration checks. No tests for infra. |
| 14 | Account | Sandbox account. Budgets alert before M2 (guide), and a CloudWatch alarm on your token metric before M8. Shared account quotas: a load test can throttle other projects, so run when nothing else uses the model. |

---

## Problem statement

A software company runs a support chat on its public help site. Users ask "How do I rotate an API key without downtime?" and answers come from about 3,000 help articles and release notes. The prototype waits for the whole answer and then shows it. Median time to a visible answer is 9 seconds. During a product launch p95 went past 30 seconds and the service returned throttling errors. Product wants the first words on screen in under 1.5 seconds, p95 time to first token under 3 seconds at launch-day traffic, and a bill that does not triple.

Requirements:
1. Answers stream to the browser as tokens are produced. TTFT and total time are recorded for every request.
2. Retrieval and any other independent work (intent classification, a cache lookup) run in parallel.
3. The 20 most common questions are pre-computed nightly and served without a model call.
4. Retrieval is tuned using a labelled set of at least 40 questions, and each change is kept only if hit rate or latency improves.
5. A benchmark script reports p50, p95, p99 for TTFT and total time, with a fixed set of prompts and a fixed concurrency.
6. Two parameter sets are compared on the same prompts, judged on quality and latency.
7. The service limits concurrent model calls, retries with backoff when throttled, and scales on a custom metric that reflects token load, not CPU.
8. Offline work, such as re-summarizing all articles, runs as a batch job and never competes with live chat for capacity.

**How the exam phrases it:** "users see a blank screen for 10 seconds while the model generates a long answer; which change improves perceived latency with the LEAST code change?" The answer is response streaming (`ConverseStream` or `InvokeModelWithResponseStream`). Distractors:

| Distractor | Why it is wrong |
|---|---|
| A larger model | Slower, not faster |
| Provisioned Throughput | Guarantees capacity, not lower per-token time |
| More Lambda memory | The wait is the model, not the function |

A throttling-during-bursts stem usually wants a mix: request backoff, a queue or concurrency limit, cross-Region inference, or more quota, chosen by whether traffic is interactive or batch.

---

## Exam skills practiced

| Skill | Description | Where practiced |
|---|---|---|
| 4.2.1 | Responsive AI: streaming, parallel calls, pre-computation, benchmarking with TTFT and total time | M2, M3, M4, M6 (latency-optimized inference is a named gap, see below) |
| 4.2.2 | Retrieval performance: query preprocessing, metadata filters, hybrid search, reranking, index settings | M5 |
| 4.2.3 | Throughput: concurrency limit, retry and backoff, batch inference for offline work | M7, M10 |
| 4.2.4 | Model-specific parameters, A/B testing, temperature and top-p/top-k | M8 |
| 4.2.5 | Capacity planning in tokens per minute, auto-scaling on a custom metric | M9 |
| 4.2.6 | Profiling the prompt-completion path stage by stage, removing wasted hops | M1, M2, M5 |

Not built here (cover by reading or the gap labs from the guide, each about an evening or less):
- **Latency-optimized inference (4.2.1).** Support depends on the model and Region and changes often, so a build step could fail for reasons outside your code. If your model supports a latency-optimized performance configuration (**unverified, check current docs before implementing**), set it in a Converse call and compare TTFT with the M2 benchmark harness. Otherwise record which models you would test.
- **Provisioned Throughput (4.1.3, 4.2.5).** Read the throughput section of Chapter 1 and do the break-even by hand; see `.claude/plans/domain4-project1-cost-aware-gateway.md`.

---

## Architecture

```
Browser ──(SSE)──► ALB ──► Streaming service (FastAPI on Fargate)
                               │
        1. normalize question, look up PRE-COMPUTED table (DynamoDB)
              ├─ hit ─► stream stored answer (no model call)
        2. parallel stage (asyncio.gather):
              a. recent-answer cache lookup (DynamoDB)
              b. retrieval: Knowledge Base Retrieve (query rewrite, filter, hybrid, rerank as tuned)
              c. intent classifier: small model via Converse, tiny maxTokens
        3. build prompt (passages + intent)
        4. ConverseStream (variant A or B params, chosen by hash of session id)
              first contentBlockDelta ─► forwarded to the browser, TTFT recorded
              metadata event ─► token usage
        5. EMF metrics: TTFT, total ms, input tokens, output tokens, in-flight streams, throttles
                               ▼
              CloudWatch ─► target tracking policy on InFlightStreamsPerTask ─► ECS desired count

Offline:  nightly batch inference job (top-20 answers, article summaries) ─► S3 ─► loaded into the pre-computed table
```

Total time for a successful request is `retrieval (parallel max) + prefill + generation`. In the sequential prototype it was `sum` of the stages. Streaming leaves total time about the same but moves perceived latency from total time down to TTFT.

---

## Repo layout (follows AGENTS.md)

```
streaming-rag-service/
├── pyproject.toml / uv.lock / .python-version / .venv/
├── src/streaming_rag_service/
│   ├── app.py              ← FastAPI: /ask (SSE), /health
│   ├── pipeline.py         ← orchestrates precomputed → parallel stage → stream
│   ├── bedrock_client.py   ← boto3 client created once, botocore Config (timeouts, retry mode)
│   ├── retrieval.py        ← Retrieve wrapper, query rewrite, filters, rerank toggles
│   ├── classifier.py       ← small-model intent label
│   ├── precomputed.py      ← normalized key, DynamoDB get/put with TTL
│   ├── limits.py           ← asyncio.Semaphore, 429 behaviour, queue wait budget
│   ├── variants.py         ← stable hash of session id → variant A or B
│   ├── timers.py           ← stage timer context manager
│   ├── metrics.py          ← EMF helpers
│   └── config.py           ← env, model ids, params, limits
├── config/variants.json    ← parameter sets A and B (inferenceConfig + additionalModelRequestFields)
├── data/articles/          ← 100-300 help articles (synthetic or public)
├── eval/
│   ├── retrieval_set.jsonl ← >= 40 questions with the expected source article
│   ├── prompts.jsonl       ← fixed prompt set for the benchmark and A/B test
│   ├── benchmark.py        ← fixed concurrency, p50/p95/p99 for TTFT and total
│   ├── retrieval_eval.py   ← hit rate and retrieval latency per change
│   ├── ab_test.py          ← run both variants, judge, compare
│   └── judge.py
├── scripts/                ← preflight.py, load_test.py, precompute_top20.py, batch_submit.py, ramp.py
├── results/                ← baseline.json, one json per milestone run
├── tests/
├── infra/                  ← CDK (Python): ECS, ALB, scaling policy, tables, alarms, batch bucket
├── Dockerfile
├── docs/                   ← decision-log.md, retrieval-table.md, results.md
└── README.md
```

---

## Tech stack

| Piece | Choice | Why |
|---|---|---|
| Model calls | `bedrock-runtime` `converse_stream` for answers, `converse` on a small model for classification; boto3 clients created once with `botocore.config.Config` timeouts and retry mode | One request shape across models; stream events include usage and latency at the end; reused client keeps connections warm |
| Retrieval | Bedrock Knowledge Base `Retrieve`, metadata filters, reranker as an option | Least code; alternatives (OpenSearch, pgvector) give index settings to tune |
| Answer cache and pre-computed set | DynamoDB with TTL | No server, nothing idle; ElastiCache wins only at high read volume |
| Concurrency and retries | `asyncio.Semaphore`, boto3 retry mode `adaptive` or `standard` | The semaphore protects quota from your own burst |
| Batch | `create_model_invocation_job` | Separate capacity from on-demand quota and priced lower for supported models (check current support and pricing) |
| Parameters and A/B | `inferenceConfig` (`temperature`, `topP`, `maxTokens`) plus model-specific fields in `additionalModelRequestFields` where supported; variant by stable hash of session id | A stable hash keeps one user on one variant for a session |
| Metrics and scaling | CloudWatch EMF plus Application Auto Scaling target tracking on a custom metric | Token-aware metrics are not in the default CPU and memory set |
| Profiling | Stage timers; optionally X-Ray or OpenTelemetry spans | You cannot cut what you have not measured |
| Hosting | ECS on Fargate + ALB | Long-lived HTTP streaming, scaling on a custom metric |

---

## Milestones

### Milestone 1 — Non-streaming baseline with stage timers
**Exam skills:** 4.2.6, 4.2.1  
**AWS cost:** low (Knowledge Base vector store bills while it exists; delete at the end)

#### Why this matters — a concrete scenario
Everyone agrees "the chat is slow" and three people guess three different causes: the model, the vector search, the prompt size. Without per-stage timing you cannot cut anything with confidence. A baseline that prints a stage breakdown shows where the 9 seconds actually go, and gives every later milestone something to beat.

#### How it works
```
answer(question):
   t0
   retrieve(question)          → t_retrieval
   build_prompt(passages)      → t_prompt   (+ input token count)
   converse(model, prompt)     → t_model    (usage + metrics.latencyMs from the response)
   return text
stage timer prints:  retrieval 420 ms | prompt 3 ms | model 8,100 ms (in 2,400 / out 520) | total 8,523 ms
```
The numbers above are an illustrative shape, not a measured result.

#### What changes
| File | What changes |
|---|---|
| `pyproject.toml` | New. `uv init`, pin 3.12, `uv add boto3 fastapi uvicorn httpx`, dev `pytest` |
| `scripts/preflight.py` | New. Model, Knowledge Base, batch availability in the Region |
| `data/articles/` | New. 100 to 300 articles |
| `src/.../retrieval.py`, `bedrock_client.py`, `timers.py`, `pipeline.py` | New. Baseline path with timers |
| `docs/decision-log.md` | New. One entry per milestone: options, deciding number, what you gave up |

#### AWS resources
**AWS Budgets alert (before this milestone)**
- **Console:** **Billing and Cost Management → Budgets → Create budget → Customize (advanced) → Cost budget → Budget name** `srs-sandbox` → Monthly → amount → alert at 80 percent actual and 100 percent forecasted → email → **Create budget**.
- **CLI:** `aws budgets create-budget --account-id $ACCOUNT_ID --budget file://budget.json --notifications-with-subscribers file://notif.json` (shapes: `aws budgets create-budget help`).

**Knowledge Base over the articles**
- **Console:** **S3 → Create bucket** `srs-articles-<account-id>` and upload `data/articles/`. **Amazon Bedrock → Knowledge bases → Create knowledge base with vector store** → data source = the bucket → embeddings model (confirm availability in your Region) → vector store **Quick create** (or the managed option your Region offers) → **Create** → **Sync**.
- **CLI:**
  ```bash
  aws s3 mb s3://srs-articles-$ACCOUNT_ID --region ap-southeast-2
  aws s3 sync data/articles/ s3://srs-articles-$ACCOUNT_ID/articles/
  aws bedrock-agent start-ingestion-job --knowledge-base-id <kb-id> --data-source-id <ds-id> --region ap-southeast-2
  aws bedrock-agent-runtime retrieve --knowledge-base-id <kb-id> \
    --retrieval-query text="How do I rotate an API key?" --region ap-southeast-2
  ```
  `create-knowledge-base` takes a long JSON; verify with `aws bedrock-agent create-knowledge-base help` and use the console for the first run.

#### Implementation checklist
1. Create the budget alert, bucket, Knowledge Base; sync.
2. Write `answer(question)` with a stage timer around each call; print the breakdown.
3. Run 10 questions; save the breakdown in `results/baseline_stages.json`.
4. Write in the decision log which stage dominates.

**Checkpoint:** Which of TTFT, output speed and total latency does each stage affect? Why is output length the biggest lever on total latency?

---

### Milestone 2 — Benchmark harness and the labelled set
**Exam skills:** 4.2.1, 4.2.6  
**AWS cost:** low dollars (benchmarks spend real tokens; cap `maxTokens`, use the small model for tuning)

#### Why this matters — a concrete scenario
You change a setting and "it feels faster". On launch day p95 is 30 seconds because the median is fine but one in twenty requests waits behind a throttled burst. Averages hide that. A fixed prompt set at fixed concurrency, reporting p50, p95 and p99, makes every change comparable and shows tail behaviour.

#### How it works
```
benchmark.py --concurrency 1,10 --prompts eval/prompts.jsonl
   for each concurrency level:
       run all prompts with that many workers
       per request: record t_first_token (or t_total for non-streaming), t_total, status, tokens
   report: p50 / p95 / p99 of TTFT and total, error and throttle counts
   save: results/<name>.json     (baseline.json is the first run and is never overwritten)

retrieval_set.jsonl: {"q":"How do I rotate an API key?","expected_article":"api-keys-rotation.md"}
retrieval hit rate = fraction of questions where expected_article is in the top-k results
```
Non-streaming TTFT equals total time. The harness must handle both, so the same script can show the streaming gain in M3.

#### What changes
| File | What changes |
|---|---|
| `eval/prompts.jsonl`, `eval/retrieval_set.jsonl` | New. At least 40 questions with expected source article |
| `eval/benchmark.py`, `eval/retrieval_eval.py` | New |
| `results/baseline.json` | New. First run at concurrency 1 and 10 |

#### AWS resources
No new resource. The benchmark reads the Service Quotas for your model before the load level is chosen.
- **Console:** **Service Quotas → AWS services → Amazon Bedrock → (find your model's requests per minute and tokens per minute)**. Quota names vary by model: **unverified, check current docs**.
- **CLI:** `aws service-quotas list-service-quotas --service-code bedrock --region ap-southeast-2` (long list; filter with `--query` on the model name).

#### Implementation checklist
1. Write 40 or more questions with expected articles.
2. Write the benchmark script (fixed prompts, fixed concurrency, percentiles).
3. Run at concurrency 1 and 10; save `results/baseline.json`.
4. Record retrieval hit rate and retrieval latency for the untuned retrieval.

**Checkpoint:** Why report p95 and p99 and not the mean? Why must the baseline file be immutable?

---

### Milestone 3 — Stream the answer
**Exam skills:** 4.2.1  
**AWS cost:** same tokens as before; benchmark run on the small model

#### Why this matters — a concrete scenario
The user stares at a blank box for 9 seconds, then the whole answer appears. The answer was fine. The experience was not. Streaming shows the first words about when the model starts generating, so perceived latency falls from total time to roughly TTFT without making the model faster.

#### How it works
```
FastAPI /ask (SSE):
   retrieve, build prompt   (still sequential in this milestone)
   resp = bedrock_runtime.converse_stream(modelId, messages, inferenceConfig)
   for event in resp["stream"]:
       "contentBlockDelta" → yield f"data: {token}\n\n"   (first one: record TTFT)
       "metadata"          → record usage (inputTokens, outputTokens) and latency
       "messageStop"       → yield "event: done\n\n"
curl -N http://localhost:8000/ask?q=...   → tokens print as they arrive
```
Check that nothing in the path buffers: a proxy, a compression middleware, or the ALB idle timeout (default 60 seconds) can cut or batch a stream. Test the full path later, not only locally.

#### What changes
| File | What changes |
|---|---|
| `app.py` | New route `/ask` returning `StreamingResponse(media_type="text/event-stream")` |
| `pipeline.py` | `converse_stream`; TTFT at first delta |
| `results/m3_stream.json` | Benchmark after streaming |

#### AWS resources
No new resource; streaming is a request mode. Permission needed on the task role: the invoke action for streaming (**unverified, check current docs**: the exact IAM action name used by `ConverseStream`).
- **Console:** **IAM → Roles → (your role) → Add permissions → Create inline policy** for the Bedrock invoke actions on the model ARN.
- **CLI:** `aws iam put-role-policy --role-name srs-task-role --policy-name invoke --policy-document file://invoke.json`.

#### Implementation checklist
1. Switch to `converse_stream`; serve SSE.
2. `curl -N` and watch tokens arrive.
3. Re-run the benchmark: total time about the same, TTFT sharply lower.
4. Write the before and after TTFT and total p95 in the decision log.

**Checkpoint:** Why does streaming not reduce total time? What would a longer answer do to TTFT versus total time?

---

### Milestone 4 — Parallelize the independent stages
**Exam skills:** 4.2.1, 4.2.6  
**AWS cost:** same tokens; a small classifier call per request

#### Why this matters — a concrete scenario
The service looks up the cache (60 ms), then retrieves (400 ms), then classifies intent (500 ms), and only then calls the model. 960 ms passes before the model sees a token, and none of the three needs the others' output. Running them together costs the slowest one, not the sum.

#### How it works
```
dependency graph:
   question ─┬─► cache lookup ─────┐
             ├─► retrieval ────────┼─► build prompt ─► ConverseStream
             └─► intent classifier ┘
asyncio.gather(
    asyncio.to_thread(cache_lookup, q),
    asyncio.to_thread(retrieve, q),
    asyncio.to_thread(classify, q))          # boto3 calls are blocking; wrap them
saved time ≈ sum(stage times) − max(stage time)
timeline log: all three stage start timestamps within a few ms of each other
```
A cache hit lets you skip retrieval and the classifier, but starting them together means you pay for them even on a hit. Decide in the decision log whether to cancel the other two when the cache hits.

#### What changes
| File | What changes |
|---|---|
| `pipeline.py`, `classifier.py` | `asyncio.gather` over three wrapped calls |
| `timers.py` | Records stage start and end for the timeline log |
| `results/m4_parallel.json` | Benchmark |

#### AWS resources
No new resource beyond the DynamoDB answer-cache table.
- **Console:** **DynamoDB → Tables → Create table → Table name** `srs-answer-cache` → **Partition key** `pk` (String) → **Customize → On-demand** → **Create**; then **Additional settings → Time to Live → Turn on → TTL attribute** `expires_at`.
- **CLI:**
  ```bash
  aws dynamodb create-table --table-name srs-answer-cache \
    --attribute-definitions AttributeName=pk,AttributeType=S --key-schema AttributeName=pk,KeyType=HASH \
    --billing-mode PAY_PER_REQUEST --region ap-southeast-2
  aws dynamodb update-time-to-live --table-name srs-answer-cache \
    --time-to-live-specification Enabled=true,AttributeName=expires_at --region ap-southeast-2
  ```

#### Implementation checklist
1. Draw the dependency graph in the decision log.
2. Run the three stages with `asyncio.gather`; keep a single shared boto3 client.
3. Check the timeline log shows overlapping stages.
4. Re-run the benchmark; confirm the saving is about the sum minus the max.

**Checkpoint:** Why does saving equal the sum minus the max and not the sum? Which stage must still run alone, and why?

---

### Milestone 5 — Tune retrieval against the labelled set
**Exam skills:** 4.2.2, 4.2.6  
**AWS cost:** low (each experiment runs 40 retrieval calls; reranking and some options bill per use, check current pricing)

#### Why this matters — a concrete scenario
Answers are slow *and* sometimes wrong, because the right article is rank 7 and the prompt carries 10 passages of noise: more tokens to process (higher TTFT), worse relevance. Changing top-k, adding a filter, or reranking changes both hit rate and latency, and you cannot know which change helps without measuring each against a labelled set one at a time.

#### How it works
```
for each change, one at a time, vs the previous kept configuration:
   1. query rewrite / abbreviation expansion ("2FA" → "two-factor authentication")
   2. metadata filter by product area (from a classifier label or an article tag)
   3. number of results (e.g. 3, 5, 8, 10)
   4. hybrid (semantic + keyword) search, where the store supports it
   5. reranker, where available
   6. (OpenSearch / pgvector only) an index setting such as the search-time candidate list size

record per change:   hit rate | retrieval ms | prompt tokens
keep the change only if hit rate rises, or latency falls, without a loss in the other
docs/retrieval-table.md lists every change tried, kept or rejected, and why
```
Features such as hybrid search, reranking and metadata filtering in a Knowledge Base depend on the vector store type and Region (**unverified, check current docs before implementing**). If your store lacks one, record "not available" in the table rather than skipping silently.

#### What changes
| File | What changes |
|---|---|
| `retrieval.py` | Toggles for rewrite, filter, k, hybrid, rerank |
| `data/articles/*.metadata.json` | Metadata sidecars (product area) if filtering is tried; verify the sidecar naming rule in the docs |
| `eval/retrieval_eval.py` | Run all configurations, produce the table |
| `docs/retrieval-table.md` | New. Every change with numbers and a keep or reject reason |

#### AWS resources
Changes to the retrieval configuration are request parameters; metadata filters need the sidecar files re-ingested.
- **Console:** **Amazon Bedrock → Knowledge bases → (your KB) → Test knowledge base** to try a filter and number of results by hand; **Data source → Sync** after changing metadata.
- **CLI:**
  ```bash
  aws bedrock-agent-runtime retrieve --knowledge-base-id <kb-id> --region ap-southeast-2 \
    --retrieval-query text="rotate api key" \
    --retrieval-configuration '{"vectorSearchConfiguration":{"numberOfResults":5}}'
  ```
  The exact keys for filters, hybrid override and reranking inside `vectorSearchConfiguration`: **unverified, check `aws bedrock-agent-runtime retrieve help` and the current docs**.

#### Implementation checklist
1. Run the untuned configuration; record hit rate, ms, prompt tokens.
2. Try each change alone; fill the table.
3. Keep only the changes that pass the rule; re-run the benchmark.
4. Note one rejected change and the number that rejected it.

**Checkpoint:** Why change one thing at a time? Why does a better hit rate with more passages not always improve TTFT?

---

### Milestone 6 — Pre-compute the common answers
**Exam skills:** 4.2.1  
**AWS cost:** cents (20 answers once)

#### Why this matters — a concrete scenario
The same twenty questions make up a large share of traffic ("how do I reset my password"). Answering them live means a model call, full latency, and full token cost each time. Generating them once at night and serving them from a table makes the hit path return in tens of milliseconds with no model call at all.

#### How it works
```
nightly: top 20 questions ─► generate (loop, or batch job in M10) ─► store
   key = sha256(normalized question + prompt version)    value = answer, ttl
request: normalize ─► get(key)
   hit  → stream the stored text (chunked) ─► no model invocation
   miss → continue to the parallel stage
proof: model invocation count or a counter does not change on a hit
```

#### What changes
| File | What changes |
|---|---|
| `precomputed.py`, `scripts/precompute_top20.py` | New |
| `pipeline.py` | Look up pre-computed first |
| `tests/test_precomputed.py` | Normalization and key |
| `results/m6_precomputed.json` | Hit-path latency |

#### AWS resources
Same DynamoDB table as M4 (or a second `srs-precomputed` table with the same shape; create with the M4 console or CLI steps and the new name).

#### Implementation checklist
1. Pick the top 20 questions from your test set.
2. Generate answers; store with key and TTL.
3. Serve them before any model call.
4. Show the hit path makes no model invocation (counter or invocation log) and record its latency.

**Checkpoint:** What invalidates a pre-computed answer, and how does your key handle it? When is pre-computation the wrong tool?

---

### Milestone 7 — Concurrency control, retries, and the load-test failure drill
**Exam skills:** 4.2.3  
**AWS cost:** spends real tokens; low dollars; check your quota first

#### Why this matters — a concrete scenario
Launch day: 200 users ask at once and the service fires 200 model calls. Bedrock returns `ThrottlingException`, the SDK retries immediately, and the retries add to the burst. Users see errors. A semaphore caps in-flight calls so your burst cannot exceed your quota, adaptive or standard retries with backoff smooth the rest, and a 429 or queue message when the wait is too long makes the service degrade instead of fall over.

#### How it works
```
sem = asyncio.Semaphore(MAX_INFLIGHT)
request:
   try: await asyncio.wait_for(sem.acquire(), timeout=QUEUE_WAIT_S)
   except TimeoutError: return 429 {"message":"busy, retry shortly"}   (a clean degrade)
   try: converse_stream(...)   (boto3 Config retries: mode "adaptive" or "standard", max_attempts N)
   finally: sem.release()

load test above quota, controls OFF vs ON:
                  throttle errors   unhandled exceptions   429s
   controls off       412               37                  0
   controls on         61                0                 94      (illustrative shape, not measured)
```

#### What changes
| File | What changes |
|---|---|
| `limits.py` | New. Semaphore, queue wait, 429 |
| `bedrock_client.py` | `Config(retries={"mode": "adaptive", "max_attempts": N}, read_timeout=...)` (verify the field names) |
| `scripts/load_test.py` | New. Controls on and off, counts throttles |
| `results/m7_load.json` | Throttle counts with and without |

#### AWS resources
No new resource. Check the quota before the test.
- **Console:** **Service Quotas → Amazon Bedrock →** your model's requests-per-minute and tokens-per-minute (values and names **unverified, check current docs**).
- **CLI:** `aws service-quotas list-service-quotas --service-code bedrock --region ap-southeast-2 --query "Quotas[?contains(QuotaName, '<model-name>')]"`. A quota increase request: `aws service-quotas request-service-quota-increase` (verify with help).

#### Implementation checklist
1. Add the semaphore, the retry config and the 429 path.
2. Pick the load level above your quota (check Service Quotas first; run when no other project uses the model).
3. Run with controls off, then on; record throttles, unhandled exceptions, 429s.
4. Confirm the service never returns an unhandled 5xx from throttling.

**Checkpoint:** Why does the semaphore protect your quota while retries alone do not? Why is a 429 better than a 30-second wait?

---

### Milestone 8 — A/B test model parameters
**Exam skills:** 4.2.4  
**AWS cost:** low dollars (40 questions x 2 variants plus the judge)

#### Why this matters — a concrete scenario
Someone sets temperature 0.9 "to sound friendlier" and support answers start varying between sessions; someone else caps `maxTokens` at 150 and answers get cut mid-sentence. Both feel like improvements to the author. A comparison on the same prompts, judged on quality and latency, replaces opinion with numbers.

#### How it works
```
variants.json:
  A: {"inferenceConfig":{"temperature":0.2,"topP":0.9,"maxTokens":400}}
  B: {"inferenceConfig":{"temperature":0.7,"topP":0.95,"maxTokens":250}}
  model-specific extras (e.g. top_k) go in additionalModelRequestFields where the model supports them
      (field names are model-specific: unverified, check the model's docs)
assign(session_id) = variant by hash(session_id) % 2     (one user stays on one variant)
run the same 40 prompts through A and B ─► judge score, TTFT, total, output tokens
table: variant | quality | TTFT p95 | total p95 | output tokens | cost per request
pick a winner, write the reason in the README
```
Quality judging here is minimal (rubric plus a cheap judge model). A full evaluation framework is Domain 5.

#### What changes
| File | What changes |
|---|---|
| `variants.py`, `config/variants.json` | New |
| `eval/ab_test.py`, `eval/judge.py` | New |
| `README.md` | The A/B table and the decision |

#### AWS resources
No new resource. Optional: Bedrock Prompt Management variants if you also compare prompt text.
- **Console (optional):** **Amazon Bedrock → Prompt management → Create prompt → Variants**.
- **CLI (optional):** `aws bedrock-agent create-prompt help` (variant fields **unverified, check current docs**).

#### Implementation checklist
1. Define variants A and B with a real hypothesis each.
2. Implement stable assignment and unit test that the same session always gets the same variant.
3. Run both on the 40 prompts; judge; build the table.
4. Pick the winner and write the reason.

**Checkpoint:** Why a stable hash and not random assignment per request? What does lower temperature change about quality variance, not only quality?

---

### Milestone 9 — Publish token metrics and scale on them
**Exam skills:** 4.2.5, 4.1.3  
**AWS cost:** Fargate tasks and ALB bill hourly while up; delete after the ramp test

#### Why this matters — a concrete scenario
A streaming request holds a task for 15 seconds while CPU stays near 10 percent, because the task is waiting on the model. A CPU-based scaling policy never scales out, queueing grows, and p95 TTFT crosses the target. A metric that reflects load (in-flight streams per task) scales the service before the queue forms.

#### How it works
```
per request, EMF log line:  TTFT_ms, Total_ms, InputTokens, OutputTokens
per task, periodic:         InFlightStreams  (gauge from the semaphore)
CloudWatch metric InFlightStreamsPerTask  ─► Application Auto Scaling target tracking
   target value = e.g. 60% of MAX_INFLIGHT   ─► ECS desired count up/down

capacity estimate first:
   peak requests/min × average tokens per request  vs  model tokens-per-minute quota
   → if the quota is the limit, more tasks do not help: you need quota, cross-Region inference, or a queue

ramp test: increasing arrival rate ─► watch scale-out before p95 TTFT crosses the target
aws application-autoscaling describe-scaling-activities  lists the scale-out
```

#### What changes
| File | What changes |
|---|---|
| `metrics.py` | EMF lines and the in-flight gauge |
| `Dockerfile`, `infra/` | ECR repo, ECS cluster and service, ALB (idle timeout above the longest stream), scalable target, target tracking policy, alarms |
| `scripts/ramp.py` | New. Ramp load generator |
| `docs/results.md` | Capacity estimate and ramp test output |

#### AWS resources
- **Image and service, console:** **ECR → Create repository** `srs`; push; **ECS → Clusters → Create cluster (AWS Fargate)**; **Task definitions → Create** (image, task role, log driver); **Clusters → Services → Create → Load balancer → Application Load Balancer**; **Target group health check path** `/health`; **Load balancer attributes → Idle timeout** (raise above your longest answer). **CLI:** `aws ecr create-repository --repository-name srs`; `aws ecs register-task-definition --cli-input-json file://taskdef.json`; `aws ecs create-service ...`; `aws elbv2 modify-load-balancer-attributes --load-balancer-arn <arn> --attributes Key=idle_timeout.timeout_seconds,Value=120`. The full ECS and ALB CLI is long (verify with `aws ecs create-service help`); use the console once and codify in CDK.
- **Scaling, console:** **ECS → Cluster → Service → Update → Service auto scaling → Use service auto scaling → Scaling policy type: Target tracking → Metric type: Custom** (the console may require the metric to exist in CloudWatch first; **unverified, check current docs**). **CLI:**
  ```bash
  aws application-autoscaling register-scalable-target --service-namespace ecs \
    --scalable-dimension ecs:service:DesiredCount --resource-id service/<cluster>/<service> \
    --min-capacity 1 --max-capacity 6
  aws application-autoscaling put-scaling-policy --policy-name srs-inflight --service-namespace ecs \
    --scalable-dimension ecs:service:DesiredCount --resource-id service/<cluster>/<service> \
    --policy-type TargetTrackingScaling --target-tracking-scaling-policy-configuration file://policy.json
  aws application-autoscaling describe-scaling-activities --service-namespace ecs
  ```
  `policy.json` uses a `CustomizedMetricSpecification`; field names **unverified, check `put-scaling-policy help`**.
- **Alarm on the token metric (before this milestone's load tests):** **CloudWatch → Alarms → Create alarm →** metric `InputTokens` Sum per minute → SNS. CLI: `aws cloudwatch put-metric-alarm ...` (same pattern as `.claude/plans/domain4-project1-cost-aware-gateway.md` M9).

#### Implementation checklist
1. Write the capacity estimate: peak requests/min x tokens vs your quota; record it.
2. Emit the EMF metrics; confirm the custom metrics appear (`aws cloudwatch list-metrics`).
3. Deploy; create the target tracking policy on in-flight streams per task.
4. Ramp test; watch tasks scale out before p95 TTFT crosses the target; save `describe-scaling-activities`.
5. Scale to zero or delete the stack.

**Checkpoint:** Why does CPU target tracking fail for streaming? What does the capacity estimate tell you that autoscaling cannot fix?

---

### Milestone 10 — Offline batch job and the final report
**Exam skills:** 4.2.3, 4.2.1, 4.2.6  
**AWS cost:** low (batch pricing; check supported models and discount); one full benchmark on the target model

#### Why this matters — a concrete scenario
Marketing wants every article re-summarized for a new prompt. Running 3,000 live calls during business hours spends the on-demand quota that the chat needs, and the chat p95 doubles. Batch inference runs on separate capacity at a lower price and is the right tool when nobody is waiting.

#### How it works
```
batch input JSONL in S3  ─► CreateModelInvocationJob ─► Submitted → InProgress → Completed (minutes to hours)
output JSONL in S3       ─► load into the pre-computed / summaries table
while it runs: run the interactive benchmark; p95 TTFT must stay within 20% of the earlier p95
final: re-run the full benchmark; table of each change → effect on TTFT, total, hit rate, cost per request
```
Batch availability for your model and Region, record format and role trust: **unverified, check current docs before implementing**.

#### What changes
| File | What changes |
|---|---|
| `scripts/batch_submit.py` | New. Build JSONL, submit, poll, load |
| `docs/results.md` | The before and after table and a one-paragraph recommendation |
| `README.md` | Links to results |

#### AWS resources
Same pattern as the batch milestone in `.claude/plans/domain4-project1-cost-aware-gateway.md` (M8).
- **Console:** **S3 → Create bucket** `srs-batch-<account-id>`; **IAM → Roles → Create role → Custom trust policy** (principal `bedrock.amazonaws.com`) with S3 read on input and write on output; **Amazon Bedrock → Batch inference → Create batch inference job**.
- **CLI:**
  ```bash
  aws bedrock create-model-invocation-job --job-name srs-summaries-001 --model-id <model-id> \
    --role-arn <role-arn> --input-data-config s3InputDataConfig={s3Uri=s3://srs-batch-$ACCOUNT_ID/in/input.jsonl} \
    --output-data-config s3OutputDataConfig={s3Uri=s3://srs-batch-$ACCOUNT_ID/out/} --region ap-southeast-2
  aws bedrock get-model-invocation-job --job-identifier <job-arn> --region ap-southeast-2
  ```

#### Implementation checklist
1. Submit one batch job over all articles (short summaries).
2. While it is in progress, run the interactive benchmark; confirm p95 TTFT within 20 percent of the earlier p95.
3. Re-run the full benchmark on the target model once; compare with the baseline.
4. Write the table and recommendation; complete the latency-optimized inference gap lab if your model supports it.

**Checkpoint:** Why does batch not compete with live chat? Which row of your final table would you show first to Product?

---

### Milestone 11 — Cleanup
Delete: ECS service, cluster, task definitions, the ALB and target group, ECR repository, scalable target and scaling policy (`aws application-autoscaling deregister-scalable-target`), the DynamoDB tables, the S3 buckets, the batch role, the Knowledge Base **and its vector store** (the main running cost; `aws bedrock-agent delete-knowledge-base`, verify with help), alarms, SNS topic, log groups. `cdk destroy` covers what CDK created; delete console-created pieces by hand. Keep `docs/decision-log.md`, `docs/retrieval-table.md` and `results/`. Never commit `.env` or account IDs.

---

## Definition of done

- [ ] `curl -N` against the service prints tokens as they arrive, and the first token appears well before the last.
- [ ] The benchmark prints p50, p95, p99 for TTFT and total for 40 questions at concurrency 1 and 10, saved in `results/`.
- [ ] The final run has TTFT p95 below the 3 second target, or the README explains with measurements which stage prevents it.
- [ ] A trace or stage-timer log shows retrieval and classification starting at the same time.
- [ ] The labelled retrieval set reports a hit rate for the baseline and each kept change, and the table shows which changes were rejected and why.
- [ ] A pre-computed question returns without a model invocation, shown from the absence of an invocation log entry or an unchanged counter.
- [ ] A load test above the concurrency limit produces 429 or queued responses, not unhandled exceptions, and the throttle count is lower with backoff on than off.
- [ ] The A/B table lists quality score, TTFT, total time and output tokens for both variants, with one variant chosen and a written reason.
- [ ] CloudWatch shows the custom metrics, and a ramp test triggers a scale-out event (`aws application-autoscaling describe-scaling-activities` lists it).
- [ ] A batch job completes and writes output to S3, and the interactive benchmark during the job stays within 20 percent of the earlier p95 TTFT.
- [ ] The README holds the before and after table and a one-paragraph recommendation.
- [ ] Teardown completed; no ECS service, ALB, vector store or table remains.

---

## Cost, Region, and account notes

- **Load tests spend real tokens.** 40 questions at 10 concurrent users, repeated, can reach thousands of calls. Use the small model for the classifier and most tuning runs. Cap `maxTokens`. Do the final full benchmark once on the model you plan to ship.
- **Throttling can affect the whole account.** Quotas are shared per model and Region. Check Service Quotas before a ramp test and run when nothing else uses the model.
- **Always-on pieces bill while idle:** Fargate, ALB, a NAT gateway (not needed here), OpenSearch, ElastiCache. Scale to zero or delete the stack when you stop. OpenSearch Serverless has a minimum OCU charge that can exceed the rest of the project, so prefer a managed Knowledge Base store and delete any collection the same day.
- **Batch inference is not instant.** Queued jobs can take minutes to hours. Do not put one on the interactive path. Supported models and the discount vary by model and Region.
- **Provisioned Throughput is not part of the default build.** It guarantees capacity, not lower latency per token. Use the capacity estimate to learn when it would make sense.
- **Streaming and load balancers have timeouts.** An ALB idle timeout of 60 seconds can cut a long stream, and some proxies buffer SSE. Test the full path with a long answer.
- **Region:** model availability, cross-Region inference profiles, latency-optimized options, batch support and Knowledge Base features differ by Region. Check each in `ap-southeast-2` before you build (**unverified, check current docs**). Keep resources in one Region.
- **Expected spend (guide: low tens of dollars** for a few days with the compute stack deleted overnight, a small managed retrieval store, a small model for tuning runs and a single full benchmark on the target model). Most of it is tokens from repeated benchmarks and the hourly cost of the ALB and service. Set a Budgets alert before M1, and a CloudWatch alarm on your token metric before M9 load tests.
- Never commit `.env`, API keys, or account IDs.

---

## Stretch ideas (from the guide)

A semantic cache that matches paraphrased questions by embedding distance, measuring hit rate and the risk of a wrong cached answer (built in `.claude/plans/domain4-project1-cost-aware-gateway.md`); stage timings through X-Ray or OpenTelemetry and a CloudWatch dashboard with a p95 TTFT widget and alarm (leads into `.claude/plans/domain4-project3-genai-observability.md`); a queue-based load-leveling path where non-urgent requests go on SQS when concurrency is saturated.

---

## Concept docs I suggest we write as we go

- `anatomy_of_llm_latency.md` (before M1): TTFT, output speed, total, perceived latency, the per-stage budget
- `streaming_end_to_end.md` (before M3): converse_stream events, SSE, proxy and ALB buffering and timeouts
- `retrieval_tuning_one_change_at_a_time.md` (before M5)
- `throttling_semaphores_and_retries.md` (before M7): quotas, adaptive versus standard retries, 429
- `scaling_on_custom_metrics.md` (before M9): why CPU is the wrong signal, capacity in tokens per minute
