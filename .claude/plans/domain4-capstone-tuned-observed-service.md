# Plan: Domain 4 / Capstone — tuned-observed-service

**Status:** Draft. No code or AWS resources created. Awaiting approval of the Decisions table before M1.  
**Study guide source:** `docs/domain/aip-c01-domain4-study-guide.html` → "Project workshop 4: Choosing your projects and covering every skill" → "Optional capstone: one tuned and observed service" (plus the skill coverage map, "What the projects leave out" and "Suggested order and effort" just above it)  
**Build after:** Domain 4 Projects 1, 2 and 3 are at least through their core milestones (P1 M1-M7, P2 M1-M8, P3 M1-M7). Their plans, whose milestone names this plan reuses:
- `.claude/plans/domain4-project1-cost-aware-gateway.md` (P1, `cost-aware-gateway`)
- `.claude/plans/domain4-project2-streaming-rag-service.md` (P2, `streaming-rag-service`)
- `.claude/plans/domain4-project3-genai-observability.md` (P3, `genai-observability`)

**Format reference:** the three plans above, `.claude/plans/domain3-capstone-governed-knowledge-assistant.md`, and the Plan Writing Standards and Implementation Guidance Standards in `AGENTS.md`.  
**Effort (study guide):** about 2 to 3 days for the capstone, per the guide's "Suggested order and effort" table. Planning estimate, not a measurement: M1-M3 are wiring and measurement, M4-M6 are the tuning loop. Stop at any milestone once it has taught you what you needed and keep the decision log.

---

## Decisions (proposed defaults — change any before M1)

