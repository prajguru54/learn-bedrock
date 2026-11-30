# Plan: Domain 4 / Project 3 — genai-observability

**Status:** Draft. No code or AWS resources created. Awaiting approval of the Decisions table before M1.  
**Study guide source:** `docs/domain/aip-c01-domain4-study-guide.html` → "Project 3: An observability stack for a GenAI app" (Project workshop 3, Chapter 3, Task 4.3), plus the skill coverage map, "What the projects leave out" and "Suggested order and effort" in the closing workshop  
**Build after:** Chapter 3 (Task 4.3, Implement monitoring systems for GenAI applications) and its labs  
**Format reference:** `.claude/plans/domain3-project1-safety-gateway.md`, `.claude/plans/domain1-project3-prompt-governance-service.md`  
**Sibling plans:** `.claude/plans/domain4-project1-cost-aware-gateway.md`, `.claude/plans/domain4-project2-streaming-rag-service.md`, `.claude/plans/domain4-capstone-tuned-observed-service.md`  
**Effort (study guide):** about 3 to 4 days for this project (the guide's estimate for a developer who has finished Chapter 3). Planning estimate, not a measurement: M1-M4 are one afternoon each of mostly local work, M5-M9 add alarms, schedules and a scheduled Lambda, and M10 is a drill. The guide notes this is the most useful project to run against P1 and P2 traffic, so keep their load scripts. Stop at any milestone once it has taught you what you needed and keep the dashboard JSON.

---

## Decisions (proposed defaults — change any before M1)

| # | Question | Default |
|---|---|---|
| 1 | Region | `ap-southeast-2`. **M1 preflight** confirms the answer and judge models, Knowledge Bases, X-Ray, CloudWatch anomaly detection alarms, and model invocation logging in that Region. All **unverified, check current docs before implementing**. Keep all resources in one Region. |
| 2 | Compute | ECS on Fargate (guide default): a steady service lets you see utilization and scaling metrics beside the GenAI ones. M1-M5 run the app locally with `uvicorn` against real AWS; M4 onwards needs the container to run the ADOT sidecar, so deploy at M4. Alternatives: Lambda (use Powertools for AWS Lambda for EMF and tracing helpers), ECS on EC2, EKS, EC2. App Runner is closed to new customers. |
| 3 | Tracing | OpenTelemetry with the AWS Distro for OpenTelemetry (ADOT) collector as a sidecar, exporting to X-Ray (guide default). The X-Ray SDK is the valid alternative. AgentCore Observability if you move the tools into an agent (stretch). |
| 4 | Metrics | EMF log lines for per-request custom metrics; the built-in `AWS/Bedrock` metrics; `put_metric_data` only for scheduled jobs with no log line. |
| 5 | IaC | CDK (Python), matching the other plans (guide default is flexible). Console and CLI first for each resource, codified at the end of each milestone. |
| 6 | Python | 3.12. FastAPI, `boto3`, `opentelemetry-*` packages (versions pinned at M4), `uv`. |
| 7 | Knowledge Base | A small managed Knowledge Base (quick-create or your Region's managed store). **Not** OpenSearch Serverless unless you already run one (always-on OCU charge). The vector store health milestone needs the store's own metrics, which differ by store type: **unverified, check current docs before implementing**. |
| 8 | Data | **Synthetic only.** About 30 fake product and policy documents, a JSON file of fake orders and stock (`orders.json`, `stock.json`). Invocation logs hold the full prompt and completion, so no real personal data ever touches this project. |
| 9 | Tools | Three plain Python functions over local JSON: `get_order_status`, `check_stock`, `start_return`. |
| 10 | Dimensions | Only `Model`, `Tool`, `Environment`. `request_id` and `user_id` stay in the log line and out of dimensions (each distinct dimension combination is a separate billed custom metric). |
| 11 | Cost figures | **Estimated cost** is computed from a price table in config (copied from the Bedrock pricing page with a date) and labelled as an estimate everywhere it appears. |
| 12 | Golden dataset | 40 questions, 3 repeats each, judged by a small model against accepted answers. Runs on a schedule and on prompt or model change, never on every commit. |
| 13 | Scheduled work | EventBridge Scheduler triggering a Lambda for the vector canary and the golden run (guide default for the canary; Step Functions with a Map state is a good fit for the golden run if you want built-in retries). Schedules are stopped between sessions. |
| 14 | Relation to other projects | The guide says to copy the small pieces you need (Converse wrapper, retrieval helper, tool functions) from an earlier project. Per `AGENTS.md`, write a new small wrapper here. Copy by hand if you want older shapes, never import across folders. |
| 15 | Invocation log sink | CloudWatch Logs group with a KMS key and 30-day retention (guide). S3 plus Athena is the stretch. |
| 16 | Tests | Unit tests with fakes for the EMF line builder, the tool decorator, the cost arithmetic, the consistency score and the diff. Alarms, dashboards and drills are proven by the drills. No tests for infra. |
| 17 | Account | Sandbox account. Budgets alert before M1 work. |

---

## Problem statement

An online electronics retailer runs a support assistant. It answers product and policy questions from a Knowledge Base and calls three tools: `get_order_status`, `check_stock`, `start_return`. It has been live a month. On Monday the support lead says "the assistant feels worse" and the Bedrock bill is up 40 percent. Nobody can say whether either claim is true, when it started, or which change caused it. The error-rate graph is flat, because every call returned HTTP 200.

Build an observability stack with these properties:
1. One dashboard shows per hour and per model: requests, input and output tokens, estimated cost, p50 and p95 latency, time to first token, throttles, and errors. A second panel shows business signals: answers rated helpful, handoffs to a human, resolved-without-handoff rate.
2. Every request has a `request_id` and a trace showing the retrieval call, each tool call and each model call as timed segments.
3. Bedrock model invocation logging is on, and three saved Logs Insights queries answer: which callers use the most tokens, which prompts have the longest outputs, and what happened for a given `request_id`.
4. An alarm fires within minutes when token usage bursts above its normal pattern for the time of day, and another when the daily cost trend departs from normal.
5. Every tool call is logged with tool name, argument shape, latency, outcome, and the number of calls in the conversation. An alarm fires when a tool's error rate or per-conversation call count leaves its baseline.
6. The vector store is monitored for query latency, errors and document count, and a scheduled job checks that recently added documents are retrievable and that no chunk is empty or duplicated.
7. A golden dataset of 40 questions with accepted answers runs nightly and on every prompt or model change. The run reports a quality score, a consistency score between repeated runs, and a diff against the previous run, and publishes the scores as metrics.

**How the exam phrases it:** "a company notices that costs and response quality have drifted and needs to detect this proactively with the least operational overhead". The answers it rewards are managed signals first:

| Signal | Where it appears |
|---|---|
| CloudWatch metrics and anomaly detection alarms | M2, M6 |
| Model invocation logging queried with Logs Insights | M3 |
| X-Ray or OpenTelemetry traces | M4 |
| Cost Anomaly Detection | M6 |
| A golden dataset for failure modes ordinary metrics cannot see | M9 |

---

## Exam skills practiced

| Skill | Description | Where practiced |
|---|---|---|
| 4.3.1 | Holistic observability: operational metrics, tracing, FM interaction tracing, business metrics on dashboards | M2, M4, M5 |
| 4.3.2 | GenAI monitoring: token usage, prompt effectiveness, response drift, anomaly detection, invocation logs, cost anomalies | M3, M6, M9 |
| 4.3.3 | Integrated observability: dashboards, compliance monitoring, forensic traceability, user interaction tracking | M3, M5 |
| 4.3.4 | Tool performance: call pattern tracking, tool observability, usage baselines | M7 |
| 4.3.5 | Vector store operations: performance monitoring, index optimization routines, data quality validation | M8 |
| 4.3.6 | FM troubleshooting: golden datasets, output diffing, consistency analysis, reasoning-path tracing | M9, M10 |

Not built here (cover by reading or the guide's gap labs, each about an evening or less; check current availability and pricing in your Region first):
- **Cost Anomaly Detection and Budgets (4.3.2).** These are billing-side services that need days of spend history to learn a baseline, so M6 creates the monitor but cannot show it alerting in a short project. Create a cost monitor scoped to Amazon Bedrock and a monthly budget with an alert in the console or with `aws ce create-anomaly-monitor` and `aws budgets create-budget`, then reread how they differ from the token-burst alarm you built.
- **Multi-agent coordination tracing (4.3.4).** P3 instruments tools called by one application. If you built the Domain 2 agent project, enable agent tracing there and map each trace step to a span here.

---

## Architecture

```
Customer chat client ──► FastAPI service (request_id per call, OpenTelemetry trace opened)
                           ├─ retrieve ──► Knowledge Base ──► vector store
                           ├─ converse (with tool definitions) ──► Amazon Bedrock
                           ├─ tool calls ──► get_order_status | check_stock | start_return  (decorator: EMF line + span)
                           ├─ stdout JSON log + EMF lines ──► CloudWatch Logs (app log) ──► custom metrics (GenAIApp)
                           └─ spans ──► ADOT sidecar ──► X-Ray

Bedrock ──(invocation logging, account-level setting)──► CloudWatch Logs (invocation log, KMS, 30-day retention)
Bedrock ──► AWS/Bedrock metrics ──────────────────────────► CloudWatch metrics
CloudWatch metrics ──► dashboard (ops row + business row + vector row)
                  └──► alarms (anomaly detection bands, static, tool, canary, golden) ──► SNS topic
Logs Insights saved queries ◄── invocation log and app log (joined on request_id)

Scheduled (EventBridge Scheduler):
  vector canary Lambda ──► plants doc, waits, queries, publishes CanaryFound, removes doc
  golden run (Lambda / CodeBuild / Step Functions) ──► 40 q x 3 repeats ──► judge + embeddings
        ──► GoldenQuality, GoldenConsistency metrics, diff report in S3
```

Three design decisions, each with a reason:

| Decision | Why | Trade-off |
|---|---|---|
| Metrics as EMF log lines, not `put_metric_data` per request | One log line carries both chartable dimensions and searchable high-cardinality fields (`request_id`), no extra API call on the request path | Short ingestion delay; each dimension combination is a billed metric |
| Baseline before alarming (anomaly detection) | A fixed token threshold is wrong at 3 a.m. and wrong at noon; anomaly detection learns the hourly and weekly shape | Needs history to learn (hours to days) |
| Measure quality directly with a golden run | Only signal that notices "every call succeeded and answers got worse" | Costs model calls; keep the set small and the model cheap |

---

## Repo layout (follows AGENTS.md)

```
genai-observability/
├── pyproject.toml / uv.lock / .python-version / .venv/
├── src/genai_observability/
│   ├── app.py              ← FastAPI: /ask, /feedback; request_id middleware
│   ├── assistant.py        ← retrieve + Converse tool loop
│   ├── bedrock_client.py   ← small Converse wrapper (written here)
│   ├── retrieval.py        ← KB Retrieve helper
│   ├── tools.py            ← get_order_status, check_stock, start_return over local JSON
│   ├── telemetry/
│   │   ├── logging.py      ← JSON line logger (stdout)
│   │   ├── emf.py          ← EMF line builder (namespace GenAIApp, dims Model/Tool/Environment)
│   │   ├── tracing.py      ← OpenTelemetry setup and span helpers
│   │   ├── tool_decorator.py ← latency, outcome, arg shape, call index → EMF + span
│   │   └── pricing.py      ← price table loader and estimated cost
│   └── config.py
├── config/prices.json      ← per-1,000-token prices with a date
├── data/
│   ├── docs/               ← ~30 synthetic docs for the Knowledge Base
│   ├── orders.json, stock.json
├── golden/
│   ├── questions.jsonl     ← 40 questions, accepted answers, tags (tool, out-of-scope, paraphrase)
│   ├── run_golden.py       ← 3 repeats, judge, consistency, diff, publish metrics
│   └── reports/            ← local copies of run reports (S3 in the cloud)
├── lambdas/
│   ├── vector_canary.py
│   └── golden_runner.py
├── dashboards/dashboard.json  ← generated by scripts/build_dashboard.py
├── queries/                ← three Logs Insights queries as .txt
├── scripts/                ← preflight.py, traffic.py, burst.py, build_dashboard.py, drill.sh, teardown.sh
├── tests/
├── infra/                  ← CDK (Python): service, ADOT sidecar, log groups, KMS, alarms, schedules, SNS, lambdas
├── Dockerfile
├── docs/                   ← decision-log.md, results.md, drill-report.md
└── README.md
```

---

## Tech stack

| Piece | Choice | Why |
|---|---|---|
| Interface | FastAPI with `/ask` and `/feedback` (thumbs up or down) | Retrieval, tools and model calls in one process makes spans and `request_id` easy to propagate |
| Metrics | EMF log lines; built-in `AWS/Bedrock`; `put_metric_data` for scheduled jobs | Lowest overhead for per-request metrics; built-in metrics cover the model side with no code |
| Tracing | OpenTelemetry + ADOT sidecar → X-Ray | Portable instrumentation; service map and per-segment timing with no server |
| Invocation logs | Bedrock model invocation logging → CloudWatch Logs (KMS key, retention) | The only record of the exact prompt and completion |
| Alarms | CloudWatch anomaly detection bands for tokens and cost; static alarms for errors and throttles; AWS Cost Anomaly Detection | Learned bands for seasonality; account-level cost view |
| Dashboards | CloudWatch dashboard from code with `put_dashboard` | No extra service; sits next to alarms |
| Tool telemetry | A decorator emitting EMF and a span; a metric filter for per-conversation call counts | One wrapper gives uniform data, which makes baselines possible |
| Vector store monitoring | The store's CloudWatch metrics plus a canary Lambda | Metrics differ by store; the canary tests the behaviour you care about |
| Golden run | Python harness, judge model, embedding model, EventBridge Scheduler | A scheduled, versioned test set is the standard answer to GenAI-specific failure modes |

---

## Milestones

### Milestone 1 — A baseline app with a request ID
**Exam skills:** 4.3.1 (foundation)  
**AWS cost:** low (Knowledge Base vector store bills while it exists; delete at the end)

#### Why this matters — a concrete scenario
A customer complains that "the assistant said my order was shipped, but it wasn't". Support has a screenshot and a time. Without a `request_id` created at the front door and passed through every function, there is nothing to search for, so every later observability feature has no key to join on. M1 builds the small app everything else observes.

#### How it works
```
POST /ask {"question":"Where is order 1042?"}
   middleware: request_id = uuid4()   → response header X-Request-Id
   assistant.ask(question, request_id):
       retrieve(question)             (Knowledge Base)
       converse(messages, toolConfig) → model asks for get_order_status(order_id=1042)
       run tool (plain Python over orders.json) → toolResult → converse again → final answer
   return answer + request_id
every function takes request_id (explicit parameter or contextvar)
```

#### What changes
| File | What changes |
|---|---|
| `pyproject.toml` | New. `uv init`, pin 3.12, `uv add boto3 fastapi uvicorn`, dev `pytest` |
| `src/.../app.py`, `assistant.py`, `bedrock_client.py`, `retrieval.py`, `tools.py` | New. Baseline app with three tools |
| `data/docs/`, `data/orders.json`, `data/stock.json` | New. Synthetic data only |
| `scripts/preflight.py` | New. Models, KB, X-Ray, logging availability |
| `docs/decision-log.md` | New. Options considered, deciding number, what you gave up, per milestone |

#### AWS resources
**AWS Budgets alert (first)**
- **Console:** **Billing and Cost Management → Budgets → Create budget → Customize (advanced) → Cost budget → Budget name** `gobs-sandbox` → Monthly → amount → alert 80 percent actual and 100 percent forecasted → email → **Create budget**.
- **CLI:** `aws budgets create-budget --account-id $ACCOUNT_ID --budget file://budget.json --notifications-with-subscribers file://notif.json` (shapes: `aws budgets create-budget help`).

**Knowledge Base**
- **Console:** **S3 → Create bucket** `gobs-docs-<account-id>`, upload `data/docs/`. **Amazon Bedrock → Knowledge bases → Create knowledge base with vector store** → data source = bucket → embeddings model (confirm availability in your Region) → **Quick create** vector store → **Create** → **Sync**.
- **CLI:**
  ```bash
  aws s3 mb s3://gobs-docs-$ACCOUNT_ID --region ap-southeast-2
  aws s3 sync data/docs/ s3://gobs-docs-$ACCOUNT_ID/docs/
  aws bedrock-agent start-ingestion-job --knowledge-base-id <kb-id> --data-source-id <ds-id> --region ap-southeast-2
  aws bedrock-agent-runtime retrieve --knowledge-base-id <kb-id> \
    --retrieval-query text="What is the return window?" --region ap-southeast-2
  ```
  `create-knowledge-base` takes a long JSON; verify with `aws bedrock-agent create-knowledge-base help` and use the console first.

#### Implementation checklist
1. Create the budget, bucket and Knowledge Base; sync.
2. Write the app, the three tools and the Converse tool loop.
3. Return `X-Request-Id`; pass `request_id` through every function.
4. Ask five questions that exercise each tool and one that needs none.

**Checkpoint:** Why generate the `request_id` at the front door and not inside the model call? What breaks later if one function forgets to pass it?

---

### Milestone 2 — Structured logging and EMF metrics
**Exam skills:** 4.3.1, 4.3.2  
**AWS cost:** cents (log ingestion, custom metrics)

#### Why this matters — a concrete scenario
The bill is up 40 percent and the only data is the monthly invoice. You need tokens, estimated cost, latency and time to first token per model per hour, and you need them without adding an API call to the hot path. EMF lines do that: one log line, extracted into metrics by CloudWatch. A single careless dimension like `request_id` would instead create one billed metric per request.

#### How it works
```
emf.emit({
  "_aws": {"Timestamp": ..., "CloudWatchMetrics": [{
      "Namespace": "GenAIApp",
      "Dimensions": [["Model","Environment"]],
      "Metrics": [{"Name":"InputTokens","Unit":"Count"},{"Name":"OutputTokens","Unit":"Count"},
                  {"Name":"EstimatedCostUSD","Unit":"None"},{"Name":"LatencyMs","Unit":"Milliseconds"},
                  {"Name":"TimeToFirstTokenMs","Unit":"Milliseconds"},{"Name":"RetrievalLatencyMs","Unit":"Milliseconds"}]}]},
  "Model": "...", "Environment": "dev",
  "InputTokens": 1210, "OutputTokens": 244, ...,
  "request_id": "…", "user_id": "…"          ← in the line, NOT in Dimensions
})
```
Token counts come from the `usage` block of the Converse response. Estimated cost = tokens x price table, labelled an estimate. The EMF specification field names above are the documented shape as best recalled: **unverified, check the current EMF specification before implementing**.

#### What changes
| File | What changes |
|---|---|
| `telemetry/logging.py`, `telemetry/emf.py`, `telemetry/pricing.py` | New |
| `config/prices.json` | New. Prices with a date |
| `assistant.py` | Emit one EMF line per request after the final answer |
| `tests/test_emf.py`, `tests/test_pricing.py` | Line shape, dimensions exclude `request_id`, known tokens give known cost |

#### AWS resources
Log shipping depends on hosting. For a local run, ship by running on a task or an EC2 instance with a log driver; the simplest path is to deploy a first container to Fargate now with the `awslogs` driver (full deploy steps in M4).
- **Console:** **CloudWatch → Log groups → Create log group** `/gobs/app` → **Retention setting** 30 days. After running: **CloudWatch → Metrics → All metrics → GenAIApp** to see the custom metrics.
- **CLI:**
  ```bash
  aws logs create-log-group --log-group-name /gobs/app --region ap-southeast-2
  aws logs put-retention-policy --log-group-name /gobs/app --retention-in-days 30 --region ap-southeast-2
  aws cloudwatch list-metrics --namespace GenAIApp --region ap-southeast-2
  ```
  A local-only check: the EMF line printed to stdout can be validated by eye; metrics only appear once the line reaches CloudWatch Logs.

#### Implementation checklist
1. Write the logging and EMF helpers with dimensions limited to `Model` and `Environment`.
2. Build the price table from the Bedrock pricing page, with a date; label cost as an estimate.
3. Get the lines to CloudWatch Logs; confirm the custom metrics appear (allow for ingestion delay).
4. Check one hour of numbers against the sum of the `usage` fields in your own logs.

**Checkpoint:** Why are `request_id` and `user_id` not dimensions? What does the EMF approach cost you compared with `put_metric_data`?

---

### Milestone 3 — Turn on invocation logging and write three queries
**Exam skills:** 4.3.2, 4.3.3  
**AWS cost:** log ingestion per GB (invocation logs hold full prompts and completions); delete the group at the end

#### Why this matters — a concrete scenario
The support lead asks "what exactly did the assistant see and say for the complaint on the 14th?". The app log shows that a request happened. Only the invocation log holds the full prompt and completion. For a compliance question you need both, joined on one id. The invocation log is also the data source for "who uses the most tokens" and "which prompts produce the longest outputs".

#### How it works
```
Bedrock account-level setting: model invocation logging → CloudWatch Logs group /gobs/invocations
   (KMS key, 30-day retention; the Bedrock service role needs logs:CreateLogStream, PutLogEvents)
every Converse call adds requestMetadata = {"request_id": "...", "caller": "..."}
   → the invocation record carries the same request_id as the app log

three saved Logs Insights queries:
  1. top callers by tokens:     stats sum(input.inputTokenCount + output.outputTokenCount) by identity.arn | sort ... desc
  2. longest outputs:           sort output.outputTokenCount desc | limit 20
  3. one request:               filter requestMetadata.request_id = "<id>"   (run on both log groups)
```
The field names in those queries come from the invocation log record shape and are **unverified, check a real log record in your account** before saving the queries.

#### What changes
| File | What changes |
|---|---|
| `assistant.py`, `bedrock_client.py` | Add `requestMetadata` with `request_id` to every Converse call (check that your model path supports it: **unverified, check current docs**) |
| `queries/*.txt` | New. Three Logs Insights queries |
| `infra/` | Log group, KMS key, Bedrock logging role, logging configuration |
| `docs/results.md` | Sample output for one `request_id` from both log groups |

#### AWS resources
- **Console:** **Amazon Bedrock → Settings → Model invocation logging → Enable → Select CloudWatch Logs → Log group name** `/gobs/invocations` → **Service role** (create or select) → **Save**. Before that: **KMS → Customer managed keys → Create key** (symmetric, encrypt and decrypt), then **CloudWatch → Log groups → Create log group → KMS key ARN** and **Retention 30 days**. Logs Insights: **CloudWatch → Logs Insights → select the log group → run → Save** (queries are saved with the **Save** button).
- **CLI:**
  ```bash
  aws kms create-key --description gobs-logs --region ap-southeast-2
  aws logs create-log-group --log-group-name /gobs/invocations --kms-key-id <key-arn> --region ap-southeast-2
  aws logs put-retention-policy --log-group-name /gobs/invocations --retention-in-days 30
  aws bedrock put-model-invocation-logging-configuration --logging-config file://logging.json --region ap-southeast-2
  aws bedrock get-model-invocation-logging-configuration --region ap-southeast-2
  aws logs put-query-definition --name gobs-top-callers --query-string file://queries/top_callers.txt \
    --log-group-names /gobs/invocations
  ```
  The key policy must allow the CloudWatch Logs service to use the key (a known gotcha: **verify the exact key policy statement in current CloudWatch Logs documentation**). The shape of `logging.json` (text, image and embedding delivery flags): verify with `aws bedrock put-model-invocation-logging-configuration help`.

#### Implementation checklist
1. Create the KMS key, the log group and the logging role.
2. Enable invocation logging; send five requests.
3. Open one record in Logs Insights; confirm the field names before writing the queries.
4. Save the three queries; run each; paste output into `docs/results.md`.
5. Pick one `request_id`; show the app log lines and the invocation record side by side.

**Checkpoint:** Why does an invocation log need its own KMS key and retention? What does a guardrail mask change, and what does it not change, in this log?

---

### Milestone 4 — Tracing
**Exam skills:** 4.3.1, 4.3.6 (reasoning-path tracing)  
**AWS cost:** X-Ray bills per trace recorded and retrieved, plus Fargate while it runs

#### Why this matters — a concrete scenario
A request takes 11 seconds and the dashboard says the model averages 2. Where did the other nine go? A trace shows retrieval at 0.4 s, three sequential tool calls at 1.5 s each, a second model call at 3 s, and a third tool call that retried. Without spans you guess; with them you point.

#### How it works
```
opentelemetry SDK in the app:
   root span "ask"                   attrs: request_id
     ├─ span "retrieve"              attrs: kb_id, result_count
     ├─ span "model_call" (n)        attrs: model_id, input_tokens, output_tokens, stop_reason
     ├─ span "tool:get_order_status" attrs: tool_name, outcome, call_index
     └─ ...
exporter ─► ADOT collector (sidecar container, localhost:4317) ─► X-Ray
X-Ray service map + trace view: one trace per request_id (request_id searchable as an annotation or attribute)
```
Check how OpenTelemetry attributes map to X-Ray annotations and what is searchable: **unverified, check the current ADOT and X-Ray docs before implementing**.

#### What changes
| File | What changes |
|---|---|
| `telemetry/tracing.py` | New. OTel setup, span helpers |
| `assistant.py`, `retrieval.py`, `tools.py` | Spans around retrieval, model calls, tools |
| `Dockerfile`, `infra/` | Container; ECS task with two containers (app, ADOT collector); task role with X-Ray write permissions |
| `docs/results.md` | A screenshot or description of a slow trace explained |

#### AWS resources
- **Console:** **ECR → Create repository** `gobs`; push the image. **ECS → Task definitions → Create new task definition → Fargate** → add container 1 (app) and container 2 (ADOT collector image, from the public ECR gallery; **verify the current image name in the AWS docs**) → **Task role** with X-Ray write actions (the exact IAM actions: **unverified, check current docs**) → **Log configuration: awslogs** → **Create**. **ECS → Clusters → Create cluster (Fargate) → Services → Create** with a public IP or an ALB (an ALB is not required for observability; a public task IP with a restricted security group is enough for a lab, delete when done).
- **CLI:**
  ```bash
  aws ecr create-repository --repository-name gobs --region ap-southeast-2
  aws ecs register-task-definition --cli-input-json file://taskdef.json --region ap-southeast-2
  aws ecs create-service --cluster gobs --service-name gobs --task-definition gobs --desired-count 1 \
    --launch-type FARGATE --network-configuration "awsvpcConfiguration={subnets=[<subnet>],securityGroups=[<sg>],assignPublicIp=ENABLED}"
  aws xray get-trace-summaries --start-time <epoch> --end-time <epoch> --region ap-southeast-2
  ```
  Long ECS CLI chains are easier through CDK; use the console once to see the pieces, then codify.

#### Implementation checklist
1. Add OpenTelemetry spans for retrieval, each model call and each tool call, with `request_id`, model ID, token counts and tool name as attributes.
2. Add the ADOT collector sidecar and X-Ray permissions to the task.
3. Deploy; send a request that needs two tool calls; open the trace.
4. Make one tool slow on purpose (sleep 3 s); confirm the trace shows it.

**Checkpoint:** What does a trace show that a metric cannot? Why attach `request_id` to spans as well as to logs?

---

### Milestone 5 — The dashboard
**Exam skills:** 4.3.1, 4.3.3  
**AWS cost:** per-dashboard monthly charge beyond a free allowance (check current pricing); cents here

#### Why this matters — a concrete scenario
Monday morning, one person is looking at three consoles and merging numbers by hand. A dashboard row for operations (tokens, cost, latency, TTFT, throttles, errors) and a row for business signals (helpful rate, handoffs, resolved-without-handoff) turns "feels worse" into a graph with a date on it, and ties the bill to the quality number. A dashboard defined in code is also rebuilt identically in a new account.

#### How it works
```
build_dashboard.py → dashboards/dashboard.json → put_dashboard
rows:
  ops:      Requests | Input/Output tokens | EstimatedCostUSD | Latency p50/p95 | TTFT p95 | AWS/Bedrock Throttles + Errors
  business: helpful rate (from /feedback) | handoffs | resolved-without-handoff
  (later)   tool row (M7), vector row (M8), golden row (M9)
/feedback { "request_id", "helpful": true|false } → EMF line "Helpful" 1|0  (dimension: Environment)
traffic.py: synthetic traffic that varies question type and rate → every widget moves
```
Metric names for `AWS/Bedrock` (e.g. invocation counts, throttles, latency): **unverified, check `aws cloudwatch list-metrics --namespace AWS/Bedrock` for the actual names in your account**.

#### What changes
| File | What changes |
|---|---|
| `scripts/build_dashboard.py`, `dashboards/dashboard.json` | New |
| `app.py` | `/feedback` route and a `HandedOff` metric when the answer escalates |
| `scripts/traffic.py` | New. Synthetic traffic with variable question type and rate |
| `infra/` | Dashboard resource |

#### AWS resources
- **Console:** **CloudWatch → Dashboards → Create dashboard → Dashboard name** `gobs` → **Add widget** (Line, Number) → pick metrics from `GenAIApp` and `AWS/Bedrock` → **Save**. To copy the JSON out: **Actions → View/edit source**.
- **CLI:**
  ```bash
  aws cloudwatch put-dashboard --dashboard-name gobs --dashboard-body file://dashboards/dashboard.json --region ap-southeast-2
  aws cloudwatch get-dashboard --dashboard-name gobs --region ap-southeast-2
  ```
  The dashboard body JSON schema (widget `type`, `properties.metrics`, `stat`, `period`): use the console's **View/edit source** on a hand-built widget as your reference.

#### Implementation checklist
1. Hand-build one widget in the console; copy its JSON.
2. Generate the full dashboard from code.
3. Run `traffic.py` for 20 minutes at varied rates; check each widget moves.
4. Check dashboard numbers against your own logs for a one-hour window.

**Checkpoint:** Which dashboard widget would have caught the 40 percent bill increase first? Why is the business row on the same dashboard?

---

### Milestone 6 — Anomaly alarms and the cost guard
**Exam skills:** 4.3.2  
**AWS cost:** per-alarm charges (anomaly detection alarms cost more than standard ones: check current pricing)

#### Why this matters — a concrete scenario
A script bug starts sending long prompts at 3 a.m. A fixed "alarm above 100,000 tokens per hour" is either too high to catch it at night or too low and noisy at noon. An anomaly detection band learns the shape of normal traffic by hour and weekday, so a 3 a.m. burst is anomalous at 20,000 tokens. A budget alert is the backstop for the first days, while the model has not yet learned anything.

#### How it works
```
alarm on InputTokens (Sum, 5-minute) with an anomaly detection band (ANOMALY_DETECTION_BAND, width 2-3)
   state ALARM when the metric leaves the learned band       → SNS → email
alarm on EstimatedCostUSD, daily trend, same approach
static alarms:  AWS/Bedrock throttles >= N,  server errors >= N
Cost Anomaly Detection monitor for the account (service: Amazon Bedrock) → SNS subscription
daily AWS Budget as a backstop
test: burst.py sends long prompts → token alarm moves to ALARM → SNS message
      normal traffic at the same hour does not
```
Anomaly models need time to train (hours to days of history) and Cost Anomaly Detection needs days of spend (**guide**). You can show the token alarm moving in a short test only if you have generated a day or so of normal traffic first; if not, say so in the results file and rely on the static alarm plus the budget for now.

#### What changes
| File | What changes |
|---|---|
| `scripts/burst.py` | New. Long-prompt burst |
| `infra/` | SNS topic and subscription, anomaly alarms, static alarms, Cost Anomaly monitor, daily budget |
| `docs/results.md` | Alarm state history during the burst |

#### AWS resources
- **SNS topic, console:** **Amazon SNS → Topics → Create topic → Standard** `gobs-alerts` → **Create subscription → Protocol Email**. **CLI:** `aws sns create-topic --name gobs-alerts`; `aws sns subscribe --topic-arn <arn> --protocol email --notification-endpoint you@example.com` (confirm the email).
- **Anomaly detection alarm, console:** **CloudWatch → Alarms → Create alarm → Select metric → GenAIApp → Model, Environment → InputTokens → Statistic Sum, Period 5 minutes → Conditions: Anomaly detection → Threshold type: Anomaly detection → set band width → Alarm actions: SNS topic → Create**. **CLI:**
  ```bash
  aws cloudwatch put-anomaly-detector --namespace GenAIApp --metric-name InputTokens \
    --dimensions Name=Model,Value=<model> Name=Environment,Value=dev --stat Sum --region ap-southeast-2
  aws cloudwatch put-metric-alarm --alarm-name gobs-token-anomaly --evaluation-periods 2 \
    --comparison-operator GreaterThanUpperThreshold --threshold-metric-id ad1 \
    --metrics file://anomaly-metrics.json --alarm-actions <sns-arn> --region ap-southeast-2
  ```
  The `--metrics` JSON for an anomaly band expression (`ANOMALY_DETECTION_BAND(m1, 2)`) and the exact flag combination: **unverified, verify with `aws cloudwatch put-metric-alarm help` and the CloudWatch anomaly detection docs**.
- **Cost Anomaly Detection, console:** **Billing and Cost Management → Cost Anomaly Detection → Cost monitors → Create monitor → Monitor type AWS services → Amazon Bedrock → Alert subscription → threshold → SNS or email**. **CLI:** `aws ce create-anomaly-monitor --anomaly-monitor file://monitor.json` and `aws ce create-anomaly-subscription --anomaly-subscription file://sub.json` (verify with help).
- **Daily budget, console:** **Billing and Cost Management → Budgets → Create budget → Cost budget → Period Daily**. **CLI:** `aws budgets create-budget` with `"TimeUnit":"DAILY"` (verify the field names with help).

#### Implementation checklist
1. Create the SNS topic and confirm the subscription.
2. Create the anomaly alarms and the static alarms.
3. Create the Cost Anomaly monitor and the daily budget.
4. After a day of normal traffic, run `burst.py`; confirm the token alarm reaches ALARM and an SNS message arrives; confirm normal traffic at the same hour does not.
5. Write down which alarm fired first and which would have been missed without the others.

**Checkpoint:** Why can't a fixed threshold work for a service with a daily traffic cycle? What happens to the anomaly alarm during its first hours, and what covers that gap?

---

### Milestone 7 — Tool telemetry and baselines
**Exam skills:** 4.3.4  
**AWS cost:** cents

#### Why this matters — a concrete scenario
`check_stock` starts failing half the time after a deploy. The model does not give up: it calls it again, then again, and each loop adds tokens and latency, but every HTTP response is still 200. Only per-tool error rate and per-conversation call counts show the loop. The first tells you which tool, the second tells you the model is stuck.

#### How it works
```
@observed_tool(name)         ← wraps every tool function
   start = now(); call_index = ctx.call_count + 1
   try: result = fn(...) ; outcome = "ok"
   except TimeoutError: outcome = "timeout"
   except Exception:    outcome = "error"
   emit EMF: Tool=<name>, Outcome, LatencyMs, CallIndex   (dims: Tool, Environment)
   span: tool_name, outcome, arg_shape ({"order_id":"int"}, no values), call_index
metric filter or EMF Max: MaxToolCallsPerConversation
alarms:  per-tool error rate  (error count / call count via metric math)
         MaxToolCallsPerConversation >= baseline + margin
failure injection: check_stock returns an error 50% of the time → alarm fires, trace shows the retry loop
```

#### What changes
| File | What changes |
|---|---|
| `telemetry/tool_decorator.py` | New |
| `tools.py` | Apply decorator to all three tools |
| `assistant.py` | Count tool calls per conversation; cap loop length (safety limit) |
| `infra/` | Metric math error-rate alarm, max-calls alarm |
| `tests/test_tool_decorator.py` | Outcome mapping, arg shape without values, call index |
| `docs/results.md` | Per-tool baseline table: p50 latency, error rate, calls per conversation |

#### AWS resources
- **Console:** **CloudWatch → Alarms → Create alarm → Select metric → Add math → Expression** `errors / calls` using the two `GenAIApp` metrics (`Tool` dimension) → **Threshold** e.g. above 0.2 for 3 of 5 periods → SNS. **CloudWatch → Log groups → /gobs/app → Metric filters → Create metric filter** is the alternative for call counts per conversation.
- **CLI:**
  ```bash
  aws cloudwatch put-metric-alarm --alarm-name gobs-tool-error-rate --metrics file://tool-error-rate.json \
    --evaluation-periods 5 --datapoints-to-alarm 3 --threshold 0.2 \
    --comparison-operator GreaterThanThreshold --alarm-actions <sns-arn> --region ap-southeast-2
  aws logs put-metric-filter --log-group-name /gobs/app --filter-name tool-calls \
    --filter-pattern '{ $.ToolCallIndex = * }' \
    --metric-transformations metricName=ToolCalls,metricNamespace=GenAIApp,metricValue=1
  ```
  Filter pattern and metric math JSON: verify with `aws cloudwatch put-metric-alarm help` and `aws logs put-metric-filter help`.

#### Implementation checklist
1. Write the decorator and apply it to all three tools; unit test outcome mapping.
2. Generate a baseline of normal traffic; record per-tool latency, error rate and calls per conversation.
3. Create the two alarms using the baseline plus a margin.
4. Inject the `check_stock` failure; confirm the alarm fires and the trace shows the retry loop by tool name.
5. Remove the injection.

**Checkpoint:** Why log the argument shape and not the values? What does a per-conversation call count catch that an error rate does not?

---

### Milestone 8 — Vector store health
**Exam skills:** 4.3.5  
**AWS cost:** a small scheduled Lambda; the vector store keeps billing while it exists

#### Why this matters — a concrete scenario
Someone uploads a document and the ingestion job quietly fails on it. A week later a customer asks about it and the assistant says it does not know, with HTTP 200 and no alarm. A scheduled canary that plants a known phrase, queries for it and alarms if it is missing catches that. A sampling check on empty or duplicated chunks catches a separate class of silent data-quality problems.

#### How it works
```
vector_canary Lambda (EventBridge Scheduler, e.g. every 30 minutes):
   1. write canary doc to the S3 source with a unique phrase ("canary-<timestamp>-zebra")
   2. start ingestion; wait until complete (or use the direct ingestion API where available)
   3. Retrieve(unique phrase) → found? latency?
   4. put_metric_data: CanaryFound = 1|0, CanaryRetrievalMs
   5. delete the canary doc and re-sync at next run
data quality sample:
   read N source files → chunk with the same settings → count empty chunks, duplicate chunk hashes
   → EmptyChunks, DuplicateChunks metrics
alarm: CanaryFound == 0 for 2 consecutive periods
store metrics (document count, query latency, errors) → dashboard row (names differ by store)
```
Whether the store publishes document count and query latency as CloudWatch metrics, and under which names, depends on the store type: **unverified, check current docs for your store before implementing**. Ingestion duration makes a 30-minute schedule a poor fit if ingestion takes longer; pick the interval after measuring it.

#### What changes
| File | What changes |
|---|---|
| `lambdas/vector_canary.py` | New |
| `infra/` | Lambda, role, EventBridge schedule, alarm |
| `dashboards/dashboard.json` | Vector row |
| `docs/results.md` | Measured ingestion time and canary result |

#### AWS resources
- **Lambda, console:** **Lambda → Create function → Author from scratch → Name** `gobs-vector-canary` → **Runtime Python 3.12** → **Permissions: create new role** → after create, **Configuration → Permissions → Role name → Add permissions → Create inline policy** (S3 put/delete on the canary prefix, start and read ingestion jobs on the KB, `bedrock:Retrieve` on the KB, `cloudwatch:PutMetricData`; the exact IAM action names for Knowledge Base calls: **unverified, check current docs**) → **Configuration → General configuration → Timeout** longer than the measured ingestion time. **CLI:** `aws lambda create-function --function-name gobs-vector-canary --runtime python3.12 --handler vector_canary.handler --role <role-arn> --zip-file fileb://canary.zip --timeout 300`.
- **Schedule, console:** **Amazon EventBridge → Scheduler → Schedules → Create schedule → Recurring → Rate** 30 minutes → **Target: AWS Lambda** → function → **Create**. **CLI:** `aws scheduler create-schedule --name gobs-canary --schedule-expression "rate(30 minutes)" --flexible-time-window Mode=OFF --target file://target.json` (verify target shape with help).
- **Alarm:** **CloudWatch → Alarms → Create alarm →** `CanaryFound` Minimum, period matching the schedule, **Threshold below 1**, **Datapoints to alarm 2 of 2** → SNS.

#### Implementation checklist
1. Measure ingestion time for one document.
2. Write the canary Lambda and the data-quality sampler.
3. Schedule it; confirm `CanaryFound` is 1.
4. Remove the canary document's source (or break the sync); confirm `CanaryFound` falls to 0 and the alarm fires within two check periods.
5. Add the store's own metrics to the dashboard row.

**Checkpoint:** What does a canary test that the store's own latency metric cannot? What would a duplicate-chunk check catch?

---

### Milestone 9 — The golden dataset, consistency, and diffs
**Exam skills:** 4.3.6, 4.3.2  
**AWS cost:** 40 questions x 3 repeats x a judge call is 240 model calls per run: use a small, cheap model, run nightly and on prompt or model changes, never on every commit

#### Why this matters — a concrete scenario
A quiet prompt edit makes the assistant politely invent a return window of 90 days. Latency, tokens, errors, and tool metrics are normal. Only an active probe notices: ask the same 40 questions on a schedule, score each answer against an accepted answer, check that three repeats agree, and diff against the last run to point at the exact questions that changed.

#### How it works
```
golden/questions.jsonl: 40 items, tags: tool (5), out_of_scope (5, should decline), paraphrase (5)
run_golden.py:
   for each question, 3 repeats through the real pipeline:
       answer_k
   quality:     judge model scores answer vs accepted (0-1), mean over repeats
   consistency: embed the 3 answers; mean pairwise cosine similarity
   diff:        compare with previous run's answers → changed questions list (S3 report)
   publish:     GoldenQuality, GoldenConsistency   (put_metric_data, dim: Environment, PromptVersion)
alarm: GoldenQuality below an anomaly band or a static floor
trigger: EventBridge Scheduler nightly, plus manual on prompt or model change
```
Pick the quality floor and consistency floor from three baseline runs, and write them in the decision log. The judge is a different small model from the answer model to reduce self-preference. Domain 5 builds a full evaluation harness; this is the minimum that answers "did quality move?".

#### What changes
| File | What changes |
|---|---|
| `golden/questions.jsonl`, `golden/run_golden.py` | New |
| `lambdas/golden_runner.py` | New. Thin wrapper (or CodeBuild or Step Functions Map) |
| `infra/` | S3 reports bucket, schedule, alarm |
| `dashboards/dashboard.json` | Golden row |
| `tests/test_consistency.py`, `tests/test_diff.py` | Cosine score, diff of two runs |

#### AWS resources
- **S3 reports bucket, console:** **S3 → Create bucket** `gobs-golden-<account-id>` (private, default encryption). **CLI:** `aws s3 mb s3://gobs-golden-$ACCOUNT_ID --region ap-southeast-2`.
- **Schedule, console:** **EventBridge → Scheduler → Create schedule → Recurring → Cron** nightly → target Lambda or Step Functions. **CLI:** `aws scheduler create-schedule --name gobs-golden --schedule-expression "cron(0 14 * * ? *)" --flexible-time-window Mode=OFF --target file://golden-target.json` (cron is UTC; verify field order with help). A run of 240 calls may exceed a Lambda's maximum time; if so use CodeBuild or a Step Functions Map state (**check current Lambda and Step Functions limits**).
- **Alarm, console:** **CloudWatch → Alarms → Create alarm → GenAIApp → GoldenQuality → Threshold below your floor → SNS**.

#### Implementation checklist
1. Write 40 questions with accepted answers, including 5 tool, 5 out-of-scope, 5 paraphrase.
2. Run three baseline runs; record quality and consistency; set floors.
3. Write the diff and upload it to S3 on every run.
4. Publish the two metrics; add the alarm and the dashboard row.
5. Set `max_tokens` too low; confirm quality falls and the alarm fires while errors stay zero.

**Checkpoint:** Why does a golden run catch what no metric from real traffic can? Why score consistency separately from quality?

---

### Milestone 10 — The failure drill
**Exam skills:** 4.3.6, 4.3.2, 4.3.4, 4.3.5  
**AWS cost:** low dollars (a few golden runs and bursts)

#### Why this matters — a concrete scenario
Dashboards and alarms are only trustworthy if you have seen them catch a real fault. Inject four, in turn, and check that the right signal catches each. Then take one bad answer and explain it from the trace, the invocation record and the golden diff, and write down which signal would have caught it first. That is the exam skill in one exercise: choosing the right signal for the failure.

#### How it works
```
fault                                        expected first signal             also visible in
 1 max_tokens too low (answers cut off)      golden quality falls              errors stay 0
 2 swap to a cheaper model                   cost falls; Model dimension       golden quality moves
 3 break the tool schema                     tool error alarm; trace            invocation log shows bad tool call
 4 delete a doc from the KB source           canary or golden run               retrieval shows no hit
for each: inject → wait for the signal → record which fired first and how long it took → restore

one bad answer, written up:
   request_id → app log line → invocation record (full prompt/completion) → trace (which step) → golden diff
   cause: ...    first signal that would have caught it: ...
```

#### What changes
| File | What changes |
|---|---|
| `scripts/drill.sh` | New. Inject and restore for each fault |
| `docs/drill-report.md` | New. Fault, signal, time to detect, restore; the written explanation of one wrong answer |
| `docs/decision-log.md` | Final entries |

#### AWS resources
No new resource.
- **Console:** use **Lambda → Configuration → Environment variables** or your ECS task definition to change `MAX_TOKENS` and model ID; **S3 → bucket → delete object** for the KB document.
- **CLI:** `aws ecs update-service --cluster gobs --service gobs --task-definition gobs:<new-revision>`; `aws s3 rm s3://gobs-docs-$ACCOUNT_ID/docs/<file>`; start a golden run manually by invoking the Lambda (`aws lambda invoke --function-name gobs-golden out.json`).

#### Implementation checklist
1. Inject each fault one at a time; record the first signal and the time to detect.
2. Restore after each; confirm metrics and alarms return to normal.
3. Pick one bad answer; trace it through all signals; write the explanation.
4. Complete the Cost Anomaly Detection and multi-agent tracing gap items in the guide if time allows.

**Checkpoint:** Which fault would your dashboard alone have missed? Which signal would you page on, and which would you only chart?

---

### Milestone 11 — Cleanup
Stop schedules first (EventBridge Scheduler schedules for the canary and golden run), then delete: the ECS service, cluster and task definitions, ECR repository, the Knowledge Base **and its vector store** (the main running cost), S3 buckets, Lambdas, log groups (invocation logs hold full prompts: delete the group and set **Bedrock → Settings → Model invocation logging → disable** or `aws bedrock delete-model-invocation-logging-configuration`), the dashboard, alarms, anomaly detectors, SNS topic, KMS key (schedule deletion, which has a waiting period), and the Cost Anomaly monitor and budgets if you do not want to keep them. `cdk destroy` covers what CDK created; delete console-created pieces by hand. Keep `dashboards/dashboard.json`, `docs/drill-report.md` and `docs/decision-log.md`. Never commit `.env` or account IDs.

---

## Definition of done

- [ ] The dashboard shows tokens, estimated cost, p50 and p95 latency, time to first token, throttles and errors per model, and the numbers match the sum of the usage fields in your own logs for a one-hour test window.
- [ ] Given a `request_id`, one saved Logs Insights query returns the app log lines and another returns the matching invocation record with the full prompt and completion.
- [ ] A trace for a slow request shows separate timed segments for retrieval, each tool call and each model call.
- [ ] A synthetic burst of long prompts moves the token anomaly alarm to ALARM and sends an SNS message, while normal traffic at the same hour does not (or the results file records that the model was not yet trained and the static alarm and budget carried it).
- [ ] A forced `check_stock` failure triggers the tool error alarm, and the metric and trace both show the failing tool by name.
- [ ] Removing the canary document's source makes `CanaryFound` drop to 0 and the alarm fire within two check periods.
- [ ] The golden run publishes `GoldenQuality` and `GoldenConsistency`, writes a diff to S3, and the quality alarm fires when `max_tokens` is set too low.
- [ ] You can explain one wrong answer using the trace, the invocation log and the golden diff, and write down which signal would have caught it first.
- [ ] The log groups have a KMS key and a retention period, and a teardown script removes every resource you created.

---

## Cost, Region, and account notes

- **CloudWatch Logs bills per GB ingested.** Invocation logging writes every full prompt and completion, so a chatty test script produces a surprising bill. Set retention, keep prompts short, delete the groups at the end.
- **Custom metrics bill per metric per month, and every unique dimension combination is a separate metric.** Putting `request_id` or `user_id` in a dimension creates one metric per request. Keep them in the line, not the dimensions.
- **Anomaly detection alarms, dashboards, and Cost Anomaly Detection** have per-item or per-use charges; check current pricing.
- **X-Ray bills per trace recorded and retrieved.** Sample if you run steady traffic.
- **The golden run multiplies quickly:** 40 questions x 3 repeats x a judge call is 240 model calls per run. Use a small cheap model; run nightly, not on every commit.
- **Cost Anomaly Detection needs some days of spend history** before it can learn, and AWS billing data can lag, so do not expect an alert in a short project.
- **Invocation logs contain the original text of every prompt.** Guardrail masking changes only the API response, not the log. Use synthetic data, a KMS key and tight IAM on the log groups.
- **Classic Bedrock Agents is closed to new customers.** If you add an agent as a stretch, use AgentCore and its observability for traces.
- **Region:** confirm models, the Knowledge Base, X-Ray, anomaly detection alarms, and invocation logging in `ap-southeast-2` (**unverified, check current docs**). Keep all resources in one Region.
- **Expected spend (guide):** a few dollars of model and judge tokens for one pass through the build path if you keep the sets small, plus small amounts for logs, custom metrics, alarms, traces, and a Fargate task running a few hours. Largest risks: a traffic generator left running, high-cardinality dimensions in EMF, rerunning the golden set on a large model, invocation logging left on in a busy account. Stop the service and the schedules between sessions.
- Never commit `.env`, API keys, or account IDs.

---

## Stretch ideas (from the guide)

Toward Domain 5, turn the golden dataset into a full evaluation harness with Bedrock Evaluations and A/B comparisons of prompt or model changes. Toward earlier domains, add a cost guard that routes to a cheaper model when the budget alarm fires (see `.claude/plans/domain4-project1-cost-aware-gateway.md`), and a hallucination-rate metric from a grounding check (Domain 3). A composite alarm that combines quality, tool errors and cost into one page-worthy signal. Export invocation logs to S3 and query them with Athena for a monthly report, or try a managed GenAI observability view in CloudWatch and compare it with your own dashboard. Feed P1 and P2 traffic (`.claude/plans/domain4-project2-streaming-rag-service.md`) into this stack.

---

## Concept docs I suggest we write as we go

- `the_three_kinds_of_logs.md` (before M2): app log, invocation log, CloudTrail: what each answers (reuse from Domain 3 if it exists)
- `emf_and_metric_cardinality.md` (before M2)
- `anomaly_detection_bands.md` (before M6): how the band is learned, what the first hours look like
- `tool_call_loops.md` (before M7)
- `golden_runs_vs_live_metrics.md` (before M9)
