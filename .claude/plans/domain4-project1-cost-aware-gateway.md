# Plan: Domain 4 / Project 1 — cost-aware-gateway

**Status:** Draft. No code or AWS resources created. Awaiting approval of the Decisions table before M1.  
**Study guide source:** `docs/domain/aip-c01-domain4-study-guide.html` → "Project 1: A cost-aware GenAI gateway" (Project workshop 1, Chapter 1, Task 4.1), plus the skill coverage map, "What the projects leave out" and "Suggested order and effort" in the closing workshop  
**Build after:** Chapter 1 (Task 4.1, Implement cost optimization and resource efficiency strategies) and its labs  
**Format reference:** `.claude/plans/domain3-project1-safety-gateway.md`, `.claude/plans/domain1-project3-prompt-governance-service.md`  
**Sibling plans:** `.claude/plans/domain4-project2-streaming-rag-service.md`, `.claude/plans/domain4-project3-genai-observability.md`, `.claude/plans/domain4-capstone-tuned-observed-service.md`  
**Effort (study guide):** about 2 to 3 days for this project (the guide's estimate for a developer who has finished Chapter 1). Planning estimate, not a measurement: M1-M7 run as a local FastAPI app plus scripts with no deployed infrastructure, so stop at any milestone once it has taught you what you needed and keep the decision log.

---

## Decisions (proposed defaults — change any before M1)

| # | Question | Default |
|---|---|---|
| 1 | Region | `ap-southeast-2`. **M1 preflight** confirms, in that Region, the three model tiers, `CountTokens`, prompt caching on the chosen models, batch inference, application inference profiles, and the embedding model. Support differs by model and Region and some models need a cross-Region inference profile ID instead of a base model ID. Availability in `ap-southeast-2` is **unverified, check current docs before implementing**. |
| 2 | Tiers | A small, a mid, and a large model, all from one provider family to keep the request shape and the price table simple. Exact model IDs are chosen in M1 from `list-foundation-models` and `list-inference-profiles`. Confirm each supports Converse and, for the mid and large tiers, prompt caching. |
| 3 | IaC | CDK (Python), to match the Domain 2 and Domain 3 plans. The guide's default is Terraform; either is valid. Console and CLI first for each resource, codified in M9. |
| 4 | Python | 3.12. FastAPI app, `boto3`, `uv`. Numeric work for the semantic index with plain `numpy` (add only if needed). |
| 5 | Compute | ECS on Fargate (guide default): one long-running FastAPI container, so an in-process cache and warm clients are possible. M1-M8 run locally with `uvicorn`; the container is built and deployed in M9. Lambda is the valid alternative (the in-process cache is lost between environments, so lean on DynamoDB). |
| 6 | Exact cache | DynamoDB on-demand table with a TTL attribute. No VPC, no hourly cost. ElastiCache is the valid alternative at high request rates and bills while it exists. |
| 7 | Semantic cache | **In-process vector index** over embeddings (rebuilt at start from the DynamoDB rows) for the lab. Production notes in M7 say what changes (pgvector, MemoryDB, OpenSearch). **Not** OpenSearch Serverless: it bills a minimum number of capacity units while the collection exists. |
| 8 | Embedding model | Titan Text Embeddings V2 or another Bedrock embedding model that exists in your Region. Confirm in M1. |
| 9 | Routing config | A JSON file in `config/` (routing table, thresholds, price table). AppConfig is the stretch. The point in M6 is that routing is data, not code. |
| 10 | Relation to Domain 1 P1 | The guide says to copy the Converse wrapper, retry config and routing config from `genai-model-gateway` if you built it. Per `AGENTS.md`, write a **new small wrapper** here (about 40 lines). Copy by hand if you want the older shape, never import across folders. |
| 11 | Data | Synthetic only. A fictional retail bank: about 12 fake FAQ and policy texts, 3,000-token system prompt and policy preamble written by you. No real customer data. The replay set holds no personal data. |
| 12 | Replay set | At least 200 questions, about 60 percent simple lookups, many reworded near-duplicates, some multi-turn conversations, each with an expected answer or a short rubric. Keep it in `eval/`. |
| 13 | Targets | Optimized path costs at least **40 percent less** per 1,000 requests (the guide's example, pick your own), quality score no more than an agreed margin below baseline. Pick the margin in M1, for example 3 points on a 100-point rubric score. |
| 14 | Quality scoring | A short rubric plus an LLM judge on a cheap model (judge model different from the answer model). Domain 5 covers judges properly; a minimal one is enough here. |
| 15 | Tests | Unit tests with fakes for the normalizer, pruner, hash key, router rules, cost arithmetic, similarity threshold logic. The replay run is the integration test. No tests for infra. |
| 16 | Account | A sandbox account. AWS Budgets alert before M1 work. |

---

## Problem statement

A retail bank runs a customer help assistant for cards, fees, and transfers. It launched on one large model with a 3,000-token system prompt and policy preamble, the full chat history on every turn, and no limit on answer length. Usage tripled in a quarter and the monthly Bedrock bill went from a rounding error to a line item that finance asked about. One week of invocation logs showed three patterns:

- About 60 percent of questions are simple lookups ("what is the overseas ATM fee?") that a small model answers equally well.
- About a third of questions are near-duplicates of a short list of popular ones.
- Every request resends the same 3,000-token prefix, and long conversations carry the whole transcript.

Requirements:
1. Every request has a token budget. The gateway estimates input tokens, prunes history to fit, and sets `maxTokens` per route. A request that cannot fit is rejected with a clear message and **no model call**.
2. A router classifies each request as simple, standard, or complex and sends it to a small, mid, or large model. Routing rules are data, not code.
3. The static part of the prompt is served from Bedrock prompt caching, and the gateway reports cache write and read tokens for every call.
4. Exact repeats are answered from a response cache with a TTL. Near-duplicates are answered from a semantic cache with a similarity threshold and a scope, so one tenant's or product's answer never reaches another.
5. Every request is tagged with a feature and tier. A script produces a cost report: spend by tier, cache hit rates, tokens saved, cost per 1,000 requests before and after.
6. A nightly job summarizing the previous day's transcripts runs as a Bedrock **batch inference job**, not as live calls.
7. A replay test sends at least 200 historical questions through the baseline path and the optimized path and compares cost and answer quality.

Build the gateway in front of Bedrock that enforces all of this in code and configuration, with metrics that prove the savings.

**How the exam phrases it:** "reduce inference cost without changing the application", "most requests are repetitive", "a small percentage of queries need the most capable model", "the same long system prompt is sent with every request". Each phrase points at one lever:

| Phrase | Lever |
|---|---|
| A large static prefix repeats | Prompt caching (model still writes a fresh answer) |
| Whole questions repeat | Exact response cache, then semantic cache |
| Difficulty varies | Tiered routing |
| Nobody waits for the result | Batch inference |
| Who spends what | Application inference profiles with cost allocation tags |

The best answer under a cost constraint usually combines two levers and never trades away a stated quality or safety requirement.

---

## Exam skills practiced

| Skill | Description | Where practiced |
|---|---|---|
| 4.1.1 | Token efficiency: estimation and tracking, context pruning, response size limits | M3 |
| 4.1.2 | Cost-effective model selection: tiering by query complexity, price-to-performance measurement | M1, M2, M6, M10 |
| 4.1.3 | High-performance FM systems: batching for offline work, utilization and spend monitoring | M8, M9 (Provisioned Throughput is reading only, see below) |
| 4.1.4 | Intelligent caching: prompt caching, deterministic request hashing, semantic caching | M4, M5, M7 (edge caching is a named gap, see below) |

Not built here (cover by reading or the gap labs from the guide, each about an evening or less; check current availability and pricing in your Region first):
- **Provisioned Throughput (4.1.3).** Bills per model unit per hour with a commitment option, and not every model supports it. Do the break-even calculation by hand: your tokens per minute against the unit's rated capacity and hourly price, and write one sentence on when on-demand with cross-Region inference beats it.
- **Edge caching (4.1.4).** Put an API Gateway stage cache or a CloudFront distribution in front of one deterministic endpoint, call it twice, and compare latency and invocation count in the metrics.
- Bedrock Intelligent Prompt Routing, model evaluation jobs: stretch ideas.

---

## Architecture

```
Client ──POST /chat──► Gateway service (FastAPI)
                          │
                 1. Budget step: normalize, count tokens (CountTokens, else chars/4 + margin),
                    prune history, set route maxTokens
                          ├─ cannot fit ─► reject (no model call, usage record "rejected")
                 2. Exact cache: sha256(normalized question + model id + prompt version + params)
                          ├─ hit ─► return stored answer (cache: exact, zero model tokens)
                 3. Semantic cache: embed question, nearest in same scope, similarity >= threshold
                          ├─ hit ─► return stored answer (cache: semantic, embedding cost only)
                 4. Router: rules stage ─► (else) one-label classifier on smallest model
                          ▼
                    tier: small | mid | large   (model id, maxTokens, cachePoint yes/no from config)
                 5. Bedrock Converse (system prompt + cachePoint, via application inference profile)
                          ├─ output check fails ─► escalate once to next tier, record escalation
                 6. Record usage (tokens in/out, cache read/write, tier, model, cache result, latency)
                 7. Write exact + semantic caches ─► return answer
                          ▼
              usage table (DynamoDB or JSONL) + CloudWatch EMF metrics ─► cost report script

Offline:  nightly job ─► JSONL in S3 ─► CreateModelInvocationJob (batch) ─► output in S3 ─► report
```

A request passes through four cheap decisions before it spends a token: budget, exact cache, semantic cache, router. Both caches are written **after** the model call, and a hit never calls the model. The router only runs on a double miss.

The three caches differ in risk:

| Mechanism | Fresh answer? | Main risk | Mitigation |
|---|---|---|---|
| Prompt caching | Yes, model still generates | Prefix below model minimum silently not cached | Check prefix size; nothing dynamic before the cache point |
| Exact cache | No, stored answer | Stale answer after a prompt change | Prompt version in the key; TTL |
| Semantic cache | No, stored answer | Wrong answer that looks right | Scope, conservative threshold, store matched question, never cache personal-data or account-dependent requests |

---

## Repo layout (follows AGENTS.md)

```
cost-aware-gateway/
├── pyproject.toml / uv.lock / .python-version / .venv/
├── src/cost_aware_gateway/
│   ├── app.py              ← FastAPI: /chat, /metrics-report
│   ├── pipeline.py         ← orchestrates budget → caches → router → model → record
│   ├── bedrock_client.py   ← small Converse wrapper + botocore retry config (written here)
│   ├── tokens.py           ← CountTokens call, chars/4 fallback, estimate-vs-actual logging
│   ├── pruning.py          ← keep system prompt, last N turns, short summary of older turns
│   ├── normalize.py        ← trim, lowercase, collapse whitespace
│   ├── exact_cache.py      ← sha256 key, DynamoDB get/put with TTL
│   ├── semantic_cache.py   ← embed, in-process index, scope, threshold, matched-question audit
│   ├── router.py           ← rules stage + one-label classifier + output check + escalation
│   ├── usage.py            ← usage record writer
│   ├── pricing.py          ← price table loader, cost arithmetic
│   ├── metrics.py          ← EMF helpers
│   └── config.py           ← env, thresholds, paths
├── config/
│   ├── routing.json        ← tiers, model ids, maxTokens, rules, cachePoint flags
│   └── prices.json         ← per-1,000-token prices with a date and a source note
├── prompts/                ← system prompt + policy preamble (versioned file, version string in config)
├── tests/                  ← normalize, pruning, key, router rules, pricing, threshold logic
├── eval/
│   ├── replay_set.jsonl    ← >= 200 questions with expected answer or rubric
│   ├── near_dupes.jsonl    ← labelled near-duplicate pairs (same / different) for the threshold sweep
│   ├── run_replay.py       ← baseline path vs optimized path
│   └── judge.py            ← rubric + LLM judge
├── scripts/                ← preflight.py, cost_report.py, batch_submit.py, burst.py, kill_cache.sh
├── batch/                  ← nightly summarizer input builder
├── results/                ← baseline.json, per-milestone runs (saved, do not re-run the baseline)
├── infra/                  ← CDK (Python): ECS service, DynamoDB tables, S3, roles, profiles, alarms, budget
├── Dockerfile
├── docs/                   ← decision-log.md, design-note.md, results.md
└── README.md
```

---

## Tech stack

| Piece | Choice | Why |
|---|---|---|
| Token estimation | Bedrock Runtime `CountTokens` where supported, chars/4 fallback with margin, `usage` block of each Converse response, `maxTokens` in `inferenceConfig` | Estimate protects the budget before the call, usage records the truth after. Compare to tune the fallback |
| Tiers and routing | Small, mid, large model; rules stage plus one-label classifier call; routing table as JSON | Routing as data moves a route between tiers without a deploy |
| Prompt caching | `cachePoint` block after the static system prompt; read `cacheReadInputTokens` and `cacheWriteInputTokens` from `usage` | Cuts cost and latency on the repeated prefix with a fresh answer |
| Exact cache | DynamoDB, TTL attribute | Serverless, cents at this volume, no VPC |
| Semantic cache | Bedrock embedding model plus in-process index | Fine for a lab; production notes in M7 |
| Offline work | Bedrock batch inference (`CreateModelInvocationJob`) from JSONL in S3 | Priced below on-demand for supported models (check current support and discount) |
| Attribution | Application inference profiles with cost allocation tags, a per-request usage record, Cost Explorer, Budgets | Tags split one model's spend by feature and tier; the usage record gives per-request detail billing data does not |
| Metrics | CloudWatch EMF (tokens, cache hits by layer, tier mix, escalations) and a Python report over the usage table | Shows which lever does the work and what it costs in quality |
| Hosting | ECS on Fargate behind an ALB (guide default) | Long-lived process, in-process cache. Alternatives: Lambda, ECS on EC2, EKS. App Runner is closed to new customers. Step Functions or an EventBridge schedule plus Lambda for the nightly job, not the request path |

---

## Milestones

### Milestone 1 — Baseline, replay set, and preflight
**Exam skills:** 4.1.2 (price-to-performance needs a baseline)  
**AWS cost:** low dollars. The baseline path uses the large model with the long prompt on 200+ requests. **Run it once and save the results.**

#### Why this matters — a concrete scenario
A team adds a cache and a router, says "we cut cost by half", and cannot show it: nobody recorded what one request cost before the change, the test questions differ from the production mix, and nobody measured whether answers got worse. Every later milestone here is compared with this one run, so it must be saved and never re-run casually (it is the most expensive run in the project).

#### How it works
```
replay_set.jsonl, one object per line:
  {"id":"q017","text":"What is the overseas ATM fee?","kind":"simple","scope":"retail-cards",
   "expected":"AUD 3 per withdrawal ...","conv":null}
  {"id":"q118","text":"overseas cash machine charge?","kind":"near_dupe_of","of":"q017",...}
  {"id":"q190","kind":"multi_turn","conv":[{"role":"user",...},{"role":"assistant",...}], ...}
kinds: ~60% simple, ~25% near-duplicates, ~10% standard, ~5% complex and multi-turn

baseline path = large model + full 3,000-token prompt + full history + no maxTokens limit
for each question:  Converse → write usage record {tokens in/out, model id, latency ms, answer}
judge each answer against expected (rubric 0-100) → quality score
→ results/baseline.json : cost and quality numbers (cost uses the M2 price table)
```
The set must include near-duplicates and multi-turn items, otherwise the caches and pruning have nothing to prove.

#### What changes
| File | What changes |
|---|---|
| `pyproject.toml` | New. `uv init`, pin 3.12, `uv add boto3 fastapi uvicorn`, dev: `pytest` |
| `scripts/preflight.py` | New. Lists model IDs, checks `CountTokens`, prompt caching support, batch support, embeddings, in the Region |
| `prompts/system.md` | New. A 3,000-token system prompt and policy preamble |
| `eval/replay_set.jsonl`, `eval/near_dupes.jsonl` | New. At least 200 questions plus labelled near-duplicate pairs |
| `src/.../bedrock_client.py`, `usage.py`, `eval/run_replay.py`, `eval/judge.py` | New. Baseline path, usage record, judge |
| `docs/decision-log.md` | New. One entry per milestone: options considered, the number that decided it, what you gave up |

#### AWS resources
**AWS Budgets alert (do this first)**
- **Console:** **Services → Billing and Cost Management → Budgets → Create budget → Customize (advanced) → Cost budget → Budget name** `cag-sandbox` → **Period** Monthly → **Budgeted amount** (your cap) → **Alert threshold** 80 percent of actual and 100 percent of forecasted → **Email recipients** → **Create budget**.
- **CLI:**
  ```bash
  aws budgets create-budget --account-id $ACCOUNT_ID \
    --budget file://budget.json --notifications-with-subscribers file://notif.json
  ```
  JSON shapes: verify with `aws budgets create-budget help`.

**Model access and preflight**
- **Console:** **Services → Amazon Bedrock → Model access** (or the equivalent page in the current console, **unverified, check current docs**) → enable the three tier models and the embedding model. Check each model's page for supported features (prompt caching, batch) and Region.
- **CLI:**
  ```bash
  aws bedrock list-foundation-models --region ap-southeast-2 --by-output-modality TEXT
  aws bedrock list-inference-profiles --region ap-southeast-2
  aws bedrock-runtime help | grep -i count     # confirm a CountTokens operation exists in your CLI/boto3 version
  ```
  Whether `CountTokens` is supported for your chosen models in `ap-southeast-2` is **unverified, check current docs before implementing**.

#### Implementation checklist
1. Create the budget alert.
2. Run preflight; for each MISSING feature, pick the stated fallback (for example the chars/4 estimator when `CountTokens` is unsupported) and write it in `docs/decision-log.md`.
3. Write the 3,000-token synthetic system prompt and at least 200 questions with expected answers.
4. Build the baseline path (large model, full prompt, full history, no limits) with a usage record per call.
5. Run it **once**, judge it, save `results/baseline.json`. Do not re-run.
6. Pick the quality margin and the cost target and write them in the design note.

**Checkpoint:** Why must the replay set contain near-duplicates and multi-turn items? Why is the baseline run the one to protect from re-runs?

---

### Milestone 2 — The price table and the cost report
**Exam skills:** 4.1.2, 4.1.3 (utilization monitoring)  
**AWS cost:** nothing beyond M1 (reads saved usage records)

#### Why this matters — a concrete scenario
Finance asks "what does a thousand requests cost now versus last month?" and the only source is the monthly bill, which lags and cannot split by lever. If the gateway cannot compute cost per request itself, no lever can be credited or blamed. A config-driven price table plus one report script gives the same answer for on-demand runs and test runs.

#### How it works
```
config/prices.json (copied from the current Bedrock pricing page, with a date):
  {"as_of":"2026-11-30","models":{"<model-id>":{"in":..,"out":..,"cache_write":..,"cache_read":..,"batch_factor":..}}}
usage record: {request_id, tier, model, in_tokens, out_tokens, cache_read, cache_write, cache_result, latency_ms}
cost(record) = in*p_in + out*p_out + cache_write*p_cw + cache_read*p_cr   (per 1,000 tokens)
report: total cost, cost per 1,000 requests, tokens by model, later: by tier and cache layer
check: pick one request, compute by hand, compare with console or billing data
```
Prices are not hard-coded in code and are not from this plan: read them from the pricing page when you build (**unverified, check current docs before implementing**).

#### What changes
| File | What changes |
|---|---|
| `config/prices.json`, `src/.../pricing.py` | New. Table with a date, cost arithmetic |
| `scripts/cost_report.py` | New. Total, per 1,000 requests, tokens by model |
| `tests/test_pricing.py` | New. Known tokens give a known cost, cache read and write priced separately |

#### Implementation checklist
1. Fill `prices.json` from the Bedrock pricing page; record the date.
2. Write `pricing.py` and the test with hand-computed numbers.
3. Run the report on `results/baseline.json` and save the baseline cost per 1,000 requests.
4. Verify one request against the Bedrock console metrics or billing data (billing lags, so use CloudWatch token counts for the same-day check).

No AWS resource is created in this milestone, so no Console/CLI pair is needed. CloudWatch check: **CloudWatch → Metrics → All metrics → AWS/Bedrock → By Model Id** for token counts, or CLI `aws cloudwatch list-metrics --namespace AWS/Bedrock --region ap-southeast-2` (metric names **unverified, check current docs**).

**Checkpoint:** Why does the report price cache reads and writes separately from normal input tokens? What breaks if `prices.json` has no date?

---

### Milestone 3 — Token budget and pruning
**Exam skills:** 4.1.1  
**AWS cost:** cents (replay on the large model with shorter prompts, or the mid tier for speed)

#### Why this matters — a concrete scenario
A customer chats for 40 turns. Turn 41 carries the entire transcript plus the 3,000-token prefix, so a simple "thanks" costs more than the first real question. A burst of pasted statements pushes requests over the context limit and the model call fails after you have already paid for part of the work. Counting before calling, pruning to fit, and capping the answer stops both.

#### How it works
```
request ─► normalize ─► count input tokens
              CountTokens(model, messages)            (if supported)
              else ceil(len(chars)/4 * 1.15)          (fallback with a 15% safety margin, tune in this milestone)
        ─► over route input budget?
              yes ─► prune: keep system prompt, keep last N turns, replace older turns by a short summary
              still over ─► reject: HTTP 413-style message "Question too long, please shorten", no model call
        ─► inferenceConfig.maxTokens = route answer limit
after the call: log estimate_in vs usage.inputTokens → error % per request
```
Pruning drops *older* turns first; the system prompt and the latest user message are never dropped. The summary of older turns is a short stored string (a cheap model call or a template), not a full transcript.

#### What changes
| File | What changes |
|---|---|
| `tokens.py`, `pruning.py` | New |
| `pipeline.py` | Budget step first; rejection path writes a usage record with `cache_result="rejected"` and zero tokens |
| `config/routing.json` | Per-route `input_budget` and `max_tokens` |
| `tests/test_pruning.py` | System prompt kept, last N turns kept, oversize rejected, estimator error within margin on samples |
| `docs/results.md` | Estimate error table, tokens saved by pruning |

#### AWS resources
`CountTokens` is an API call, not a resource. Permission: the app role needs an IAM action for it; the action name is **unverified, check current docs before implementing** (do not assume it is `bedrock:InvokeModel`).
- **Console:** nothing to create. Look at **IAM → Roles → (your task role) → Permissions** after the first `AccessDeniedException` to see which action the error names.
- **CLI:** none for creation. Test call shape: `aws bedrock-runtime help` and check for `count-tokens` in your CLI version.

#### Implementation checklist
1. Implement `tokens.py` with the real call and the fallback behind one function.
2. Implement pruning and the route budgets; add rejection.
3. Log estimate versus actual; adjust the fallback margin until the estimate is within a few percent and never below actual on the sample.
4. Re-run the replay on the optimized-so-far path; record tokens per request and cost.
5. Test: a request larger than the route budget returns a clear rejection and the usage log shows no model call.

**Checkpoint:** Why prune older turns and not the system prompt? What is the cost of a too-small fallback margin?

---

### Milestone 4 — Prompt caching
**Exam skills:** 4.1.4, 4.1.1  
**AWS cost:** cents (two calls to confirm, then a replay run)

#### Why this matters — a concrete scenario
Every one of 200 requests sends the same 3,000-token preamble at full input price. Prompt caching charges the prefix at a premium once and at a discounted read rate for later requests inside the cache lifetime. The model still writes a fresh answer, so this is the safest lever. It silently does nothing if the prefix is shorter than the model's minimum cacheable size, which is why people conclude "caching doesn't work".

#### How it works
```
messages / system:
  system = [ {"text": <static system prompt + policy preamble>},
             {"cachePoint": {"type": "default"}} ]      ← everything before this is the cached prefix
  messages = [ ...dynamic history and the new question... ]   ← nothing dynamic before the cache point

call 1: usage.cacheWriteInputTokens > 0, cacheReadInputTokens == 0   (prefix written, premium)
call 2 (within TTL): usage.cacheReadInputTokens > 0                  (prefix read, discounted)
prefix too short or model unsupported: both fields 0 and no error     ← the silent failure
```
Each model has a minimum prefix size and a cache lifetime. Both are **unverified, check current docs before implementing** for your chosen models, and check the fields are exposed in `ap-southeast-2` responses.

#### What changes
| File | What changes |
|---|---|
| `bedrock_client.py` | Add `cachePoint` to the system block when `routing.json` says so for the tier |
| `usage.py`, `pricing.py` | Record and price cache read and write tokens |
| `scripts/cost_report.py` | Cache read share, saving from cache reads |
| `docs/decision-log.md` | Minimum prefix size found, savings measured |

#### AWS resources
No new resource. Prompt caching is a request parameter.
- **Console:** **Amazon Bedrock → Playgrounds → Chat**, choose a model that supports caching and check the model's feature list in its model page (UI layout **unverified, check current docs**).
- **CLI:** 
  ```bash
  aws bedrock-runtime converse --model-id <model-id> --region ap-southeast-2 \
    --system file://system-with-cachepoint.json --messages file://msg.json
  ```
  Verify the JSON shape of `--system` with `aws bedrock-runtime converse help`.

#### Implementation checklist
1. Move the static prompt and preamble to the front; add the cache point; keep timestamps and user names after it.
2. Send two identical-prefix calls; confirm write tokens then read tokens in `usage`.
3. If both are zero, test a longer prefix to find the minimum and write it down.
4. Update the cost report; re-run the replay; record the saving.

**Checkpoint:** Why can prompt caching never serve a wrong answer, while the semantic cache can? What puts a cache hit at risk if you add the current time to the system prompt?

---

### Milestone 5 — Exact response cache
**Exam skills:** 4.1.4  
**AWS cost:** cents (DynamoDB on-demand)

#### Why this matters — a concrete scenario
"What's the overseas ATM fee?", "what is the overseas atm fee", and "What is the overseas ATM fee? " are the same question to a human and three model calls to a naive gateway. Normalization plus a SHA-256 key catches them for zero model tokens. The key must include the prompt version: otherwise after you edit the system prompt, the cache happily serves answers written under the old one.

#### How it works
```
normalized = collapse_ws(lower(trim(question)))
key = sha256(normalized | model_id | prompt_version | inference params)
get(key): hit  → return stored answer (+ metadata: stored_at, prompt_version)
          miss → continue the pipeline; after the model call put(key, answer, ttl=now+N)
bypass: if the request contains account data (account number pattern, "my balance") → skip the cache
prompt_version bumped v7 → v8: every old key stops matching, no flush needed
cache backend down (timeout / error) → treat as miss, log, continue to the model (never fail the request)
```
DynamoDB deletes expired items some time after the TTL passes, not instantly, so read the TTL attribute in the application too and ignore expired items.

#### What changes
| File | What changes |
|---|---|
| `normalize.py`, `exact_cache.py` | New |
| `pipeline.py` | Exact lookup before the router; fail-open on cache errors |
| `infra/` or console | DynamoDB table `cag-exact-cache` with TTL attribute |
| `tests/test_normalize.py`, `tests/test_key.py` | Case, whitespace, same key; different prompt version, different key |

#### AWS resources
- **Console:** **Services → DynamoDB → Tables → Create table → Table name** `cag-exact-cache` → **Partition key** `pk` (String) → **Table settings: Customize → Capacity mode: On-demand** → **Create table**. Then **table → Additional settings → Time to Live (TTL) → Turn on → TTL attribute name** `expires_at`.
- **CLI:**
  ```bash
  aws dynamodb create-table --table-name cag-exact-cache \
    --attribute-definitions AttributeName=pk,AttributeType=S \
    --key-schema AttributeName=pk,KeyType=HASH --billing-mode PAY_PER_REQUEST --region ap-southeast-2
  aws dynamodb update-time-to-live --table-name cag-exact-cache \
    --time-to-live-specification Enabled=true,AttributeName=expires_at --region ap-southeast-2
  ```
- **IAM** (task role): `dynamodb:GetItem` and `dynamodb:PutItem` on the table ARN only.

#### Implementation checklist
1. Create the table with TTL.
2. Implement normalization, key, get and put; unit test key behaviour.
3. Two identical questions: one model call, one exact hit.
4. Bump `prompt_version`: the same question misses until re-warmed.
5. Stop the cache backend (point the client at a bad table name): the gateway still answers from the model.
6. Replay: report the exact-hit rate and saving.

**Checkpoint:** Why is the prompt version in the key? What does fail-open mean here, and why is it right for a cache but wrong for a safety layer?

---

### Milestone 6 — Tiered routing with escalation
**Exam skills:** 4.1.2  
**AWS cost:** low dollars (full replay across three tiers; run once per tuning round)

#### Why this matters — a concrete scenario
60 percent of questions are simple lookups, and the large model costs many times the small one for the same answer. But a router that sends a hard question to the small model produces a bad answer nobody sees until a complaint. So the router needs a safety net: when the small model's answer fails a simple check, retry once on the next tier and count the escalation, so quality problems show up as a metric.

#### How it works
```
rules stage (no model call):
  short question matching a known intent        → small
  has attachment, or "compare" / multi-part ask → large
  else                                          → classifier stage
classifier stage: one call to the smallest model, maxTokens ~5, returns "simple"|"standard"|"complex"

tier → {model_id, max_tokens, cache_point, escalate_to}   (from config/routing.json)

call tier model → output check:
   empty | refusal pattern | invalid format → escalate once to next tier, record escalation=1
   still fails on the top tier              → return a safe message, record failure
```
The routing table and the rules live in `config/routing.json`, so moving a route between tiers is a config change.

```
before:  every request → large model
after:   simple 60% → small    standard 30% → mid    complex 10% → large
         escalations tracked: if escalation rate on "simple" is 20%, the rules or the small tier are wrong
```

#### What changes
| File | What changes |
|---|---|
| `router.py` | New. Rules, classifier call, output check, single escalation |
| `config/routing.json` | Tier definitions, rules |
| `pipeline.py` | Router after both caches |
| `tests/test_router.py` | Rule matches, classifier output parsing, escalation order, no infinite loop |
| `docs/results.md` | Tier mix, escalation rate, quality score per tier |

#### AWS resources
No new resource. Model access for all three tiers must be enabled (see M1); the app role needs `bedrock:InvokeModel` and the Converse permission shape on each model ARN (and on any inference profile ARN you use), listed explicitly, not `*`. Exact action names for Converse are **unverified, check current docs before implementing**.
- **Console:** **IAM → Roles → (task role) → Add permissions → Create inline policy → JSON**, resource list of three model ARNs.
- **CLI:** `aws iam put-role-policy --role-name cag-task-role --policy-name invoke-tiers --policy-document file://tiers-policy.json`

#### Implementation checklist
1. Write `routing.json` and the router; unit test rules and escalation.
2. Run the replay; read the tier mix, escalation rate, and quality score per tier.
3. If quality on the small tier is below the margin, change the rules (config only), re-run.
4. Record cost per 1,000 requests.

**Checkpoint:** What does a high escalation rate on the simple tier tell you? Why is the classifier given `maxTokens` of a few tokens?

---

### Milestone 7 — Semantic cache
**Exam skills:** 4.1.4  
**AWS cost:** cents (embeddings); no vector store service in the lab

#### Why this matters — a concrete scenario
"overseas cash machine charge" is not an exact repeat of "overseas ATM fee", but the answer is identical. A semantic cache answers it for the cost of one embedding. The same trick can answer "what is the fee for **business** cards" with the answer for personal cards, and the customer is misled with a confident wrong answer. So the cache is scoped, the threshold is tuned on labelled pairs, and every hit stores the matched question for audit.

#### How it works
```
embed(question) ─► nearest neighbour among stored questions with the SAME scope and prompt_version
  cosine similarity >= threshold  → hit: return stored answer, log matched_question + similarity
  else                            → miss
stored: {question, answer, scope, prompt_version, embedding, stored_at}
never store: requests containing personal data or depending on the caller's account

threshold sweep on eval/near_dupes.jsonl (labelled same / different):
  t     hit rate   wrong answers
  0.80  62%        4
  0.90  48%        1
  0.93  41%        0   ← pick the highest hit rate with zero wrong answers
```
(The table is an illustration of the shape of the result, not measured values.)

Production notes for the decision log: a lab index lives in process and is lost on restart (rebuilt from DynamoDB rows); production would use pgvector on Aurora, MemoryDB or ElastiCache with vector search, or OpenSearch; encrypt at rest, short TTL, same retention rules as other customer data stores.

#### What changes
| File | What changes |
|---|---|
| `semantic_cache.py` | New. Embed, index, scope filter, threshold, matched-question log |
| `pipeline.py` | Semantic lookup after exact miss; write after model call |
| `infra/` or console | DynamoDB table `cag-semantic-rows` (same shape as the exact table, TTL on) |
| `eval/near_dupes.jsonl`, `scripts/sweep_threshold.py` | New. Labelled pairs, hit-rate versus wrong-answer sweep |
| `tests/test_semantic.py` | Scope isolation, threshold edge, personal-data bypass |

#### AWS resources
- **Console (table):** same steps as M5 with table name `cag-semantic-rows`, partition key `pk`, TTL attribute `expires_at`. Embedding model: **Amazon Bedrock → Model access** (enable the embedding model).
- **CLI:**
  ```bash
  aws dynamodb create-table --table-name cag-semantic-rows \
    --attribute-definitions AttributeName=pk,AttributeType=S --key-schema AttributeName=pk,KeyType=HASH \
    --billing-mode PAY_PER_REQUEST --region ap-southeast-2
  aws dynamodb update-time-to-live --table-name cag-semantic-rows \
    --time-to-live-specification Enabled=true,AttributeName=expires_at --region ap-southeast-2
  aws bedrock-runtime invoke-model --model-id <embedding-model-id> --region ap-southeast-2 \
    --body '{"inputText":"overseas ATM fee"}' --cli-binary-format raw-in-base64-out out.json
  ```
  Request body field names depend on the embedding model: **unverified, check the model's documentation**.

#### Implementation checklist
1. Implement the index with scope and prompt-version filters.
2. Build 30 or more labelled same / different pairs, including tricky "different" ones (personal versus business card).
3. Sweep the threshold; choose the highest hit rate with zero wrong answers; write the sweep in the decision log.
4. Test: a reworded question in the same scope hits; the same one in another scope misses.
5. Replay: record hit rate, wrong-answer count, saving.

**Checkpoint:** Why scope the cache, and why store the matched question? Which of the three caches would you switch off first if you found a wrong answer in production?

---

### Milestone 8 — Batch job for offline work
**Exam skills:** 4.1.3  
**AWS cost:** low (batch is priced below on-demand for supported models; check current support and discount)

#### Why this matters — a concrete scenario
A nightly job summarizes yesterday's 5,000 transcripts. Running it live competes with customers for the same on-demand quota, costs full price, and nobody is waiting for the output. Batch inference takes a JSONL file, runs it on its own schedule, and writes results to S3.

#### How it works
```
batch/build_input.py ─► JSONL in S3:  {"recordId":"t001","modelInput":{<model request body>}}  (shape per model)
CreateModelInvocationJob(
    jobName, modelId, roleArn (service role with S3 access), inputDataConfig, outputDataConfig)
status poll: Submitted → InProgress → Completed (minutes to hours, not instant)
output JSONL in S3 ─► summarizer report ─► cost at the batch rate (prices.json batch_factor)
compare with the same summaries run live
```
Batch is not offered for every model, the S3 bucket must be in the same Region, and the job role needs access to the bucket (**unverified, check current docs before implementing**: supported models in `ap-southeast-2`, minimum record count, exact record format, role trust policy).

#### What changes
| File | What changes |
|---|---|
| `batch/build_input.py`, `scripts/batch_submit.py` | New. Build JSONL, submit, poll, read output |
| `scripts/cost_report.py` | Batch line item at the batch rate |
| `infra/` or console | S3 bucket, batch service role |
| `docs/results.md` | Live versus batch cost and time for the same summaries |

#### AWS resources
- **Bucket, console:** **S3 → Create bucket → Bucket name** `cag-batch-<account-id>` → Region `ap-southeast-2` → Block all public access on → Default encryption SSE-S3 or SSE-KMS → **Create bucket**. **CLI:** `aws s3 mb s3://cag-batch-$ACCOUNT_ID --region ap-southeast-2`; `aws s3 cp batch/input.jsonl s3://cag-batch-$ACCOUNT_ID/in/input.jsonl`.
- **Service role, console:** **IAM → Roles → Create role → Custom trust policy** (principal `bedrock.amazonaws.com`, with a `aws:SourceAccount` condition) → attach an inline policy for `s3:GetObject`, `s3:ListBucket` on the input prefix and `s3:PutObject` on the output prefix. **CLI:** `aws iam create-role --role-name cag-batch-role --assume-role-policy-document file://trust.json` then `aws iam put-role-policy ...`. Trust policy conditions: **verify against current docs**.
- **Submit the job, console:** **Amazon Bedrock → Batch inference → Create batch inference job → Job name, Model, Input data S3 location, Output data S3 location, Service role → Create**. **CLI:**
  ```bash
  aws bedrock create-model-invocation-job --job-name cag-nightly-001 --model-id <model-id> \
    --role-arn <batch-role-arn> \
    --input-data-config s3InputDataConfig={s3Uri=s3://cag-batch-$ACCOUNT_ID/in/input.jsonl} \
    --output-data-config s3OutputDataConfig={s3Uri=s3://cag-batch-$ACCOUNT_ID/out/} --region ap-southeast-2
  aws bedrock get-model-invocation-job --job-identifier <job-arn> --region ap-southeast-2
  ```
  Verify flag shapes with `aws bedrock create-model-invocation-job help`.
- **Scheduling later:** an EventBridge scheduled rule plus Lambda, or Step Functions. Not the request path.

#### Implementation checklist
1. Create the bucket and role.
2. Build a small JSONL (for example 100 transcripts) and submit; poll to completion.
3. Read the output and add the batch cost to the report.
4. Run the same 100 summaries live; compare cost and wall-clock time.
5. Write down when batch is the right choice and when it is not (anything a user waits for).

**Checkpoint:** Why can't a batch job sit on the interactive path? What would you check first if the job stays in Submitted?

---

### Milestone 9 — Attribution, spend guards, deploy, and failure tests
**Exam skills:** 4.1.3, 4.1.2  
**AWS cost:** an ECS service and ALB bill hourly while up; delete between sessions

#### Why this matters — a concrete scenario
Finance asks what the support bot and the search feature each cost in Bedrock when both call the same model. IAM principal attribution says who called, not which feature. Separately, on a Friday a bug loops long prompts and the monthly bill is ruined before anyone sees the Monday report. An application inference profile per tier or feature with cost allocation tags answers the first; an alarm on tokens per minute and a Budgets alert answer the second. The failure tests prove the gateway degrades instead of falling over.

#### How it works
```
create_inference_profile(name, modelSource.copyFrom=<model or system profile ARN>, tags=[{Project, Tier}])
app calls Converse with modelId = <inference profile ARN>   → spend attributable by tag
activate the tag as a cost allocation tag in Billing → appears in Cost Explorer after about a day
alarm: EMF TokensPerMinute > threshold  → SNS
Budgets: monthly alert (M1) + optional daily budget

failure tests (each must degrade, not crash):
  1. burst of long prompts           → budget step rejects or prunes; no model call for rejects; alarm moves
  2. request over route budget       → clear rejection, usage log shows no model call
  3. cache backend down              → falls through to the model
  4. model throttled (ThrottlingException) → retry with backoff, then degrade to a smaller tier
```

#### What changes
| File | What changes |
|---|---|
| `bedrock_client.py` | Use inference profile ARN as `modelId`; retry config; throttle fallback to smaller tier |
| `metrics.py` | EMF: tokens, cache hits by layer, tier mix, escalations, rejections |
| `Dockerfile`, `infra/` | Container image, ECR repo, ECS Fargate service, ALB, task role, log group, alarm, SNS topic |
| `scripts/burst.py`, `scripts/kill_cache.sh` | Failure tests |
| `docs/results.md` | Failure test outputs; Cost Explorer tag split |

#### AWS resources
- **Application inference profiles, console:** profile creation is documented as API or CLI driven; check **Amazon Bedrock → Inference and Assessment → Inference profiles** in the console for a create option in your account (**unverified, check current docs**). **CLI:**
  ```bash
  aws bedrock create-inference-profile --inference-profile-name cag-tier-small \
    --model-source copyFrom=<foundation-model-or-system-profile-arn> \
    --tags key=Project,value=cag key=Tier,value=small --region ap-southeast-2
  aws bedrock list-inference-profiles --type-equals APPLICATION --region ap-southeast-2
  ```
  Verify flags with `aws bedrock create-inference-profile help`. IAM must allow invoking the profile ARN and the underlying model ARN: **unverified, check current docs**.
- **Cost allocation tag, console:** **Billing and Cost Management → Cost allocation tags → select `Project`, `Tier` → Activate**. **CLI:** `aws ce update-cost-allocation-tags-status --cost-allocation-tags-status TagKey=Project,Status=Active` (verify with help). Tags take about a day to appear in Cost Explorer.
- **Alarm, console:** **CloudWatch → Alarms → Create alarm → Select metric → (namespace `CostAwareGateway`) → TokensPerMinute → Statistic Sum, Period 1 minute → Threshold → SNS topic → Create**. **CLI:**
  ```bash
  aws cloudwatch put-metric-alarm --alarm-name cag-token-burst --namespace CostAwareGateway \
    --metric-name TokensPerMinute --statistic Sum --period 60 --evaluation-periods 1 --threshold 50000 \
    --comparison-operator GreaterThanThreshold --treat-missing-data notBreaching \
    --alarm-actions <sns-topic-arn> --region ap-southeast-2
  ```
  The threshold is an example; derive yours from the replay peak. Metric name is whatever your EMF line defines (`aws cloudwatch list-metrics --namespace CostAwareGateway`).
- **Deploy, console:** **ECR → Create repository → `cag`**; push the image; **ECS → Clusters → Create cluster → Fargate**; **Task definitions → Create → image from ECR, task role**; **Clusters → Services → Create → Load balancer (Application Load Balancer) → target group health check `/health`**. **CLI:** `aws ecr create-repository --repository-name cag`, `docker build/tag/push`, `aws ecs register-task-definition --cli-input-json file://taskdef.json`, `aws ecs create-service --cluster cag --service-name cag --task-definition cag --desired-count 1 --launch-type FARGATE --network-configuration ...`. The long ECS and ALB CLI chains are easier through CDK; use the console once to see the pieces, then codify.

#### Implementation checklist
1. Create one application inference profile per tier with tags; call Converse through them.
2. Activate the tags; confirm they appear in Cost Explorer after the delay.
3. Add the token-burst alarm and confirm the Budgets alert exists.
4. Run the four failure tests and save outputs under `tests/failure_outputs/`.
5. Containerize, deploy to Fargate behind an ALB; run the replay against the deployed URL.
6. Scale the service to zero or delete the stack when finished.

**Checkpoint:** Why do tags need a day to show, and what do you use in the meantime? Why does the fallback on throttling go to a *smaller* tier?

---

### Milestone 10 — The final comparison
**Exam skills:** 4.1.2, 4.1.3, 4.1.4, 4.1.1  
**AWS cost:** low dollars (one optimized run; do not re-run the baseline)

#### Why this matters — a concrete scenario
The CFO asks "did it work, and what did we give up?" A single table answers: cost per 1,000 requests before and after, hit rates by layer, tier mix, escalations, latency, and quality. Without it you cannot say which lever earned its risk.

#### How it works
```
run_replay.py --path baseline   (loaded from results/baseline.json, not re-run)
run_replay.py --path optimized  (full pipeline on the deployed or local gateway)
table:
  metric                         baseline   optimized
  cost per 1,000 requests        ...        ...   (target: >= 40% lower)
  tokens per request in/out      ...
  hit rate: exact / semantic     -          ...
  tier mix                       100% large ...
  escalation rate                -          ...
  p50 / p95 latency              ...
  quality score (judge)          ...        within margin?
per-lever saving ÷ risk → which saved the most, which saved the least for its risk
```

#### What changes
| File | What changes |
|---|---|
| `eval/run_replay.py` | Final comparison output |
| `docs/results.md`, `docs/decision-log.md` | The table and a one-paragraph recommendation |

#### Implementation checklist
1. Run the optimized path on the same 200+ questions.
2. Produce the comparison table and the quality by tier table.
3. Write down which lever saved the most and which was least worth its risk.
4. Complete the guide's gap labs if time allows (Provisioned Throughput break-even, edge caching, latency-optimized inference is Project 2's).

**Checkpoint:** If quality dropped 6 points and cost fell 55 percent, what would you change first, and which table row tells you where?

---

### Milestone 11 — Cleanup
Delete: the ECS service, cluster, task definitions, ALB and target group, ECR repository (images cost storage), the DynamoDB tables, the S3 batch bucket, the batch role, the application inference profiles (`aws bedrock delete-inference-profile`, verify with help), the alarm, the SNS topic, the log groups. `cdk destroy` covers what CDK created; delete console-created pieces by hand. Keep `docs/decision-log.md` and `results/baseline.json`. Cost allocation tags stay activated (free). Never commit `.env` or account IDs.

---

## Definition of done

- [ ] Running the replay on the baseline and optimized paths prints a comparison table, and the optimized path costs at least 40 percent less per 1,000 requests (or your agreed target).
- [ ] The optimized quality score is within the agreed margin of baseline on the same 200+ questions, and the report shows quality by tier.
- [ ] A request longer than the route input budget returns a clear rejection and the usage log shows no model call for it.
- [ ] Two consecutive identical calls show `cacheWriteInputTokens` greater than zero and then `cacheReadInputTokens` greater than zero in the usage record.
- [ ] Two identical questions produce one model call and one exact-cache hit. A reworded question in the same scope produces a semantic hit, and the same one in a different scope does not.
- [ ] The semantic cache returns zero wrong answers on the labelled pairs, and the threshold is written down with the sweep that justified it.
- [ ] Changing the prompt version causes cache misses until the new version is warm, with no stale answer served.
- [ ] With the cache backend stopped, the gateway still answers every request from the model.
- [ ] The nightly batch job completes from JSONL in S3 and its cost appears in the report at the batch rate.
- [ ] Cost Explorer or the usage table shows spend split by tier or feature tags, and the budget alert is in place.
- [ ] A throttled model leads to retry with backoff and then a smaller tier, not an unhandled error.
- [ ] Teardown completed; no ECS service, ALB, endpoint or table remains.

---

## Cost, Region, and account notes

- **The replay test is the cost trap.** Each run sends 200+ requests; the baseline uses the large model with the long prompt and is the expensive one. Run the baseline once, store results, re-run only the optimized path while tuning. Use short answers and cap `maxTokens`.
- **Region:** confirm in `ap-southeast-2` your models, `CountTokens`, prompt caching, batch inference, and application inference profiles (all **unverified, check current docs before implementing**). Some features need a cross-Region inference profile instead of a base model ID.
- **Prompt caching is silently ignored** when the prefix is below the model's minimum size. A cache that "does nothing" is usually a prefix that is too short.
- **Batch inference** is not offered for every model, needs a service role with S3 access, and a bucket in the same Region.
- **Vector stores bill while they exist.** OpenSearch Serverless has a minimum OCU charge; ElastiCache and MemoryDB bill hourly. The lab avoids all three with an in-process index.
- **A semantic cache stores answers.** Do not cache personal data. Apply the same retention rules as any customer-data store: short TTL, encryption at rest.
- **ECS Fargate and ALB bill by the hour.** Delete or scale to zero between sessions. No NAT gateway is needed here.
- **Expected spend (guide: a few dollars for the whole build** with small models for most traffic, short answers, and a replay set of a few hundred questions). Most of it is re-running the baseline and any vector store or cache cluster left running. DynamoDB, S3, and the compute charges stay at cents for this volume. Check current Bedrock, embedding, and hosting pricing pages first. Set the Budgets alert before M1.
- Never commit `.env`, API keys, or account IDs.

---

## Stretch ideas (from the guide)

Bedrock Intelligent Prompt Routing for one route compared against your own router; CloudFront or API Gateway caching in front of the idempotent FAQ endpoint; replace the rubric with a Bedrock model evaluation job and LLM judge (Domain 5); feed the usage table into the Domain 4 observability project (`.claude/plans/domain4-project3-genai-observability.md`) so cost and token metrics appear on a dashboard with alarms; put the Domain 3 safety layers in front of the caches so a blocked prompt is never cached.

---

## Concept docs I suggest we write as we go

- `where_genai_money_goes.md` (before M3): input tokens, output tokens, cache read and write, batch, with one request costed by hand
- `three_caches_compared.md` (before M4): prompt, exact, semantic: what each stores, what each risks
- `routing_as_data.md` (before M6): rules stage, classifier stage, escalation as a quality metric
- `inference_profiles_and_cost_tags.md` (before M9): system versus application profiles, tags, the one-day delay
- `batch_vs_on_demand.md` (before M8)
