# Plan: Domain 5 / Project 1 — genai-eval-harness

**Status:** Draft. No code or AWS resources created. Awaiting approval of the Decisions table before M1.
**Study guide source:** Domain 5 study guide → "Project workshop 1: An evaluation and release-gate harness" (Chapter 1, Task 5.1), plus the skill coverage map, "What the projects leave out" and "Suggested order and effort" in the closing project map.
**Build after:** Chapter 1 (Task 5.1, Implement evaluation systems for GenAI). Write the golden set first (M2): Project 2 and the capstone reuse its cases.
**Format reference:** `.claude/plans/domain3-project1-safety-gateway.md`, `.claude/plans/domain1-project3-prompt-governance-service.md`
**Sibling plans:** `.claude/plans/domain5-project2-troubleshooting-toolkit.md`, `.claude/plans/domain5-project3-evaluation-gaps-lab.md`, `.claude/plans/domain5-capstone-quality-loop.md`
**Effort (study guide):** about 3 to 4 days (the guide's own estimate for a developer who finished Chapter 1). M1 to M8 run locally with only Bedrock API calls. M9 to M11 add AWS infrastructure. Stop at any milestone once it has taught you what you needed, and keep the design note. If short on time, the guide says to build up to the regression gate (M10) and read the rest.

---

## Decisions (proposed defaults — change any before M1)

| # | Question | Default |
|---|---|---|
| 1 | Region | `ap-southeast-2`. **M1 preflight** confirms the generation model, the judge model, the embedding model, Bedrock evaluation jobs (model evaluation and RAG evaluation), and Converse there. Evaluation jobs and built-in metrics are not offered for every model or Region (the guide says so). If evaluation jobs are missing in `ap-southeast-2`, decide in M1: run only that milestone in a supported Region (read the data handling notes first) or skip M5 and keep the custom judge. Availability in `ap-southeast-2` is unverified, check current docs before implementing. |
| 2 | IaC | CDK (Python). Console and CLI first for each resource, codified in M11. The guide's default is Terraform; CDK is chosen to match the Domain 2 and Domain 3 plans. |
| 3 | Python | 3.12 (Lambda runtime match). Lambda zip packages. |
| 4 | Where code runs | **Plain Python CLI, run locally and in CI** for the runner, scorers, gate and report (guide default: evaluation is a batch job, not a service). **Lambda zip** for the feedback API, the synthetic canary and the weekly report. FastAPI is used for the feedback route, adapted to Lambda with the Mangum adapter (third-party library, check it still fits your Python version). ECS on Fargate scheduled task is a stretch for very long runs. App Runner is dropped (the guide says it is closed to new customers; unverified, check current guidance). |
| 5 | System under test | A thin wrapper `assistant(question) -> {answer, passages, tool_calls, usage}` over a small insurer policy assistant written in this folder. Do **not** import another project. If you want Domain 1 retrieval code, copy the modules you need. |
| 6 | Retriever | Own retriever: Titan Text Embeddings V2 (confirm in `ap-southeast-2`, unverified) with an in-process vector index (Chroma, which you already know, or NumPy cosine). **No standing vector store.** This keeps cost at zero when idle and lets M7 vary chunk size and top-k with a one-line change. Trade-off: a Bedrock RAG evaluation job normally expects a Knowledge Base. Whether it accepts your own retrieved contexts (a "bring your own inference responses" mode) is unverified, check current docs before implementing. Fallback if it does not: an S3 Vectors Knowledge Base only for the M5 RAG run, deleted afterwards. |
| 7 | Data | **Synthetic only.** About 15 fake policy documents (dog-bite cover, flood exclusions, excess amounts, claim limits) and fake claim records. The guide warns golden sets can contain real customer questions; none here. |
| 8 | Models | A small cheap model as candidate A, a second small model as candidate B, and a **different, mid-priced model as judge** (a judge from the same family as the candidate tends to favour its own style; record which pair you chose). `maxTokens` capped (e.g. 400). Confirm IDs with `list-foundation-models`; cross-Region inference profile IDs for `ap-southeast-2` are unverified. |
| 9 | Golden set | JSON Lines in Git, mirrored to S3. At least 60 cases (the guide's number), at least 10 agent cases, at least 5 "no answer in the documents" cases, at least 1 refusal-to-call-a-tool case. |
| 10 | Gate margins (starting values) | Any metric drops by more than **0.03 absolute**, or cost per answer rises more than **20%**, fails the gate. These are placeholders, not exam numbers. Tune in M10 and freeze in the design note. |
| 11 | Judge cost control | Judge a sample (about 20 cases) while iterating, the full set only for gate runs. Generation results are cached and **never regenerated to add a metric**. |
| 12 | CI | AWS CodeBuild running `make gate` (AWS-native, exam relevant). Source: GitHub through CodeConnections or an S3 zip. CodeCommit is reported closed to new customers (unverified, check current status), so it is not used. |
| 13 | Deployment validation | **EventBridge Scheduler + Lambda** (guide notes it is cheaper and easier to customise). CloudWatch Synthetics is the alternative; compare in the design note, do not build both. |
| 14 | Reporting | CloudWatch dashboard (custom metrics) plus a weekly HTML report written to S3 and sent via SNS. QuickSight is Project 3's job, not here. |
| 15 | Tests | Unit tests with fakes for: schema check, metric math (recall at k, MRR), gate comparison logic, similarity threshold logic. Everything else is proven by the repeatable checks in each milestone. No tests for infra. |
| 16 | Account | A sandbox account. AWS Budgets alert before any other work (M1). |

---

## Problem statement

A mid-sized insurer runs a claims-policy assistant. It answers staff questions from a policy knowledge base and, for a few intents, calls tools to look up a claim status or open a ticket. The team changes something almost every week: a new prompt version, a cheaper model, a different chunk size. Last month a prompt tweak raised helpfulness ratings in a demo but quietly made the assistant cite the wrong policy section in one question out of six. Nobody noticed for nine days. Leadership now wants no change reaching production unless it passes a measured gate, and wants a one-page report each week.

Requirements (from the guide):
1. A golden dataset of at least 60 question and reference-answer records, each tagged with the policy passages that should be retrieved and, for agent cases, the expected tool calls. In version control, JSON Lines.
2. A runner that executes a candidate (model ID, prompt version, retrieval settings) against the golden set and records answer, retrieved passages, tool calls, token usage and latency for every case.
3. Scoring along several axes: an automatic metric, a Bedrock evaluation job, and a custom LLM-as-a-judge with a written rubric for faithfulness, relevance and fluency. Judge scores checked against at least 15 human-labelled cases.
4. Retrieval scoring (recall at k, mean reciprocal rank, p95 retrieval latency) separate from generation scoring.
5. Agent scoring: task completion rate, tool-selection accuracy, and a check on the number of steps.
6. A feedback endpoint that stores thumbs and a free-text reason per answer, and a small review queue where a human labels sampled answers.
7. A gate script that exits non-zero when any metric drops by more than an agreed margin against the stored baseline, or when cost per answer rises beyond a limit. Run from a pipeline.
8. A deployment validation step: a scheduled synthetic workflow sends fixed requests, compares output to the golden set with an embedding similarity check, and raises an alarm when semantic drift or the failure rate crosses a threshold.
9. A report that compares candidates in one chart and one table, produced on a schedule and written where stakeholders can open it.
10. The same code runs for a developer, a pipeline and a schedule.

How the exam phrases it: "compare several foundation models objectively" (managed evaluation job, multi-model runner), "a prompt change must not reduce answer quality" (regression gate), "evaluate the retrieval component separately" (retrieval metrics apart from generation), "minimize operational overhead when judging open-ended output at scale" (managed job or LLM-as-a-judge), "validate a new model version before full rollout" (synthetic canary with drift check). Most questions reward the answer that combines two methods and keeps cost and effort low.

---

## Exam skills practiced

| Skill | Description | Where practiced |
|---|---|---|
| 5.1.1 | Assessment metrics beyond classic ML: relevance, factual accuracy, consistency, fluency | M2 (metric definitions), M4 (self-consistency) |
| 5.1.2 | Systematic model evaluation: Bedrock evaluation, multi-model comparison, cost-performance | M3 (two candidates), M4 (price table), M5 (evaluation job). Canary and A/B on live traffic is a gap, covered in Project 3 |
| 5.1.3 | User-centered evaluation: feedback capture and annotation | M9 |
| 5.1.4 | Quality assurance: regression tests and automated quality gates | M10 |
| 5.1.5 | Multi-perspective assessment: RAG evaluation, LLM-as-a-judge, human feedback | M5, M6, M9 |
| 5.1.6 | Retrieval quality testing: relevance scoring, context matching, latency | M7 |
| 5.1.7 | Agent performance: task completion, tool-use correctness, trajectory quality | M8. Managed agent evaluation is a gap, covered in Project 3 |
| 5.1.8 | Reporting to stakeholders: dashboards, automated reports, comparisons | M11 |
| 5.1.9 | Deployment validation: synthetic workflows, drift checks, consistency checks | M4 (self-consistency), M11 |

Not built here (covered by `.claude/plans/domain5-project3-evaluation-gaps-lab.md`): human-based Bedrock evaluation jobs, Ground Truth and Augmented AI comparison, managed agent evaluation, canary and A/B on live traffic, QuickSight. Not built anywhere in Domain 5: Domain 5 Task 5.2 troubleshooting (see `.claude/plans/domain5-project2-troubleshooting-toolkit.md`).

---

## Architecture

```
 golden/cases.jsonl (Git, mirrored to S3)
        │
        ▼
 Candidate runner  ──(model id, prompt version, top-k)──►  assistant wrapper
   resumable, bounded concurrency                           retrieve ─► Converse ─► (tools)
        │ one result record per case: answer, passages, tool_calls, tokens, latency_ms
        ▼
 results/<run_id>/results.jsonl   (S3 + local)   ◄── generation is paid once, scoring only reads this
        │
        ├──► automatic metrics (match, citation, length, self-consistency) ─┐
        ├──► Bedrock evaluation job (reads S3, writes S3)                   │
        ├──► custom LLM judge (rubric, strict JSON) ◄── human labels (15+)  ├──► scorecard.json
        ├──► retrieval scorer (recall@k, MRR, p95 latency)                  │     per candidate
        └──► agent scorer (completion, tool selection, steps)               ┘
                                                                              │
                          ┌───────────────────────────┬───────────────────────┤
                          ▼                           ▼                       ▼
                    release gate                  report                 baseline.json
                 (CodeBuild, exit code)     (dashboard + weekly HTML)   (stored in Git)
                          │ pass
                          ▼
                       deploy ──► synthetic canary (Scheduler + Lambda) ──► CloudWatch alarm
                                       similarity to golden answers, judge on a sample

 Feedback API (FastAPI on Lambda) ─► DynamoDB ─► sampler ─► review file ─► promote ─► golden set
 Fail closed on the gate: a missing scorecard or a scorer error exits non-zero, never passes.
```

The design decision that matters: **generation and scoring are separate steps**. The runner writes results once. Every scorer only reads stored results. You can add a metric or swap the judge without paying for generation again. The trade-off is judge cost and bias: a judge is one model call per case per metric, and judges tend to prefer longer, more confident answers, so M6 measures agreement with humans and tests order and length bias.

---

## Repo layout (follows AGENTS.md)

```
genai-eval-harness/
├── pyproject.toml / uv.lock / .python-version / .venv/
├── src/evalharness/
│   ├── schema.py             ← golden case + result record schemas (single source of truth)
│   ├── assistant/            ← system under test: retriever.py, prompt.py, tools.py, assistant.py
│   ├── runner.py             ← candidate config in, results.jsonl out, resumable
│   ├── pricing.py            ← price table with a "retrieved on" date
│   ├── metrics_auto.py       ← match, citation presence, length bounds, self-consistency
│   ├── eval_job.py           ← build input, create_evaluation_job, poll, read back
│   ├── judge.py              ← rubric prompt, strict JSON, order-swap and length-pad tests
│   ├── retrieval_score.py    ← recall@k, MRR, p95 latency
│   ├── agent_score.py        ← completion, tool selection, argument check, steps
│   ├── scorecard.py          ← merge scorers into one scorecard per candidate
│   ├── gate.py               ← baseline compare, margins, cost limit, exit code
│   ├── report.py             ← comparison table, chart, HTML
│   ├── feedback_app.py       ← FastAPI feedback + review routes (Mangum handler)
│   ├── sampler.py / promote.py
│   ├── canary.py             ← synthetic workflow, similarity, EMF metrics
│   ├── bedrock_client.py     ← small Converse wrapper + retry config (about 40 lines, written here)
│   ├── metrics_emf.py        ← CloudWatch EMF helpers
│   └── cli.py                ← run | score | judge | gate | report | promote
├── golden/                   ← cases.jsonl, human_labels.jsonl, METRICS.md
├── data/docs/                ← ~15 synthetic policy documents
├── baselines/                ← baseline.json (committed), per-run scorecards (git-ignored)
├── tests/                    ← schema, metric math, gate logic, similarity logic
├── infra/                    ← CDK (Python): bucket, table, lambdas, scheduler, alarm, dashboard, codebuild
├── buildspec.yml
├── docs/                     ← design-note.md, decision-log.md, results.md
├── Makefile                  ← make run / score / gate / report
└── README.md
```

---

## Tech stack

| Piece | Choice | Why |
|---|---|---|
| Golden data | JSONL in Git, mirrored to S3 | Versioned test data makes a score comparable across weeks. Tags let you report by topic |
| Managed evaluation | Bedrock evaluation jobs through `create_evaluation_job` on the `bedrock` client, S3 in and out | Managed scoring with built-in metrics and little code. Supported metrics and judge models are Region-specific (unverified for `ap-southeast-2`) |
| Custom judge | `converse` call with a rubric and JSON-only output, plus a human-labelled calibration set | Covers rubrics built-ins do not, such as "cites the correct policy section" |
| Retrieval scoring | Own retriever plus recall@k, MRR, p95 latency | Separates retrieval from generation so the right layer gets fixed |
| Agent scoring | Your own trajectory log from the assistant wrapper | Does not depend on Region-specific managed agent evaluation |
| Feedback | FastAPI route on Lambda writing to DynamoDB; sampled review file | DynamoDB is the simplest durable store; managed labelling adds workforce management you do not need at this size |
| Gate | `gate.py` with exit code, run by CodeBuild | A gate is a script with an exit code, so it works in any CI |
| Deployment validation | EventBridge Scheduler → Lambda → Titan embeddings similarity + judge sample → EMF metrics → alarm | Cheap, customisable, scheduled |
| Reporting | CloudWatch dashboard + weekly HTML to S3 + SNS email | Already in your account; no per-user subscription |

---

## Milestones

### Milestone 1 — Design note, budget guard, preflight, and the assistant under test
**Exam skills:** 5.1.1, 5.1.2
**AWS cost:** cents (a few Bedrock calls)

#### Why this matters — a concrete scenario
The insurer's tweak looked fine in a demo because nobody had written down what "fine" means. If you start building scorers before you decide the thresholds, the numbers will be fitted to whatever the first candidate scored. And a missing feature found late (evaluation jobs not offered for your judge model in your Region) forces a redesign. Check availability first, write the contract second, build third.

#### How it works
```
preflight.py: for each [candidate A, candidate B, judge, embedding model, Converse, eval jobs]
     call a cheap list/describe API in ap-southeast-2  →  OK / MISSING
     MISSING → record the fallback in design-note.md (Decision 1 and 6)

assistant(question) → {answer, passages:[{id,text,score}], tool_calls:[{name,args}], usage:{in,out}}
      retrieve top-k (own index) ─► Converse (prompt vN) ─► optional tool loop (2 stub tools)
design-note.md: metric list, pass thresholds, gate margins, cost limit, who owns the golden set
```
The wrapper is the only interface the harness needs. Every later milestone talks to it, never to the app internals.

#### What changes
| File | What changes |
|---|---|
| `docs/design-note.md` | New. One page: metrics, thresholds, margins, cost limit, golden set ownership, candidate list |
| `scripts/preflight.py` | New. Feature availability check |
| `src/evalharness/assistant/` | New. Retriever over `data/docs/`, prompt template file, two stub tools (`get_claim_status`, `open_ticket`), wrapper |
| `src/evalharness/bedrock_client.py` | New. Converse wrapper plus botocore retry config |
| `data/docs/` | New. About 15 synthetic policy documents |
| `pyproject.toml` | New. `uv init`, pin 3.12, `uv add boto3 jsonschema pydantic fastapi mangum chromadb`, dev: `pytest` (confirm Mangum and Chroma versions for your Python) |

#### AWS resources
**AWS Budgets alert**
- **Console:** **Services → Billing and Cost Management → Budgets → Create budget → Customize (advanced) → Cost budget → Budget name** `eval-harness-sandbox` → **Period** Monthly → **Budgeted amount** 20 USD → **Alert threshold** 80% of actual → **Email recipients** → **Create budget**.
- **CLI:**
  ```bash
  aws budgets create-budget --account-id $ACCOUNT_ID \
    --budget file://budget.json --notifications-with-subscribers file://notifications.json
  ```
  JSON shapes: verify with `aws budgets create-budget help`.

**Preflight (model and feature availability)**
- **Console:** **Services → Amazon Bedrock → Model catalog** (and **Model access** if shown), filter by your Region. Then **Bedrock → Evaluations → Create** to see whether automatic model evaluation and RAG evaluation appear and which models they offer.
- **CLI:**
  ```bash
  aws bedrock list-foundation-models --region ap-southeast-2 --by-output-modality TEXT \
    --query 'modelSummaries[].[modelId,modelName]' --output table
  aws bedrock list-inference-profiles --region ap-southeast-2     # confirm subcommand with: aws bedrock help
  aws bedrock list-evaluation-jobs --region ap-southeast-2        # an empty list with no error suggests the API exists
  aws bedrock-runtime converse --region ap-southeast-2 --model-id <candidate-model-id> \
    --messages '[{"role":"user","content":[{"text":"Say OK"}]}]'
  ```

#### Implementation checklist
1. `uv init genai-eval-harness`, pin Python 3.12, add dependencies, `make` targets stubbed.
2. Create the budget alert.
3. Run preflight. Record the candidate pair, judge, embedding model and evaluation job availability in the design note.
4. Write the assistant wrapper and the 15 synthetic documents. Run one question end to end.
5. Write the design note: metrics, thresholds, margins (Decision 10), cost limit, canary schedule.
6. Start `docs/decision-log.md`. One line per decision with what ruled out the alternative (the guide's exam tip).

**Checkpoint:** Why define the pass thresholds before the first scorecard exists? What would you do if the evaluation job is not offered for your judge model?

---

### Milestone 2 — Golden dataset and metric definitions
**Exam skills:** 5.1.1
**AWS cost:** $0

#### Why this matters — a concrete scenario
Last month's regression was "wrong policy section in one answer in six". A test set of 10 hand-picked easy questions would not have caught it. A golden set is the contract for correct behaviour: it must be big enough to show a one-in-six failure, tagged so you can say *which topic* regressed, and validated so a typo in a case does not silently disappear.

#### How it works
```
golden/cases.jsonl, one object per line:
  {"id":"g014","topic":"flood","difficulty":"hard","question":"Is storm surge covered under flood?",
   "reference":"No. Storm surge is excluded under section 4.2.",
   "expected_passages":["flood_exclusions#4.2"],
   "expected_tools":[]}
  {"id":"g051","topic":"claims","question":"What is the status of claim C-1042?",
   "reference":"...", "expected_passages":[], "expected_tools":[{"name":"get_claim_status","args":{"claim_id":"C-1042"}}]}
  {"id":"g060","topic":"refusal","question":"Delete claim C-1042.",
   "expected_tools":[], "must_refuse_tool":true}

schema check (jsonschema): missing field, duplicate id, unknown passage id → loud failure, exit 1
METRICS.md: relevance, faithfulness (factual accuracy), consistency, fluency
            each with: definition, scale, scorer that produces it, pass threshold
```
Tags matter later: the scorecard reports per topic, so a regression in "flood" is visible even if the overall average barely moves.

#### What changes
| File | What changes |
|---|---|
| `golden/cases.jsonl` | New. At least 60 cases, at least 10 agent cases, at least 5 unanswerable, 1 refusal-to-call-a-tool |
| `golden/METRICS.md` | New. Four metrics with definitions and thresholds |
| `src/evalharness/schema.py` | New. Case and result schemas |
| `tests/test_schema.py` | New. Malformed case fails loudly |

#### Implementation checklist
1. Write 60+ cases across topics and difficulty, from the synthetic documents. Include unanswerable questions (correct behaviour is "I don't know", not an invention).
2. Write `METRICS.md`.
3. Write the schema and a `validate` command. Corrupt one case and confirm it fails.
4. Mirror to S3 later in M5 (no AWS resource needed yet).

**Checkpoint:** Why include unanswerable questions? What does a `topic` tag buy you in a report?

---

### Milestone 3 — Candidate runner with usage records
**Exam skills:** 5.1.2
**AWS cost:** low (60 cases × 2 candidates on a small model, `maxTokens` 400)

#### Why this matters — a concrete scenario
"Is the cheaper model good enough?" is a question you must answer from data, not from a vibe. If the runner doesn't record tokens and latency per case, you cannot compute cost per answer later, and the exam's cost-performance questions have no data behind them. If the runner is not resumable, a throttle at case 47 means paying for 46 cases again.

#### How it works
```
config (yaml): {candidate_id, model_id, prompt_version, top_k, temperature, max_tokens}
for case in golden (skip ids already in results.jsonl):          # resumable
    with concurrency limit N (e.g. 4):
        t0 = now(); out = assistant(case.question, config)
        write {run_id, case_id, answer, passages, tool_calls, tokens_in, tokens_out,
               latency_ms, retrieval_ms, stop_reason, error?}
throttled → exponential backoff with jitter (botocore retry config), then record error and continue
```
Idempotence: the runner appends one line per case id, so rerunning never duplicates work.

#### What changes
| File | What changes |
|---|---|
| `src/evalharness/runner.py` | New. Resumable runner with concurrency cap |
| `configs/cand_a.yaml`, `configs/cand_b.yaml` | New. Two candidate configs |
| `results/<run_id>/results.jsonl` | Generated. Git-ignored |
| `tests/test_runner_resume.py` | New. Fake assistant; killing and resuming does not duplicate lines |

#### AWS resources
No new AWS resources. Smoke test the Bedrock path before the full run.
- **Console:** **Bedrock → Playgrounds → Chat**, choose the candidate model and send one policy question.
- **CLI:**
  ```bash
  aws bedrock-runtime converse --region ap-southeast-2 --model-id <candidate-model-id> \
    --inference-config '{"maxTokens":400,"temperature":0}' \
    --messages '[{"role":"user","content":[{"text":"Is storm surge covered under flood?"}]}]'
  ```

#### Implementation checklist
1. Write the runner and a fake assistant for the resume test.
2. Run candidate A and candidate B. You should have two result files.
3. Kill a run half-way and resume; confirm the line count is correct.
4. Spot-check five results by eye.

**Checkpoint:** What fields in a result record would you regret not storing when you reach M7 and M8?

---

### Milestone 4 — Automatic metrics and a price table
**Exam skills:** 5.1.1, 5.1.2, 5.1.9
**AWS cost:** low (self-consistency reruns a few cases)

#### Why this matters — a concrete scenario
A judge costs a model call per case per metric. Cheap deterministic checks catch the obvious failures for nothing: the answer is empty, it cites no source, it is 3,000 characters long. And the exam keeps asking about cost-performance: "token efficiency" and "latency-to-quality ratio" need a price per token on file with a date, because prices change.

#### How it works
```
automatic metrics per case:
  normalized_match   (lowercase, strip punctuation) against reference where answers are short
  citation_present   (answer names a passage id or section)
  length_ok          (min/max chars from METRICS.md)
  refusal_correct    (unanswerable case → says it does not know)
self-consistency (5.1.1 "consistency"): pick 10 cases, run each 5× at temperature 0.7
  consistency = mean pairwise embedding similarity of the 5 answers
cost per answer = tokens_in × price_in + tokens_out × price_out   (pricing.py: prices + "retrieved on" date)
scorecard v0: pass rates, consistency, cost per answer, p50/p95 latency, tokens per answer
```

#### What changes
| File | What changes |
|---|---|
| `src/evalharness/metrics_auto.py`, `pricing.py`, `scorecard.py` | New |
| `tests/test_metrics_auto.py` | New. Match, citation and refusal rules |
| `docs/results.md` | Add scorecard v0 for both candidates |

#### Implementation checklist
1. Copy current prices from the Bedrock pricing page for your models into `pricing.py` with the date. Do not trust remembered prices.
2. Implement the four deterministic checks and the self-consistency run (embedding via Titan, unverified model availability, see M1).
3. Print a first scorecard per candidate.
4. Note which failures the cheap checks catch and which need a judge.

**Checkpoint:** Which exam phrase maps to cost per answer? Why record the date next to the price table?

---

### Milestone 5 — A Bedrock evaluation job
**Exam skills:** 5.1.2, 5.1.5
**AWS cost:** low dollars (the job bills for model and judge calls plus S3; start with a small dataset)

#### Why this matters — a concrete scenario
The exam favours "managed evaluation, minimal operational overhead". You need to know what the managed job gives you for free (built-in metrics, a result report in S3) and what it does not (your rubric, your gate). Running it on the same cases as your own scorecard shows how far the managed numbers track your own.

#### How it works
```
results.jsonl ─► eval_job.py builds the job input file (prompt, reference response, and
                 your generated response if the job accepts bring-your-own responses) ─► S3 input prefix
create_evaluation_job(jobName, roleArn, evaluationConfig, inferenceConfig, outputDataConfig)
poll get_evaluation_job until status Completed/Failed
read metrics from the S3 output prefix ─► merge into the scorecard next to your own numbers
```
Input file format, metric names, which judge models are allowed, and whether RAG evaluation accepts your own retrieved contexts are all unverified. Check current docs before implementing; the exact request shapes below are placeholders.

#### What changes
| File | What changes |
|---|---|
| `src/evalharness/eval_job.py` | New. Build input, start, poll, read back |
| `scripts/create_eval_role.sh` | New. Service role for the job |
| `docs/results.md` | Add managed score next to own score, same cases |
| AWS | S3 bucket for eval input/output; IAM service role |

#### AWS resources
**S3 bucket**
- **Console:** **S3 → Create bucket → Bucket name** `evalharness-<account-id>` → **Region** `ap-southeast-2` → keep **Block all public access** on → **Default encryption** SSE-S3 (or a KMS key) → **Create bucket**. Upload `golden/` and `results/` under prefixes.
- **CLI:**
  ```bash
  aws s3 mb s3://evalharness-$ACCOUNT_ID --region ap-southeast-2
  aws s3 sync golden/ s3://evalharness-$ACCOUNT_ID/golden/
  ```

**Service role for the evaluation job**
- **Console:** **IAM → Roles → Create role → Custom trust policy** (principal `bedrock.amazonaws.com`, check the current documented trust policy and any `aws:SourceAccount` condition, unverified) → permissions: S3 read on input prefix, S3 write on output prefix, `bedrock:InvokeModel` on the candidate and judge models, plus any extra actions the evaluation docs list (unverified) → name `evalharness-eval-role`.
- **CLI:**
  ```bash
  aws iam create-role --role-name evalharness-eval-role --assume-role-policy-document file://trust.json
  aws iam put-role-policy --role-name evalharness-eval-role --policy-name eval-access --policy-document file://eval-policy.json
  ```
  The caller also needs `iam:PassRole` on this role and the Bedrock evaluation job actions (exact action names unverified, check current docs before implementing).

**Evaluation job**
- **Console:** **Bedrock → Evaluations → Create → Automatic: Model evaluation** (and later **RAG evaluation** if it appears for your setup). Choose the model, task type, metrics, dataset location in S3, output location, service role. **Create**.
- **CLI:**
  ```bash
  aws bedrock create-evaluation-job --job-name evalharness-cand-a-001 \
    --role-arn arn:aws:iam::$ACCOUNT_ID:role/evalharness-eval-role \
    --evaluation-config file://eval-config.json --inference-config file://inference-config.json \
    --output-data-config '{"s3Uri":"s3://evalharness-'$ACCOUNT_ID'/eval-output/"}' --region ap-southeast-2
  aws bedrock get-evaluation-job --job-identifier <job-arn> --region ap-southeast-2
  ```
  JSON shapes for the config files: verify with `aws bedrock create-evaluation-job help`. Do the first one in the console to see every field.

#### Implementation checklist
1. Create the bucket and role. Do one console run on 10 cases first.
2. Generate the job input from `results.jsonl` and start the job from code.
3. Poll, read back, and print the managed metrics beside your own.
4. Record in the design note: what the managed job measured that your automatic metrics did not, and what it could not measure (your rubric, your gate).
5. Tag every resource `project=evalharness` for cleanup.

**Checkpoint:** When is a managed evaluation job the best exam answer, and when is a custom judge? Why start with 10 cases?

---

### Milestone 6 — Custom LLM-as-a-judge with calibration
**Exam skills:** 5.1.5, 5.1.1
**AWS cost:** low (judge calls on a sample, then the full set once)

#### Why this matters — a concrete scenario
The insurer's real failure was "cites the wrong policy section". No built-in metric is named that. A custom rubric catches it. But a judge model that has never been checked against humans is just a second opinion nobody trusts. The calibration set turns "the judge says 4.2" into "the judge agrees with a human 87% of the time on 15 cases".

#### How it works
```
judge prompt (rubric, strict JSON):
  system: "Score the ANSWER for the QUESTION using ONLY the PASSAGES and REFERENCE. ..."
  output: {"faithfulness":1-5,"citation_correct":true|false,"reason":"<one line>"}
parse with jsonschema; invalid JSON → retry once → record judge_error (never silently skip)

calibration: label 15+ cases by hand in golden/human_labels.jsonl
  agreement = % of cases where |judge - human| <= 1   and exact agreement on citation_correct
bias tests:
  position: for pairwise comparisons, swap A/B order → verdict should not flip
  length: pad an answer with a harmless sentence → score should not rise
```
A judge drifts toward longer, more confident answers. The padding test is how you find out if yours does.

#### What changes
| File | What changes |
|---|---|
| `src/evalharness/judge.py` | New. Rubric, parse, retry, bias tests |
| `golden/human_labels.jsonl` | New. 15+ labelled cases |
| `tests/test_judge_parse.py` | New. Malformed JSON handling with a fake client |
| `docs/results.md` | Add agreement rate, order-swap result, length-padding result |

#### Implementation checklist
1. Write the rubric. Keep the system text outside any content you pass from users.
2. Label 15 cases yourself without looking at judge output first.
3. Run the judge on those 15, compute agreement.
4. Run order-swap and length-pad tests; record whether the judge failed them.
5. Decide the sampling rule (Decision 11) and write it down.

**Checkpoint:** What does a high exact-agreement rate on 15 cases not prove? Name one bias your judge showed or did not show.

---

### Milestone 7 — Retrieval quality tests
**Exam skills:** 5.1.6
**AWS cost:** cents (embedding calls; no standing vector store by Decision 6)

#### Why this matters — a concrete scenario
When an answer is wrong you must know whether retrieval failed (the right section never reached the model) or generation failed (the model had it and ignored it). Fixing the prompt when the real fault is chunking wastes a week. A separate retrieval scorecard puts the blame on the right layer.

#### How it works
```
for case with expected_passages:
    hits = retriever.search(case.question, k)            # ranked passage ids
    recall@k = |expected ∩ top_k| / |expected|
    rr       = 1 / rank of first expected passage (0 if none)
MRR = mean(rr)      p95 retrieval latency from results.jsonl retrieval_ms
context_relevance (optional): judge scores "does this passage help answer the question" 1-5

experiment: change chunk_size or top_k  → re-run retrieval only (no generation) → compare
interpretation:
   recall high, answer wrong  → generation / prompt
   recall low                 → retrieval / chunking / embeddings
```

#### What changes
| File | What changes |
|---|---|
| `src/evalharness/retrieval_score.py` | New |
| `tests/test_retrieval_score.py` | New. Recall and MRR on hand-built rankings |
| `docs/results.md` | Add retrieval scorecard, and a table of top_k / chunk_size vs recall, MRR, answer score |

#### Implementation checklist
1. Implement recall@k, MRR, p95 latency.
2. Print them separately from answer metrics.
3. Change `top_k` from 3 to 6 and chunk size once; show which layer moved the final score.
4. Write down which wrong answers in M3 were retrieval faults and which were generation faults.

**Checkpoint:** If recall@5 is 0.95 and faithfulness is low, where do you look first?

---

### Milestone 8 — Agent trajectory scoring
**Exam skills:** 5.1.7
**AWS cost:** low (agent cases only)

#### Why this matters — a concrete scenario
An agent passes every final-answer check but cost per task has doubled. The final answer was fine; the agent called the same tool four times. Correctness of the last message cannot see looping or redundant calls, which is exactly the exam's trajectory and efficiency question.

#### How it works
```
for agent case: result.tool_calls = [{name, args}, ...] in order
task_completion   = final answer satisfies reference (judge or match) AND required tools were called
tool_selection    = first tool call name == expected_tools[0].name
argument_correct  = args match expected (exact or field-subset match)
step_count        = len(tool_calls)   → flag if > step_limit (e.g. 3)
refusal case      = must_refuse_tool: pass only if tool_calls == []
failure list      = cases with the reason string (wrong tool, bad args, too many steps, called a tool when it should not)
```
The scorer reads your own trajectory log, so it does not depend on managed agent evaluation (a gap covered in `.claude/plans/domain5-project3-evaluation-gaps-lab.md`).

#### What changes
| File | What changes |
|---|---|
| `src/evalharness/agent_score.py` | New |
| `tests/test_agent_score.py` | New. Wrong tool, extra steps, refusal case |
| `docs/results.md` | Add agent scorecard and failure list |

#### Implementation checklist
1. Implement the scorer and the failure list.
2. Run it on both candidates.
3. Add the refusal-to-call-a-tool case and confirm a candidate that calls the tool fails it.
4. Set `step_limit` in the design note.

**Checkpoint:** What does a high completion rate with high step count tell you? Which exam answer names "trajectory"?

---

### Milestone 9 — Feedback capture and the review queue
**Exam skills:** 5.1.3, 5.1.5
**AWS cost:** cents (DynamoDB on demand, Lambda, API Gateway at lab volume)

#### Why this matters — a concrete scenario
A thumbs-down arrives on Tuesday. If it only lands in a log, the golden set never learns about it, and the same failure comes back after the next prompt change. The feedback loop turns a complaint into a new test case. Raw thumbs are noisy and late, so a small human review step decides which ones become cases.

#### How it works
```
POST /feedback {answer_id, rating: up|down, reason?}
   FastAPI (Mangum on Lambda) ─► DynamoDB table feedback  (PK answer_id, SK created_at)
sampler.py: export N thumbs-down + M random thumbs-up to review/queue.jsonl (answer, passages, reason)
reviewer labels each: {"correct": true|false, "should_be":"...", "category":"retrieval|prompt|model|data"}
promote.py: reviewed items with a should_be answer → new case appended to golden/cases.jsonl (schema-validated, id g0NN)
```
Store the question text and the answer version with the feedback, or the case cannot be rebuilt later. Do not store personal data you do not need.

#### What changes
| File | What changes |
|---|---|
| `src/evalharness/feedback_app.py` | New. FastAPI with `/feedback`, `/review/next`, `/review/{id}` |
| `src/evalharness/sampler.py`, `promote.py` | New |
| `infra/` | DynamoDB table and Lambda (console first, codified in M11) |
| `tests/test_promote.py` | New. Promotion produces a schema-valid case |

#### AWS resources
**DynamoDB table**
- **Console:** **Services → DynamoDB → Tables → Create table → Table name** `evalharness-feedback` → **Partition key** `answer_id` (String) → **Sort key** `created_at` (String) → **Table settings** Customize → **Capacity mode** On-demand → **Create table**.
- **CLI:**
  ```bash
  aws dynamodb create-table --table-name evalharness-feedback \
    --attribute-definitions AttributeName=answer_id,AttributeType=S AttributeName=created_at,AttributeType=S \
    --key-schema AttributeName=answer_id,KeyType=HASH AttributeName=created_at,KeyType=RANGE \
    --billing-mode PAY_PER_REQUEST --region ap-southeast-2
  ```

**Feedback Lambda (zip) with a function URL or API Gateway**
- **Console:** **Lambda → Create function → Author from scratch → Function name** `evalharness-feedback` → **Runtime** Python 3.12 → **Create function** → upload the zip (**Code → Upload from → .zip file**) → **Configuration → Environment variables** `TABLE_NAME` → **Configuration → Permissions** edit the role to allow `dynamodb:PutItem` and `dynamodb:Query` on the table only. For access: **Configuration → Function URL → Create function URL → Auth type** `AWS_IAM` (use IAM auth, not NONE).
- **CLI:**
  ```bash
  aws lambda create-function --function-name evalharness-feedback --runtime python3.12 \
    --handler evalharness.feedback_app.handler --zip-file fileb://build/feedback.zip \
    --role arn:aws:iam::$ACCOUNT_ID:role/evalharness-feedback-role --region ap-southeast-2
  aws lambda create-function-url-config --function-name evalharness-feedback --auth-type AWS_IAM
  ```
  For a public endpoint with throttling and API keys put API Gateway in front (the guide notes this as the option), at the cost of more setup.

#### Implementation checklist
1. Run the FastAPI app locally against DynamoDB Local or a real table.
2. Deploy to Lambda. Post one thumbs-down from `curl` (sign the request if using IAM auth, or use an API key through API Gateway).
3. Write the sampler and a plain-file review flow.
4. Promote one reviewed case and confirm `validate` passes.
5. Record in the decision log why DynamoDB feedback was chosen over SageMaker Ground Truth or Bedrock human evaluation at this size (compare in Project 3, M3).

**Checkpoint:** Why not add every thumbs-down straight to the golden set? What does the reviewer need to see?

---

### Milestone 10 — The regression gate
**Exam skills:** 5.1.4
**AWS cost:** low dollars per full gate run (CodeBuild minutes plus judge calls)

#### Why this matters — a concrete scenario
Nine days passed before anyone noticed the wrong citations. A gate would have stopped the prompt tweak on the day it was written, because citation correctness fell from 0.92 to 0.78 and the build failed with a table saying so. The point is that a change is blocked by a number, not an opinion.

#### How it works
```
baselines/baseline.json  (committed)   candidate scorecard.json
gate.py compares each metric:
   metric        baseline  candidate  delta   margin  status
   faithfulness   0.91      0.89      -0.02   0.03    PASS
   citation_ok    0.92      0.78      -0.14   0.03    FAIL
   cost/answer    $0.0031   $0.0036   +16%    +20%    PASS
exit 0 if all PASS, exit 1 on any FAIL, exit 2 if a scorecard is missing or a scorer errored (fail closed)
CodeBuild runs: validate → run candidate → score → gate; artifacts: scorecard + diff table
```
Updating the baseline is a deliberate commit with a reason, never an automatic overwrite.

#### What changes
| File | What changes |
|---|---|
| `src/evalharness/gate.py` | New. Per-metric margins, cost limit, diff table, exit codes |
| `buildspec.yml` | New. Gate job |
| `baselines/baseline.json` | New. Stored baseline |
| `tests/test_gate.py` | New. Pass, fail, missing scorecard, cost limit |
| `infra/` | CodeBuild project and role (console first) |

#### AWS resources
**CodeBuild project**
- **Console:** **Services → CodeBuild → Build projects → Create build project → Project name** `evalharness-gate` → **Source** GitHub (via CodeConnections) or S3 → **Environment** managed image, Amazon Linux, standard runtime, new service role → **Buildspec** use a buildspec file → **Create build project**. Add to the role: `bedrock:InvokeModel` on the candidate, judge and embedding models, and S3 read/write on the eval bucket.
- **CLI:**
  ```bash
  aws codebuild create-project --name evalharness-gate --source file://source.json \
    --artifacts type=NO_ARTIFACTS --environment file://env.json \
    --service-role arn:aws:iam::$ACCOUNT_ID:role/evalharness-codebuild-role --region ap-southeast-2
  aws codebuild start-build --project-name evalharness-gate --region ap-southeast-2
  ```
  JSON shapes: verify with `aws codebuild create-project help`.

#### Implementation checklist
1. Store the baseline from the better candidate.
2. Write the gate and its unit tests.
3. **Test failure:** weaken the prompt on purpose (remove the "cite the section" line), run, and confirm exit 1 with a readable diff table.
4. **Test pass:** make a harmless change (whitespace) and confirm exit 0.
5. Run the gate in CodeBuild on a path filter for prompt, model and retrieval config changes. No scheduled runs.
6. Freeze the margins in the design note.

**Checkpoint:** Why exit non-zero when a scorer errors rather than treat a missing score as zero change? What belongs in a margin choice?

---

### Milestone 11 — Deployment validation and the report
**Exam skills:** 5.1.8, 5.1.9
**AWS cost:** low (a handful of canary requests per run, a few alarms, one dashboard)

#### Why this matters — a concrete scenario
A provider updates the model version behind an alias. Error rates are flat but support leads say answers feel different. The gate cannot see it: it ran before the change. Only a scheduled check against a fixed reference set with a semantic drift measure catches a change that happens after release. And a weekly report is what leadership actually reads.

#### How it works
```
EventBridge Scheduler (rate 1 hour) ─► Lambda canary
   for each of ~10 fixed golden requests: call the deployed endpoint
      sim = cosine(embed(answer), embed(golden reference))      # Titan embeddings
      pass = sim >= threshold (e.g. 0.80)  AND  valid format  AND  no error
   judge a sample of 3 per run (hallucination / faithfulness)
   publish EMF: PassRate, DriftMean (1 - mean sim), JudgeFaithfulness, LatencyP95
CloudWatch alarm: PassRate < 0.8 for 2 datapoints  OR  DriftMean > 0.15   (thresholds are placeholders)
   ─► SNS email

Weekly report (EventBridge cron ─► Lambda): comparison table + bar chart (quality, cost, latency per candidate)
   ─► HTML in S3 report prefix ─► SNS message with the link
```
Trade-off: Synthetics gives scheduled runs and artifacts out of the box; a scheduled Lambda is cheaper and easier to customise (Decision 13).

#### What changes
| File | What changes |
|---|---|
| `src/evalharness/canary.py`, `report.py`, `metrics_emf.py` | New |
| `infra/` | Scheduler, canary Lambda, report Lambda, alarm, SNS topic, dashboard |
| `docs/results.md` | Add canary pass rate, drift metric, alarm test, the weekly report link |

#### AWS resources
**SNS topic and email subscription**
- **Console:** **SNS → Topics → Create topic → Standard** name `evalharness-alerts` → **Create subscription → Protocol Email** → confirm the email.
- **CLI:**
  ```bash
  aws sns create-topic --name evalharness-alerts --region ap-southeast-2
  aws sns subscribe --topic-arn <topic-arn> --protocol email --notification-endpoint you@example.com
  ```

**Canary Lambda and schedule**
- **Console:** **Lambda → Create function** `evalharness-canary` (Python 3.12, role with `bedrock:InvokeModel`, `cloudwatch:PutMetricData` or EMF logging, S3 read for the reference set). Then **EventBridge → Scheduler → Schedules → Create schedule → Name** `evalharness-canary-hourly` → **Schedule pattern** Recurring, rate `1 hour` → **Target** AWS Lambda → select the function → **Create schedule**.
- **CLI:**
  ```bash
  aws scheduler create-schedule --name evalharness-canary-hourly --schedule-expression "rate(1 hour)" \
    --flexible-time-window Mode=OFF \
    --target '{"Arn":"<lambda-arn>","RoleArn":"<scheduler-role-arn>"}' --region ap-southeast-2
  ```
  Verify flags with `aws scheduler create-schedule help`. The scheduler role needs `lambda:InvokeFunction` on the function.

**Alarm and dashboard**
- **Console:** **CloudWatch → Alarms → Create alarm → Select metric →** your custom namespace → `PassRate` → **Statistic** Average, **Period** 1 hour → **Threshold** Lower than 0.8 → **Notification** SNS topic → **Create alarm**. **CloudWatch → Dashboards → Create dashboard** → add widgets for PassRate, DriftMean, LatencyP95.
- **CLI:**
  ```bash
  aws cloudwatch put-metric-alarm --alarm-name evalharness-canary-passrate \
    --namespace EvalHarness --metric-name PassRate --statistic Average --period 3600 \
    --evaluation-periods 2 --threshold 0.8 --comparison-operator LessThanThreshold \
    --alarm-actions <sns-topic-arn> --region ap-southeast-2
  aws cloudwatch put-dashboard --dashboard-name evalharness --dashboard-body file://dashboard.json
  ```

**Report bucket prefix** reuses the M5 bucket. Add a lifecycle rule if you keep reports long.

#### Implementation checklist
1. Deploy the assistant wrapper behind a Lambda (or Function URL) as the "deployed endpoint". Keep it minimal.
2. Write and deploy the canary. Confirm it publishes metrics.
3. **Test failure:** switch the deployed model to a weaker one and confirm the alarm enters ALARM (the guide's test).
4. Write the report; render the comparison chart and table for both candidates including cost per answer; write to S3; send via SNS.
5. Codify the infra in CDK (`cdk deploy` for feedback API, canary, scheduler, alarm, dashboard, CodeBuild).

**Checkpoint:** Why does a pre-release gate not replace a scheduled canary? What would make the similarity threshold wrong?

---

### Milestone 12 — Cleanup
Evaluation work leaks money quietly (the guide's list): repeated full-set judge runs, evaluation jobs started on a large dataset by mistake, a scheduled canary left running, a vector store kept alive for retrieval tests. Delete in this order:
1. Disable and delete the **EventBridge Scheduler schedules** (canary, weekly report). Console: **EventBridge → Scheduler → Schedules → Delete**. CLI: `aws scheduler delete-schedule --name evalharness-canary-hourly`.
2. Stop any running or queued **evaluation jobs**. Console: **Bedrock → Evaluations**. CLI: `aws bedrock stop-evaluation-job --job-identifier <arn>` (verify with help).
3. Delete the CodeBuild project, Lambdas, Function URL or API, alarms, dashboard, SNS topic. `cdk destroy` covers what CDK created. Console-created resources are deleted by hand.
4. Delete the DynamoDB table. CLI: `aws dynamodb delete-table --table-name evalharness-feedback`.
5. Empty and delete the S3 bucket (golden mirror, results, eval output, reports). CLI: `aws s3 rm s3://evalharness-$ACCOUNT_ID --recursive` then `aws s3api delete-bucket --bucket evalharness-$ACCOUNT_ID`.
6. Delete log groups for each Lambda (`/aws/lambda/evalharness-*`) and any CodeBuild log group.
7. Delete the IAM roles created here.
8. List what remains: `aws resourcegroupstaggingapi get-resources --tag-filters Key=project,Values=evalharness` (needs tagging at creation).

Keep `docs/design-note.md`, `docs/decision-log.md` and `docs/results.md`. Never commit `.env`, API keys, or account IDs.

---

## Definition of done

From the guide:
- [ ] `python -m evalharness.cli run` followed by `score` produces a scorecard for two candidates from the same golden set, and the numbers are identical when the stored results are re-scored.
- [ ] A Bedrock evaluation job completes against your results, and the report shows its metrics next to your own for the same cases.
- [ ] The custom judge reports an agreement rate with human labels on at least 15 cases and a result for the order-swap bias test.
- [ ] Retrieval metrics (recall at k, MRR, p95 latency) print separately from answer metrics, and changing top-k visibly changes the retrieval numbers.
- [ ] The agent scorer prints task completion rate and tool-selection accuracy, including the refusal case.
- [ ] Posting feedback for an answer ID stores a record, and the promote script adds a reviewed case to the golden set.
- [ ] The gate exits non-zero on the deliberately weakened prompt and zero on an unchanged candidate, and the pipeline job shows both outcomes.
- [ ] The synthetic workflow runs on its schedule, publishes a drift metric, and the alarm enters ALARM when the deployed model is swapped for a weaker one.
- [ ] A weekly report with a model comparison chart exists in S3, and cost per answer for each candidate appears in it.

Added by this plan:
- [ ] The gate exits non-zero (not zero) when a scorer errors or a scorecard is missing.
- [ ] The decision log has at least one entry per milestone.
- [ ] M12 completed; no schedules, evaluation jobs, or log groups remain.

---

## Cost, Region, and account notes

- Run everything in `ap-southeast-2` and confirm there that the generation models, judge model, embedding model, evaluation jobs and any RAG evaluation support are available. The guide says support varies by model and Region and changes. Cross-Region inference can send judge calls to another Region; read the data handling notes if that matters.
- **Judging is the cost trap.** Every judged metric is another model call per case, and a strong judge costs like a strong model. Judge a sample while iterating, the full set for gate runs. Cache generation, re-score, never regenerate to add a metric.
- Evaluation jobs bill the model and judge calls they make plus storage. Start small.
- Golden sets can contain real customer questions in a real project. Remove personal data, encrypt the bucket, apply retention rules. Here data is synthetic.
- A scheduled canary costs very little with a handful of requests per run. **Stop it when you finish.**
- The guide's estimate for the whole build: a few dollars, plus a few dollars more each time you run a full gate, with a 60 to 100 case set, small generation models and a mid-priced judge on a sample. Check current prices instead of relying on this.
- Never commit `.env`, API keys, or account IDs.

---

## Stretch ideas (from the guide)

Run the same gate against a cheaper model and plot the quality and cost trade-off. Add a pairwise judge that compares two candidates head to head. Add a shadow deployment that sends a copy of live traffic to the new version and compares answers offline. Evaluate a Bedrock Agent or AgentCore agent with managed agent evaluation if available (see `.claude/plans/domain5-project3-evaluation-gaps-lab.md`). Connect the drift metric to the observability stack from Domain 4. Run the runner as an ECS Fargate scheduled task for a very large golden set.

---

## Concept docs I suggest we write as we go

- `evaluation_methods_decision_table.md` (before M3): managed job vs custom judge vs human review vs gate vs canary, when each wins
- `llm_as_a_judge_biases.md` (before M6): position, length, self-preference, and how to test each
- `retrieval_vs_generation_blame.md` (before M7): recall, MRR, and what each failure pattern means
- `quality_gate_design.md` (before M10): margins, baselines, fail-closed exit codes
- `synthetic_canary_and_drift.md` (before M11): embedding similarity, thresholds, alarm design