| # | Question | Default |
|---|---|---|
| 1 | Region | `ap-southeast-2`. **M1 preflight** is the union of the three source preflights: the three model tiers, the classifier model, the judge model, embeddings, `CountTokens`, prompt caching, batch inference, application inference profiles, the Knowledge Base, X-Ray, anomaly detection alarms, invocation logging. Each is **unverified, check current docs before implementing**. One missing feature is resolved in M1 using the source plan's fallback, not discovered in M5. |
| 2 | Independence | New folder `tuned-observed-service`. Modules are **copied** from P1, P2 and P3 into local code, never imported across project folders (`AGENTS.md`). The "copied from" column in the repo layout lists every copy. Copy the file, run its original tests against it in the new folder, then edit, and note behaviour changes in the decision log. |
| 3 | IaC | CDK (Python). Console and CLI first in each milestone, codified at the end. |
| 4 | Python | 3.12. FastAPI, `boto3`, OpenTelemetry packages, `uv`. |
| 5 | Compute | ECS on Fargate behind an ALB with an ADOT collector sidecar (the P2 and P3 choice). One service, one task definition with two containers. Lambda is not used on the request path (SSE and in-process cache). |
| 6 | Front door | The FastAPI app behind the ALB; SSE streaming (P2). No API Gateway in this capstone. |
| 7 | Retrieval | The P2 Knowledge Base path and its kept tuning changes from `docs/retrieval-table.md`. The corpus is rebuilt here from synthetic articles. **Not** OpenSearch Serverless. |
| 8 | Caches | Exact cache (DynamoDB, TTL) and semantic cache (in-process index rebuilt from DynamoDB rows) from P1. **The P2 pre-computed table is the same exact-cache table** with a flag, not a separate service. Record this as a decision-log entry in M2. |
| 9 | Order of the gateway steps | budget → exact cache → semantic cache → (parallel: retrieval + classifier) → router → stream. The P1 rules-stage router replaces the P2 classifier where it can: only call the classifier model if the rules stage cannot decide. |
| 10 | Tags on every request | `tier`, `cache_status` (exact, semantic, precomputed, none, rejected), `retrieval_version`, `prompt_version`, `variant`. They go on EMF lines, spans and the usage record. EMF **dimensions** stay limited to `Model`, `Tier`, `CacheStatus`, `Environment` (cardinality; each distinct combination is a billed metric). |
| 11 | Baseline | Two baselines are saved once: P1's replay-set cost and quality baseline, and P2's latency baseline (TTFT and total p50/p95/p99 at concurrency 1 and 10). The capstone's own **combined baseline** (M3) is the first measurement of the joined service with every optimization **off**. |
| 12 | Tuning rule | Every tuning change is kept only if the dashboard and the golden check show it improves the target number without lowering the golden quality score below the agreed margin. This is the point of the capstone. |
| 13 | Data | Synthetic only: a fictional product with help articles (P2 style) and a fictional bank FAQ is **not** mixed in; use one domain, the P2 software-support domain, for the corpus, the replay set and the golden set. Invocation logs hold full prompts, so no real personal data. |
| 14 | Quality scoring | One judge model, different from the answer model, used by the replay run and the golden run. Same rubric in both. |
| 15 | Tests | Unit tests with fakes for the copied modules. The combined benchmark, replay run and golden run are the integration checks. No tests for infra. |
| 16 | Account | Sandbox account. Budgets alert before M1 work. Teardown at the end of every session: the stack costs hourly. |
| 17 | Decision log | One entry per milestone and per tuning change: options considered, the number that decided it, what you gave up (the guide's exam tip). |

---

## Problem statement

The support team from P2 now wants one service that is fast, cheap, and observable at once. Product keeps the P2 targets (first words in under 1.5 seconds, p95 TTFT under 3 seconds at launch traffic). Finance keeps the P1 target (cost per 1,000 requests down by at least 40 percent against the large-model baseline, quality within an agreed margin). The on-call engineer keeps the P3 requirement (answer "is it healthy, what does it cost, and why was this answer wrong" from data alone). Each team's change can break another's number: a cache hit changes the latency profile and the quality signal, a cheaper tier changes the golden score, a retrieval tweak changes the tokens per request.

Requirements:
1. One endpoint streams answers. A request passes the P1 gateway steps (budget, exact cache, semantic cache, router) and then the P2 retrieval path, with parallel independent stages.
2. Every request is tagged with a tier, cache status, retrieval version, prompt version and parameter variant, so the dashboard slices by them.
3. The P3 stack wraps the whole path: EMF metrics, traces across gateway, retrieval, tools-free model calls, invocation logging, anomaly alarms, vector store canary, golden dataset run.
4. The P2 load script runs against the joined service and cost per request is compared before and after caching.
5. At least three tuning changes (one per owner: a tier threshold, a chunk or retrieval setting, a temperature or token limit) are each kept or rejected from the dashboard numbers and the golden check, with a written reason.
6. A serious failure test: a bad cache entry, a throttled model, a stale vector index. Each is caught by a named signal.

**How the exam phrases it:** "which change gives the best result under a stated constraint" (lowest cost with no code change, lowest latency for a streaming UI). The capstone's decision log is your own bank of worked answers to those stems.

---

## Exam skills practiced

Every Domain 4 skill is practiced in P1-P3. The capstone repeats them at the **seams**. Milestone names in the "Source" column are the source-plan milestones copied or reused.

| Skill | What it asks | Capstone milestone | Source plan milestone |
|---|---|---|---|
| 4.1.1 | Token efficiency: estimation, pruning, response limits | M2, M5 | P1 M3 (Token budget and pruning) |
| 4.1.2 | Cost-effective model selection, tiering | M2, M5 | P1 M6 (Tiered routing with escalation), P1 M2 (price table and report) |
| 4.1.3 | High-performance systems: batching, utilization, scaling | M3, M6 | P1 M8 (Batch job), P1 M9 (Attribution and guards), P2 M9 (token metrics and scale) |
| 4.1.4 | Caching: prompt, exact, semantic | M2, M5 | P1 M4, M5, M7 |
| 4.2.1 | Responsive AI: streaming, parallel, pre-compute, benchmark | M2, M3, M5 | P2 M2, M3, M4, M6 |
| 4.2.2 | Retrieval performance | M5 | P2 M5 (Tune retrieval) |
| 4.2.3 | Throughput: concurrency, retries, batch | M2, M6 | P2 M7 (Concurrency control), P2 M10 |
| 4.2.4 | Model parameters and A/B | M5 | P2 M8 (A/B test) |
| 4.2.5 | Resource allocation and scaling | M6 | P2 M9 |
| 4.2.6 | Profiling and service communication | M3, M4 | P2 M1, M2 |
| 4.3.1 | Holistic observability | M3, M4 | P3 M2, M4, M5 |
| 4.3.2 | GenAI monitoring and anomalies | M4, M6 | P3 M3, M6, M9 |
| 4.3.3 | Integrated observability and traceability | M4 | P3 M3, M5 |
| 4.3.4 | Tool performance | Stretch (the capstone service has no tools) | P3 M7 |
| 4.3.5 | Vector store operations | M4 | P3 M8 |
| 4.3.6 | Troubleshooting, golden datasets | M5, M6 | P3 M9, M10 |

Skill 4.3.4 is deliberately not exercised: the capstone service has no tool calls. If you want it, add one tool and copy P3's `tool_decorator.py` as a stretch.

---

## Architecture

```
Client ──► ALB ──► tuned-observed-service (FastAPI on Fargate, with ADOT sidecar)
                      │  request_id, trace opened, tags: tier, cache_status, retrieval_version, prompt_version, variant
                      ▼
   1. Budget: normalize, count tokens, prune, set maxTokens       ─ cannot fit → reject, usage record, no model call
   2. Exact cache (DynamoDB, includes pre-computed answers)       ─ hit → stream stored answer
   3. Semantic cache (embed, scope, threshold)                    ─ hit → stream stored answer (matched question logged)
   4. Parallel stage (asyncio.gather):  retrieval (KB Retrieve, tuned)  |  classifier (only if rules cannot decide)
   5. Router: rules → tier (small | mid | large), params variant by stable hash of session id
   6. ConverseStream (cachePoint after static prefix, via application inference profile)
         first delta → TTFT; output check fails → escalate once to next tier
   7. Write caches, usage record, EMF line (tags), close trace
                      ▼
 CloudWatch: GenAIApp metrics + AWS/Bedrock metrics ─► dashboard (ops, business, cost-by-tier, cache, vector, golden rows)
             anomaly alarms, tool-free baselines, SNS      invocation logs (KMS, retention) ─► Logs Insights (by request_id)
             X-Ray traces (spans per stage)                 canary Lambda + golden runner (EventBridge Scheduler)

Feedback loop (the point of the capstone):
   dashboard shows where tokens, dollars and milliseconds go
        ─► change ONE setting (tier threshold | chunk size / top-k | temperature)
        ─► golden run + P2 load script ─► keep only if numbers improve and quality holds
```

A cache hit never reaches retrieval or the model, so cache status is the first slice on every chart: a latency or cost number is meaningless without it.

---

## Repo layout (follows AGENTS.md)

A new, independent top-level folder. Nothing is imported from another project. The last column records where each file starts from.

```
tuned-observed-service/
├── pyproject.toml / uv.lock / .python-version / .venv/
├── src/tuned_observed_service/
│   ├── app.py               ← FastAPI /ask (SSE), /feedback, /health                    (shape from P2 app.py + P3 /feedback)
│   ├── pipeline.py          ← orchestrates steps 1-7, tags, per-stage timers            (new; shape from P1 pipeline.py + P2 pipeline.py)
│   ├── bedrock_client.py    ← small Converse/ConverseStream wrapper, retry config       (written here, about 40 lines)
│   ├── tokens.py, pruning.py, normalize.py                                              (copied from P1)
│   ├── exact_cache.py       ← key, DynamoDB get/put, TTL, pre-computed flag             (copied from P1 exact_cache.py + P2 precomputed.py)
│   ├── semantic_cache.py                                                                (copied from P1)
│   ├── router.py            ← rules stage, classifier call, output check, escalation    (copied from P1)
│   ├── retrieval.py         ← Retrieve wrapper with the kept tuning toggles             (copied from P2 retrieval.py)
│   ├── limits.py            ← semaphore, 429 behaviour                                  (copied from P2)
│   ├── variants.py          ← stable hash of session id → params variant                (copied from P2)
│   ├── pricing.py           ← price table loader, cost arithmetic                       (copied from P1)
│   ├── timers.py                                                                         (copied from P2)
│   └── telemetry/
│       ├── logging.py, emf.py, tracing.py       ← JSON logging, EMF, OTel                (copied from P3)
│       └── tags.py          ← the five request tags, one function used everywhere        (new)
├── config/
│   ├── routing.json         ← tiers, rules, thresholds                                   (from P1)
│   ├── variants.json        ← parameter sets                                             (from P2)
│   └── prices.json                                                                       (from P1)
├── prompts/system.md        ← static prefix, version string in config
├── data/articles/           ← 100-300 synthetic articles + metadata sidecars              (from P2)
├── eval/
│   ├── replay_set.jsonl     ← >= 200 questions with expected answers                      (adapted from P1 eval/ to the support domain)
│   ├── near_dupes.jsonl                                                                  (from P1)
│   ├── retrieval_set.jsonl  ← >= 40 questions + expected article                          (from P2)
│   ├── benchmark.py         ← p50/p95/p99 TTFT and total at fixed concurrency            (from P2)
│   ├── run_replay.py, judge.py                                                           (from P1)
│   └── compare.py           ← one table: baseline vs a run, sliced by tags               (new)
├── golden/
│   ├── questions.jsonl      ← 40 questions                                               (adapted from P3 golden/)
│   └── run_golden.py        ← 3 repeats, judge, consistency, diff, metrics               (copied from P3)
├── lambdas/
│   ├── vector_canary.py, golden_runner.py                                                (copied from P3)
├── dashboards/dashboard.json ← built by scripts/build_dashboard.py                        (extended from P3)
├── queries/                 ← Logs Insights queries                                       (from P3)
├── scripts/                 ← preflight.py, build_dashboard.py, load_test.py, ramp.py, burst.py, drill.sh, teardown.sh
├── tests/                   ← tests copied from the source folders run first
├── infra/                   ← CDK (Python): ecs, alb, scaling, tables, buckets, logging, kms, alarms, schedules, profiles
├── Dockerfile
├── docs/                    ← decision-log.md, design-note.md, tuning-log.md, results.md
└── README.md
```

---

## Tech stack

| Piece | Choice | Why |
|---|---|---|
| Hosting | ECS on Fargate, ALB (idle timeout above the longest stream), ADOT sidecar | Streaming plus custom-metric scaling (P2) plus tracing (P3) in one task |
| Gateway steps | The P1 modules: budget, caches, router, price table, usage record | Cost levers placed before any model call |
| Retrieval path | The P2 modules: tuned Retrieve, parallel stage, semaphore, variants | Latency levers and the kept retrieval tuning |
| Observability | The P3 modules: EMF, OTel to X-Ray, invocation logging, alarms, canary, golden run | Metrics, traces, logs and active probes in one stack |
| Attribution | Application inference profiles per tier with cost allocation tags (P1 M9) | Splits cost by tier in Cost Explorer; the usage record handles same-day detail |
| Tuning loop | `eval/compare.py` over the usage table plus dashboard widgets sliced by tags | Every change kept only if numbers improve |
| Scaling | Application Auto Scaling target tracking on in-flight streams per task | The P2 scaling pattern on the joined service |

---

## Milestones

### Milestone 1 — Design note, budget guard, decision log, and preflight
**Exam skills:** 4.1.2, 4.2.5, 4.3.1 (planning)  
**Source milestones:** P1 M1 (Baseline, replay set and preflight), P2 M1, P3 M1  
**AWS cost:** nothing beyond the Budgets alert (free for the first few)

#### Why this matters — a concrete scenario
Three projects ago, each preflight was run for one service. In the capstone, discovering in M5 that `ap-southeast-2` does not offer one of the features (say the classifier model or latency-optimized inference) forces a rework after the architecture is frozen. And a sandbox with an ALB, Fargate tasks and a Knowledge Base left running over a weekend is how a learning project turns into a surprise bill. This milestone settles Region, targets, tags and the decision-log habit before anything is built.

#### How it works
```
preflight.py (union of P1, P2, P3):
   for each feature: call a cheap list/describe API in ap-southeast-2 → OK | MISSING
   MISSING → the source plan's fallback, recorded in the design note
design-note.md:
   targets (from the guide): TTFT first words < 1.5 s, p95 TTFT < 3 s, cost down >= 40% (your target), quality margin (your number)
   tag set: tier | cache_status | retrieval_version | prompt_version | variant
   the five numbers every tuning change is judged by: cost/req, TTFT p95, total p95, golden quality, cache hit rate
decision-log.md entry format:  Question | Options | Deciding number | What we gave up
```

#### What changes
| File | What changes |
|---|---|
| `docs/design-note.md` | New. Seams between the three projects, targets, tag set, risk register |
| `docs/decision-log.md` | New. Template and entry 1 (single FastAPI service, ECS Fargate) |
| `scripts/preflight.py` | New. Union of the three source preflights |
| `pyproject.toml` | New. `uv init`, pin 3.12, `uv add boto3 fastapi uvicorn httpx`, dev `pytest` |

#### AWS resources
**AWS Budgets alert**
- **Console:** **Billing and Cost Management → Budgets → Create budget → Customize (advanced) → Cost budget → Budget name** `tos-sandbox` → Monthly → amount → alert 80 percent actual and 100 percent forecasted → email → **Create budget**.
- **CLI:** `aws budgets create-budget --account-id $ACCOUNT_ID --budget file://budget.json --notifications-with-subscribers file://notif.json` (shapes: `aws budgets create-budget help`).

**Preflight**: no console path beyond the service consoles (**Amazon Bedrock → Model access / Knowledge bases / Batch inference / Inference profiles**, **X-Ray**, **CloudWatch → Alarms**). CLI list calls: `aws bedrock list-foundation-models`, `aws bedrock list-inference-profiles`, `aws bedrock-agent list-knowledge-bases`, `aws bedrock list-model-invocation-jobs` (verify each with help; Region support varies by feature).

#### Implementation checklist
1. Create the Budgets alert.
2. Run `scripts/preflight.py`; resolve every MISSING by the source plan's fallback; record it.
3. Write the design note: targets, tag set, the five numbers.
4. Create the folder `tuned-observed-service` and work only inside it.
5. Write decision-log entry 1.

**Checkpoint:** Why decide the tag set and the five judging numbers before writing code? What goes wrong if each team measures a different number?

---

### Milestone 2 — Wire the three folders together behind one endpoint
**Exam skills:** 4.1.1, 4.1.2, 4.1.4, 4.2.1, 4.2.3  
**Source milestones:** P1 M3-M7, P2 M3, M4, M6, M7  
**AWS cost:** low (model tokens at small scale; Knowledge Base vector store bills while it exists)

#### Why this matters — a concrete scenario
Copying modules is easy; joining them is where bugs hide. P1's cache returns a whole answer string, but P2's endpoint streams tokens. A cache hit must stream too, or the client code has two code paths. P1's router assumes the prompt is built before routing, but P2 retrieves in parallel with the classifier. Joining them forces you to decide the order of steps once, and to test every path (cache hit, retrieval path, rejected, escalated).

#### How it works
```
pipeline(question, session_id):
   tags = {tier: None, cache_status: None, ...}
   budget(question)                         → reject? set tags.cache_status="rejected", record, return
   exact_cache.get(key)                     → hit? tags.cache_status = "exact" | "precomputed"; stream stored text
   semantic_cache.get(embedding, scope)     → hit? tags.cache_status = "semantic"; log matched_question; stream stored text
   gather(retrieve(question), classify_if_needed(question))
   tier = router(rules, classifier_label, params variant)
   stream = converse_stream(tier model via inference profile, cachePoint, variant params)
   first delta → TTFT;   on output check failure → escalate once (tags.tier changes), restart stream
   write caches; record usage; emit EMF with tags
streaming a stored answer:  chunk the text and yield it as SSE (so the client sees the same event shape)
```
Check there is exactly one place where tags are set, and exactly one usage record per request.

#### What changes
| File | What changes |
|---|---|
| `src/.../*` copied modules | Copied from P1 and P2; their original tests run first |
| `pipeline.py`, `app.py`, `telemetry/tags.py` | New. Orchestration, SSE, tags |
| `config/routing.json`, `config/variants.json`, `config/prices.json` | Copied and merged |
| `docs/decision-log.md` | Entries: step order; pre-computed answers share the exact-cache table; classifier only when rules cannot decide |

#### AWS resources
Re-create (not import) what each source project had:
- **DynamoDB tables** for the exact and semantic caches: **DynamoDB → Create table** (`tos-exact-cache`, `tos-semantic-rows`, partition key `pk` String, On-demand, TTL attribute `expires_at`). CLI: `aws dynamodb create-table ...` and `aws dynamodb update-time-to-live ...` exactly as in `.claude/plans/domain4-project1-cost-aware-gateway.md` M5.
- **Knowledge Base** over the synthetic articles: as in `.claude/plans/domain4-project2-streaming-rag-service.md` M1 (Console: **Bedrock → Knowledge bases → Create knowledge base with vector store → Quick create → Sync**; CLI: `aws bedrock-agent start-ingestion-job ...`).
- **IAM task role** with: Converse and stream actions on the model and inference-profile ARNs (exact action names **unverified, check current docs**), `bedrock:Retrieve` on the KB, `dynamodb:GetItem` and `dynamodb:PutItem` on the two tables, X-Ray write, logs. Console: **IAM → Roles → Create role → Elastic Container Service Task → Add inline policy**. CLI: `aws iam create-role` and `aws iam put-role-policy`.

#### Implementation checklist
1. Copy the P1 and P2 modules; run each one's tests in the new folder.
2. Write `pipeline.py` with the step order above; one place sets tags.
3. Run locally with `uvicorn`; `curl -N` four paths: exact hit, semantic hit, retrieval path, rejected.
4. Confirm a cache hit streams with the same SSE shape as a model answer.
5. Write the decision-log entries.

**Checkpoint:** Why must a cache hit stream through the same SSE shape? What would break if tags were set in three places?

---

### Milestone 3 — Telemetry on every stage, and the combined baseline
**Exam skills:** 4.3.1, 4.2.6, 4.2.1  
**Source milestones:** P3 M2 (EMF), P3 M4 (Tracing), P2 M2 (Benchmark harness), P1 M1 (Baseline)  
**AWS cost:** low dollars (the combined baseline spends real tokens: run it once, save it)

#### Why this matters — a concrete scenario
You add caches, a router and parallel stages, and p95 TTFT improves, but you cannot say which change did it, or whether cost per request fell because of the router or because the replay set had many repeats. The fix is to measure the joined service with **every optimization off** first, so each switch has a before.

#### How it works
```
feature flags in config:  BUDGET, EXACT, SEMANTIC, ROUTER, PROMPT_CACHE, PARALLEL, STREAM
combined baseline = all flags off:  large model, long prompt, full history, sequential stages, non-streaming (or streaming only)
EMF line per request (dims: Model, Tier, CacheStatus, Environment; fields: request_id, retrieval_version, prompt_version, variant):
   InputTokens, OutputTokens, CacheReadTokens, CacheWriteTokens, EstimatedCostUSD,
   TTFTMs, TotalMs, RetrievalMs, ClassifierMs, QueueWaitMs
spans:  ask → [exact_cache, semantic_cache, retrieve, classify, model_call, escalate]   attrs: tags + token counts
run eval/benchmark.py at concurrency 1 and 10  +  eval/run_replay.py (P1 replay set)
save: results/combined_baseline.json   (immutable)
```
Dimensions are limited to `Model`, `Tier`, `CacheStatus`, `Environment`. `request_id` and `prompt_version` stay in the line, not in dimensions.

#### What changes
| File | What changes |
|---|---|
| `telemetry/emf.py`, `telemetry/tracing.py`, `timers.py` | Wired into `pipeline.py` at every stage |
| `config.py` | Feature flags |
| `eval/benchmark.py`, `eval/run_replay.py`, `eval/compare.py` | Run against the joined service |
| `results/combined_baseline.json` | New. Never overwritten |

#### AWS resources
- **Log group and metrics:** **CloudWatch → Log groups → Create log group** `/tos/app`, retention 30 days. CLI: `aws logs create-log-group --log-group-name /tos/app` and `aws logs put-retention-policy --log-group-name /tos/app --retention-in-days 30`. Metric check: **CloudWatch → Metrics → All metrics → GenAIApp** or `aws cloudwatch list-metrics --namespace GenAIApp`.
- **Deploy** the service (ECS Fargate, ALB with a raised idle timeout, ADOT sidecar, ECR image): console steps and CLI as in `.claude/plans/domain4-project2-streaming-rag-service.md` M9 and `.claude/plans/domain4-project3-genai-observability.md` M4. Use the console once, then codify in CDK.

#### Implementation checklist
1. Wire EMF and spans into every pipeline stage.
2. Deploy with the ADOT sidecar; confirm metrics and one trace for a request.
3. Turn all optimization flags off; run the benchmark and the replay set once.
4. Save `results/combined_baseline.json` and log the cost, TTFT and quality numbers.

**Checkpoint:** Why is the baseline "everything off" and not "the P2 service as it ended"? Why is it saved read-only?

---

### Milestone 4 — The dashboard, alarms, and logs for the joined service
**Exam skills:** 4.3.1, 4.3.2, 4.3.3, 4.3.5  
**Source milestones:** P3 M3, M5, M6, M8  
**AWS cost:** per-alarm and per-dashboard charges; invocation log ingestion per GB

#### Why this matters — a concrete scenario
After a prompt edit the dashboard shows cost per request dropping 30 percent. Good news, until you slice by cache status: the drop is entirely semantic-cache hits, because the new prompt version made the cache key change and ... no, the opposite, a stale semantic cache is serving answers from the old prompt. Only a dashboard sliced by the tags shows that "cost fell" and "quality fell" are the same event.

#### How it works
```
dashboard rows:
   ops:       requests by tier | tokens in/out | EstimatedCostUSD by tier | TTFT p50/p95 by CacheStatus | total p95 | throttles | errors
   cache:     hit rate by layer | tokens saved | semantic matched-similarity histogram
   business:  helpful rate | handoffs   (from /feedback)
   vector:    CanaryFound | retrieval ms | store metrics
   golden:    GoldenQuality | GoldenConsistency (by PromptVersion)
alarms:   token anomaly band | cost anomaly band | throttles | server errors | CanaryFound == 0 | GoldenQuality below floor
invocation logging: ON (KMS key, 30-day retention), requestMetadata carries request_id and tags
three saved Logs Insights queries (P3), plus one by tier and cache_status
```
Cost Anomaly Detection and the daily budget are created here too; they need days of history, so they are for the later tuning milestones and for the guide's gap lab.

#### What changes
| File | What changes |
|---|---|
| `scripts/build_dashboard.py`, `dashboards/dashboard.json` | Extended from P3 with tier, cache and vector rows |
| `lambdas/vector_canary.py` | Copied from P3, pointed at the capstone Knowledge Base |
| `queries/*.txt` | P3's three plus tier and cache slicing |
| `infra/` | Alarms, SNS topic, KMS key, invocation log group, canary schedule |

#### AWS resources
Follow the console and CLI paths in `.claude/plans/domain4-project3-genai-observability.md`: M3 (invocation logging with a KMS key and retention), M5 (`put-dashboard`), M6 (SNS topic, anomaly detection alarms: `aws cloudwatch put-anomaly-detector`, `aws cloudwatch put-metric-alarm`, Cost Anomaly Detection `aws ce create-anomaly-monitor`, daily `aws budgets create-budget`) and M8 (canary Lambda plus `aws scheduler create-schedule`). The same **unverified** items apply: the exact invocation-log field names, the anomaly-detection `put-metric-alarm` flag combination, and the store's own metric names.

#### Implementation checklist
1. Turn on invocation logging; confirm the same `request_id` appears in the app log and the invocation record.
2. Build the dashboard from code; run traffic; confirm every widget moves and slices by tag.
3. Create the alarms and the canary schedule; confirm the canary reports 1.
4. Remove the canary source; confirm the alarm fires within two periods; restore.
5. Create the Cost Anomaly monitor and daily budget.

**Checkpoint:** Which slice of the dashboard separates "cost fell because caches work" from "cost fell because answers got worse"? Why is it more useful than total cost?

---

### Milestone 5 — The tuning loop: change one setting, decide from the numbers
**Exam skills:** 4.1.1, 4.1.2, 4.1.4, 4.2.1, 4.2.2, 4.2.4, 4.3.6  
**Source milestones:** P1 M3-M7, P2 M5, M8, P3 M9  
**AWS cost:** low dollars per change (a replay run on the optimized path plus a golden run)

#### Why this matters — a concrete scenario
You lower the router's "simple" threshold so more traffic goes to the small model, and cost falls 12 percent. Two days later someone notices that the "how do I rotate a key without downtime" answer is missing a step. The dashboard showed cost and latency improving the whole time. Only the golden run would have shown the quality drop, and only if you looked at it **before** keeping the change. This milestone is the discipline: one change, one measurement set, one decision.

#### How it works
```
loop (for each candidate change):
   1. record the current numbers (the five from the design note) from the last kept run
   2. change ONE setting
   3. run: load script (P2 style, fixed prompts, fixed concurrency) + replay set + golden run
   4. compare with eval/compare.py: delta in cost/req, TTFT p95, total p95, golden quality, hit rate
   5. keep if the target number improved AND golden quality is within the margin; else revert
   6. write one line in docs/tuning-log.md: change | before → after | decision | reason

candidate changes (at least three, one per owner):
   router:    "simple" threshold or rules (cost lever, P1)
   retrieval: top-k, chunk size, metadata filter, hybrid (latency and relevance lever, P2)  → re-ingest if chunk size changes
   params:    temperature or maxTokens variant (quality and latency lever, P2)
optional:   semantic threshold, cachePoint on/off, escalation rule
also turn each optimization flag on one at a time from the baseline to attribute savings (compare.py by flag)
```
Chunk size changes require a re-sync of the Knowledge Base, which changes `retrieval_version` in the tags so old and new runs stay separable.

#### What changes
| File | What changes |
|---|---|
| `eval/compare.py` | Flag-by-flag and change-by-change comparison tables |
| `docs/tuning-log.md` | New. One line per tried change |
| `config/*.json` | The kept settings |
| `docs/results.md` | The per-flag attribution table |

#### AWS resources
- **Knowledge Base re-sync after a chunking change, console:** **Amazon Bedrock → Knowledge bases → (KB) → Data source → Edit → Chunking strategy** (a data source's chunking is fixed at creation in some configurations: **unverified, check current docs**; if so, create a second data source or KB and switch `retrieval_version`) → **Sync**. **CLI:** `aws bedrock-agent create-data-source ... --vector-ingestion-configuration file://chunking.json` and `aws bedrock-agent start-ingestion-job ...` (verify flag shapes with help).
- **Application inference profile per tier** with tags, if not created already: **console** (Bedrock → Inference profiles, if a create option is offered: **unverified, check current docs**) or CLI `aws bedrock create-inference-profile --inference-profile-name tos-tier-small --model-source copyFrom=<arn> --tags key=Project,value=tos key=Tier,value=small`. Then **Billing and Cost Management → Cost allocation tags → Activate**; CLI `aws ce update-cost-allocation-tags-status`.

#### Implementation checklist
1. Run the all-flags-on service once and save the first optimized numbers.
2. Turn flags on one at a time from the baseline; record each flag's saving.
3. Try at least three tuning changes, one per owner; log each decision.
4. Reject at least one change, and record the number that rejected it.
5. Compare against the P1 40 percent cost target and the P2 TTFT target.

**Checkpoint:** Why must golden quality be checked before keeping a cost win? Which tag would you slice by to find which tier lost the quality?

---

### Milestone 6 — Scaling, failure tests, and the final report
**Exam skills:** 4.1.3, 4.2.3, 4.2.5, 4.3.2, 4.3.6  
**Source milestones:** P2 M7, M9, P1 M8, M9, P3 M10  
**AWS cost:** Fargate and ALB hours during ramp tests; a batch job; model tokens for failure tests

#### Why this matters — a concrete scenario
Launch day with all optimizations on: the cache absorbs 40 percent of traffic, the rest scales on in-flight streams, and the on-call engineer opens the dashboard. Then a bad cache entry (wrong answer served for hours), a throttled model, and a stale vector index all happen in one month. The capstone is only finished when each of those is caught by a signal you named in advance, not by a customer.

#### How it works
```
scaling:   target tracking on InFlightStreamsPerTask (P2 M9); ramp test; describe-scaling-activities shows scale-out
capacity:  peak req/min × tokens/req × (1 - cache hit rate) vs model tokens-per-minute quota
batch:     nightly job (re-summarize / refresh pre-computed answers) via CreateModelInvocationJob; interactive p95 stays within 20%

failure drills (each: inject → first signal → time to detect → restore):
   1 bad cache entry (poison one exact-cache row with a wrong answer)  → golden run or feedback rate; matched-question audit; fix: bump prompt_version
   2 throttled model (load above quota)                              → throttle alarm; 429 and degrade to smaller tier; throttle count lower with controls on
   3 stale vector index (stop ingestion, add a doc)                  → CanaryFound = 0 alarm
   4 router sends hard questions to the small tier (threshold too low) → golden quality falls; escalation rate rises
   5 cost spike (burst of long prompts)                              → token anomaly alarm; budget step rejects over-budget requests
final report:  combined baseline vs final, by tag slice, with a one-paragraph recommendation
```
Provisioned Throughput, edge caching and latency-optimized inference remain gap labs from the guide: read or do them separately.

#### What changes
| File | What changes |
|---|---|
| `scripts/ramp.py`, `scripts/load_test.py`, `scripts/burst.py`, `scripts/drill.sh` | Copied and adapted |
| `infra/` | Scalable target and target tracking policy; batch bucket and role; schedule for golden run |
| `docs/results.md` | Final table, drill report, recommendation |
| `docs/decision-log.md` | Final entries; the five hardest decisions and the numbers behind them |

#### AWS resources
Follow the console and CLI paths already written in the source plans:
- Target tracking on a custom metric: `.claude/plans/domain4-project2-streaming-rag-service.md` M9 (`aws application-autoscaling register-scalable-target`, `put-scaling-policy`, `describe-scaling-activities`).
- Batch inference job, bucket and service role: `.claude/plans/domain4-project1-cost-aware-gateway.md` M8 (`aws bedrock create-model-invocation-job`).
- Golden run schedule and alarm: `.claude/plans/domain4-project3-genai-observability.md` M9 (`aws scheduler create-schedule`).
- To inject drill 1, **console:** **DynamoDB → Tables → tos-exact-cache → Explore table items → Edit item**; **CLI:** `aws dynamodb put-item --table-name tos-exact-cache --item file://poisoned.json`.

The same **unverified** items from the source plans apply: batch support and role trust for your model in `ap-southeast-2`, the custom-metric `CustomizedMetricSpecification` field names, and the model quotas to stay under during the ramp test.

#### Implementation checklist
1. Write the capacity estimate with the cache hit rate included.
2. Ramp test: confirm scale-out before p95 TTFT crosses the target.
3. Run the batch job during an interactive benchmark; confirm p95 within 20 percent.
4. Run the five drills; record signal, time to detect, restore.
5. Produce the final table and recommendation; complete the guide's gap labs if time allows.

**Checkpoint:** Which drill would your pre-capstone dashboards have missed? What would you page on, and what would you only chart?

---

### Milestone 7 — Cleanup and teardown
Stop schedules first (canary, golden run), then delete: the ECS service, cluster and task definitions, ALB and target group, ECR repository, scalable target and scaling policy, DynamoDB tables, S3 buckets (batch, golden reports, articles), the batch role, the Knowledge Base **and its vector store** (the main running cost), application inference profiles, alarms, anomaly detectors, SNS topic, dashboard, log groups (invocation logs hold full prompts), disable model invocation logging, KMS key (schedule deletion; it has a waiting period), Cost Anomaly monitor and budgets if you do not want to keep them. `cdk destroy` covers what CDK created; delete console-created pieces by hand. Check the console lists for ECS, ELB, DynamoDB, Knowledge bases, and CloudWatch alarms in `ap-southeast-2` for leftovers. Keep `docs/decision-log.md`, `docs/tuning-log.md`, `docs/results.md`, `results/combined_baseline.json`. Never commit `.env` or account IDs.

---

## Definition of done

The capstone is done when the **joined** system satisfies the three source projects' checks together, not each alone.

**Cost (P1)**
- [ ] The optimized path costs at least 40 percent less per 1,000 requests than the combined baseline (or your agreed target), and golden quality is within the agreed margin.
- [ ] A request over the route's input budget is rejected with no model call, and the usage log shows it.
- [ ] Two identical calls: write then read cache tokens, and one exact-cache hit. A reworded question in the same scope hits the semantic cache; in another scope it does not.
- [ ] With the cache backend stopped, the service still answers from the model.

**Latency and throughput (P2)**
- [ ] `curl -N` prints tokens as they arrive on every path, including a cache hit.
- [ ] The benchmark reports p50, p95, p99 for TTFT and total at concurrency 1 and 10, and final p95 TTFT is below 3 seconds, or the design note explains with measurements which stage prevents it.
- [ ] A trace shows retrieval and classification overlapping when the classifier runs.
- [ ] A load test above the concurrency limit gives 429 or queued responses, not unhandled exceptions.
- [ ] A ramp test triggers a scale-out event on the custom metric.

**Observability (P3)**
- [ ] Dashboard numbers match the sum of the usage fields in your logs for a one-hour window, and every chart slices by tier and cache status.
- [ ] Given a `request_id`, one saved query returns the app log lines and another returns the invocation record; the trace shows the stages.
- [ ] A token burst moves the anomaly alarm (or the results file records that the band was not trained yet), and the canary alarm fires within two periods when the source is removed.
- [ ] The golden run publishes quality and consistency, writes a diff, and the alarm fires when `maxTokens` is set too low.

**The capstone itself**
- [ ] At least three tuning changes are logged in `docs/tuning-log.md`, each kept or rejected from the numbers, and at least one was rejected.
- [ ] Each of the five drills is caught by a signal you named in advance, with time to detect recorded.
- [ ] The decision log has one entry per milestone and the design note records what broke at the seams.
- [ ] Teardown completed; no ECS service, ALB, vector store, schedule, or non-pending KMS key remains.

---

## Cost, Region, and account notes

- **Use a sandbox account.** Set the Budgets alert before any other work (M1).
- **The stack is hourly-billed.** Fargate tasks, the ALB, the Knowledge Base vector store, and any cache cluster bill while they exist. Delete or scale to zero between sessions. Avoid OpenSearch Serverless (minimum OCU charge) and NAT gateways.
- **The combined baseline and every replay run spend real tokens.** Run the baseline once. Use small models for tuning and the classifier, cap `maxTokens`, and do the final full benchmark once on the target model.
- **The golden run multiplies:** 40 questions x 3 repeats x a judge call is 240 model calls per run. Run it nightly and per kept change, not per commit. In this capstone it also runs once per tuning change, so budget for it.
- **Load tests can throttle the whole account.** Check Service Quotas first; run when nothing else uses the model.
- **Custom metrics** bill per unique dimension combination: keep dimensions to `Model`, `Tier`, `CacheStatus`, `Environment`. Tags like `prompt_version` and `request_id` stay in the log line.
- **Invocation logs hold full prompts.** Use synthetic data, a KMS key, short retention, tight IAM, and delete the group at the end. Guardrail masking changes only the API response, not the log.
- **Cost Anomaly Detection needs days of spend history**; allow for it and rely on the token alarm and budget meanwhile.
- **Region:** confirm every feature in `ap-southeast-2` in M1 (**unverified, check current docs**); keep all resources in one Region.
- **Expected spend:** the guide gives no figure for the capstone. Planning estimate, not a measurement: roughly the sum of the three projects' runs minus what you reuse, dominated by the hourly ALB, Fargate and vector store and by replay and golden runs. Keep tokens small and tear down nightly.
- Never commit `.env`, API keys, or account IDs.

---

## Stretch ideas (from the guide and the source plans)

Add the Domain 3 safety layers in front of the caches so a blocked prompt is never cached; add one tool and P3's tool telemetry to exercise skill 4.3.4; feed per-prompt-version cost and latency into the dashboard; Bedrock Intelligent Prompt Routing against your own router; CloudFront or API Gateway cache in front of an idempotent FAQ endpoint (the guide's edge caching gap); a Bedrock model evaluation job in place of the minimal judge (Domain 5); AgentCore observability if you convert the service to an agent.

---

## Concept docs I suggest we write as we go

- `capstone_seams_checklist_d4.md` (before M2): what breaks when three working services are joined (SSE shape on cache hits, step order, one place for tags)
- `slicing_metrics_by_tag.md` (before M4): why cost and latency numbers are meaningless without cache status
- `tuning_one_change_at_a_time.md` (before M5): the five numbers and the keep-or-revert rule
- `failure_drills_d4.md` (before M6): the five drills, expected first signal, paging versus charting

Reuse the concept docs from the source plans where they exist (`where_genai_money_goes.md`, `anatomy_of_llm_latency.md`, `emf_and_metric_cardinality.md`, `golden_runs_vs_live_metrics.md`).
