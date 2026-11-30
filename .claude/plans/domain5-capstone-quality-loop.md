# Plan: Domain 5 / Capstone — genai-quality-loop

**Status:** Draft. No code or AWS resources created. Awaiting approval of the Decisions table before M1.
**Study guide source:** Domain 5 study guide → project map section → "Optional capstone: one quality loop" (plus the skill coverage map, "What the projects leave out" and "Suggested order and effort" just above it).
**Build after:** Domain 5 Projects 1 and 2 are at least through their core milestones (P1 M1 to M10, P2 M1 to M10). Their plans, whose milestone names this plan reuses:
- `.claude/plans/domain5-project1-eval-release-gate-harness.md` (P1, `genai-eval-harness`)
- `.claude/plans/domain5-project2-troubleshooting-toolkit.md` (P2, `genai-troubleshooting-toolkit`)

The third plan, `.claude/plans/domain5-project3-evaluation-gaps-lab.md`, is **not** a dependency. Nothing from it is copied. Its M4 (traffic split) is only referenced as a stretch.
**Format reference:** `.claude/plans/domain3-capstone-governed-knowledge-assistant.md`, `.claude/plans/domain3-project1-safety-gateway.md`, plus the Plan Writing Standards and Implementation Guidance Standards in `AGENTS.md`.
**Effort:** the guide's estimate for the capstone is about 2 days (a developer who finished both projects). Planning estimate for this plan, which is more detailed than the guide's sketch, not a measurement: 2 to 4 days part-time, because the pieces already exist and the work is wiring and the three drills. Stop after any milestone once it has taught you what you needed, and keep the decision log.

---

## Decisions (proposed defaults — change any before M1)

| # | Question | Default |
|---|---|---|
| 1 | Region | `ap-southeast-2`. **M1 preflight** is the union of the P1 and P2 preflights: generation, judge and embedding models, Converse, evaluation jobs (only if you keep P1 M5 in the loop), X-Ray, EventBridge Scheduler, CodeBuild. One missing feature is resolved in M1 using the source plan's fallback. Availability in `ap-southeast-2` is unverified for several items, check current docs before implementing. |
| 2 | IaC | CDK (Python). Console and CLI first in each slice, codified at the end of the slice. |
| 3 | Python | 3.12. Lambda zip packages. |
| 4 | Independence | New folder `genai-quality-loop`. Modules are **copied** from P1 and P2, never imported across project folders (AGENTS.md). The "copied from" column in the repo layout lists every copy. Run the original tests against each copy before editing. |
| 5 | System under test | One small assistant: the **shipment-exceptions assistant from P2** (templates, retriever, Converse, JSON contract) with the P1 golden-set idea applied to it. The insurer assistant from P1 is not carried over. This avoids two assistants. Record the choice as a decision log entry. The P1 `assistant()` wrapper shape is kept so the harness can call it. |
| 6 | Golden set | About 60 cases rewritten for the logistics assistant, reusing the P1 schema. Includes the P2 failure cases (long email, wrong carrier, malformed format). Tagged by `layer` as well as `topic` so a failing case points at a stage. |
| 7 | Retriever | Own in-process index (as P2 M1). No standing vector store. |
| 8 | Compute | The assistant runs as **one Lambda** (zip, Mangum adapter) behind a Function URL with IAM auth, as the "deployed endpoint". Gate and eval run in CodeBuild. Canary runs in Lambda via EventBridge Scheduler. No ECS needed. |
| 9 | Pipeline order | Cheapest check first: P2 template and schema tests, then prompt diff, then P1 evaluation, then P1 gate. A cheap failure stops the pipeline before judge cost is spent. |
| 10 | Diagnosis on failure | A gate failure or a canary alarm runs the P2 `diagnose` module and **attaches its output to the report** (the guide's "gate with a diagnosis attached"). The module is read-only and never changes the deployment. |
| 11 | Rollback | Deployment uses a Lambda alias. Gate pass moves the alias to the new version. A canary alarm moves it back (alarm-driven repin, a small Lambda). This is the only automatic remediation in the capstone. |
| 12 | Feedback to golden | Feedback API (copied from P1) feeds a **daily sampler and a human review file**. A reviewed case enters the golden set through the schema-checked promote script. Never auto-add unreviewed feedback. |
| 13 | Failure to golden | When the gate or the canary fails on a case that is not already in the golden set, `promote_failure.py` writes a **candidate** case into the review file (not the golden set). |
| 14 | Judge control | Judge a sample on iteration, full set only on the release gate. `maxTokens` capped. Scheduled jobs (canary) judge 3 cases per run. |
| 15 | Logging | P2 rule: sizes, IDs, versions and hashes by default. Full text only behind `DEBUG_PROMPTS=1` and a short-retention group. Log group encrypted. |
| 16 | Tests | Unit tests with fakes for copied modules (metric math, gate, validator, classifier, schema, diff rules, promote). Each drill is a saved-output test. No infra tests. |
| 17 | Account | Sandbox account. Budgets alert first. |
| 18 | Decision log | One entry per milestone: what evidence ruled out the alternative (the guide's exam tip). A deliverable of each milestone. |

---

## Problem statement

The insurer and logistics stories from Projects 1 and 2 meet in one operating model. A shipment-exceptions assistant is changed every week: prompt versions, a cheaper model, chunk size. The team wants a single loop that runs on every change:

**evaluate, gate, deploy, validate, diagnose when something fails, and feed what is learned back into the test set.**

Requirements (from the guide's capstone):
1. A change (prompt, model, chunking) first passes the P2 prompt and schema tests, then a P1 evaluation run, then the P1 release gate.
2. A passing change is deployed. A failing change is handed to the P2 diagnostics, and the report names the layer and cause.
3. After deployment, the P1 synthetic canary runs on a schedule. An alarm hands the failure to the P2 diagnostics and traces it to a stage.
4. User feedback and diagnosed failures flow back into the golden set (through review).
5. Definition of done (the guide's wording): a deliberately bad change is stopped by the gate with a diagnosis attached, a bad deployment is caught by the canary and traced to a stage, and a user complaint becomes a new golden case within a day.

**Goal:** the seams between the two projects hold. The golden set schema works for both. The prompt versions match between the diff tool and the gate. The trace IDs from P2 appear in the canary failure report. The diagnosis attaches to the gate report without re-running the model.

How the exam phrases it: "the team needs to detect quality regressions and find the cause with minimal manual effort". The best answer combines automated evaluation with traceability and a feedback path, and keeps cost low by running cheap checks first.

---

## Exam skills practiced

Every Domain 5 skill is practiced in P1 and P2. The capstone repeats them at the **seam**. "Source" lists the source-plan milestones that are copied or reused.

| Skill | What it asks | Capstone milestone | Source plan milestone |
|---|---|---|---|
| 5.1.1 | Metrics beyond classic ML | M2 | P1 M2 (Golden dataset and metric definitions), P1 M4 (Automatic metrics and a price table) |
| 5.1.2 | Systematic model evaluation, cost-performance | M2, M4 | P1 M3 (Candidate runner), P1 M4 |
| 5.1.3 | User-centered evaluation | M6 | P1 M9 (Feedback capture and the review queue) |
| 5.1.4 | Quality gates and regression tests | M3, M4 | P1 M10 (The regression gate), P2 M5 (Prompt regression tester) |
| 5.1.5 | LLM-as-a-judge and human feedback | M2, M6 | P1 M6 (Custom LLM-as-a-judge with calibration), P1 M9 |
| 5.1.6 | Retrieval quality testing | M2 | P1 M7 (Retrieval quality tests) |
| 5.1.7 | Agent performance | Not in scope (assistant has no tools) | P1 M8 is not copied. Optional stretch |
| 5.1.8 | Reporting | M4, M7 | P1 M11 (Deployment validation and the report) |
| 5.1.9 | Deployment validation | M5 | P1 M11 |
| 5.2.1 | Content handling | M3, M7 | P2 M2 (Request validator), P2 M3 (Dynamic chunking) |
| 5.2.2 | Integration issues | M3, M5 | P2 M4 (Error classifier and response analysis) |
| 5.2.3 | Prompt problems | M3, M4 | P2 M5 (Prompt regression tester) |
| 5.2.4 | Retrieval problems | M4, M7 | P2 M6 (Retrieval diagnostics) |
| 5.2.5 | Prompt maintenance | M3, M5 | P2 M7 (Template tests and schema validation), P2 M8 (Prompt observability with traces and logs) |

Skill 5.1.7 is deliberately out of the capstone: the shipment assistant has no tool calls. The six gaps the guide names (human evaluation jobs, Ground Truth/A2I, managed agent evaluation, live canary/A-B, QuickSight, embedding drift over weeks) are not capstone work. See `.claude/plans/domain5-project3-evaluation-gaps-lab.md`.

---

## Architecture

```
 developer change (prompt vN, model, chunking)  ──git push──►  CodeBuild "release" project
                                                                      │
   ┌──────────────────────────────────────────────────────────────────┘
   ▼
 STAGE A  cheap, deterministic (P2 modules, no model call or one small call per case)
    template_check ─► schema_check on stored sample outputs ─► prompt_diff vs current ─► (fail: stop, report)
   ▼
 STAGE B  evaluation (P1 modules)
    runner on golden set ─► automatic metrics ─► judge (sample) ─► retrieval scorer ─► scorecard
   ▼
 STAGE C  gate (P1)  baseline compare, margins, cost limit
    PASS ─────────────────────────────────────────────┐          FAIL ─► P2 diagnose on failing cases
                                                      ▼                 (error class, retrieval verdict, prompt diff,
                                  deploy: publish Lambda version, move alias "live"   truncation report)
                                                      │                  ─► report = scorecard diff + diagnosis
                                                      ▼                  ─► candidate cases ─► review file
                     EventBridge Scheduler (hourly) ─► canary Lambda (P1 canary + P2 trace ids)
                                                      │ fixed requests, embedding similarity, judge on 3
                                                      ▼
                                       CloudWatch alarm ─► SNS + rollback Lambda (alias back to previous version)
                                                      │
                                                      ▼
                                       P2 diagnose on the canary's failing request ids (X-Ray + Logs Insights)
                                                      │  names the stage: validate | render | retrieve | converse | parse
                                                      ▼
 users ─► thumbs / reason ─► feedback API (DynamoDB) ─► daily sampler ─► review file ─► promote (schema check) ─► golden set
                                                                                              ▲
                                  failed gate or canary cases ──► candidate cases ───────────┘
 Fail closed everywhere: a missing scorecard, a scorer error or a diagnose error exits non-zero. Never "pass".
```

Why the pipeline order is cheap-first: a template bug costs nothing to find in Stage A and costs a full judge run to find in Stage B. The diagnosis step runs only on failure and only on the failing cases, so it is cheap when it runs.

---

## Repo layout (follows AGENTS.md)

A new, independent top-level folder. Nothing is imported from another project.

```
genai-quality-loop/
├── pyproject.toml / uv.lock / .python-version / .venv/
├── src/quality_loop/
│   ├── app/                    ← the shipment assistant: pipeline.py, retriever.py, templates.py          (copied from P2 src/tkit/app/, fault switches kept for the drill)
│   ├── bedrock_client.py       ← small Converse wrapper + retry config                                    (written here, about 40 lines)
│   ├── schema.py               ← golden case + result schemas                                             (copied from P1 schema.py, `layer` tag added)
│   ├── runner.py               ← resumable candidate runner                                               (copied from P1 runner.py)
│   ├── pricing.py              ← price table with date                                                    (copied from P1 pricing.py)
│   ├── metrics_auto.py         ← match, citation, length, self-consistency                                (copied from P1)
│   ├── judge.py                ← rubric, strict JSON, bias tests                                          (copied from P1)
│   ├── retrieval_score.py      ← recall@k, MRR, p95 latency                                               (copied from P1)
│   ├── scorecard.py / gate.py / report.py                                                                 (copied from P1; report extended with diagnosis section)
│   ├── validator.py / chunker.py                                                                          (copied from P2)
│   ├── classifier.py / logging_json.py / tracing.py                                                       (copied from P2)
│   ├── template_check.py / schema_check.py / prompt_diff.py                                               (copied from P2)
│   ├── retrieval_diag.py       ← retrieval verdict                                                        (copied from P2)
│   ├── diagnose.py             ← triage tree; new: takes a list of failing case ids / request ids         (copied from P2, changed)
│   ├── attach.py               ← diagnose output → report section                                         (new)
│   ├── canary.py               ← P1 canary + carries trace ids into the failure report                    (copied from P1, changed)
│   ├── feedback_app.py / sampler.py / promote.py                                                          (copied from P1)
│   ├── promote_failure.py      ← failing case → candidate case in the review file                         (new)
│   ├── rollback.py             ← Lambda alias repin on alarm                                              (new, about 30 lines)
│   └── cli.py                  ← stage-a | stage-b | gate | diagnose | report | promote
├── golden/                     ← cases.jsonl (~60), human_labels.jsonl, METRICS.md
├── prompts/exceptions/         ← v1.md, v2.md, v3_weak.md
├── schemas/response.schema.json
├── data/docs/ data/emails/     ← synthetic runbooks and carrier emails
├── baselines/                  ← baseline.json (committed)
├── runbook/symptom_to_cause.md ← copied from P2
├── tests/
├── infra/                      ← CDK (Python): bucket, table, lambdas, alias, scheduler, alarm, sns, codebuild, log group
├── buildspec.yml
├── docs/
│   ├── design-note.md          ← seams, thresholds, order, risk register
│   ├── decision-log.md
│   ├── results.md              ← measurement tables per slice
│   └── drill-report.md         ← the three drills
└── README.md
```

Rule for the copies: copy the file, run its original tests against it in the new folder, and only then edit. Note any behaviour you changed in the decision log.

---

## Tech stack

| Piece | Choice | Why |
|---|---|---|
| Pipeline | CodeBuild project running `quality-loop stage-a`, `stage-b`, `gate`, `diagnose` | AWS-native CI; a gate is a script with an exit code |
| Assistant | One Lambda zip behind a Function URL (IAM auth), published versions and a `live` alias | Versions plus an alias give a rollback target without new infrastructure |
| Evaluation | P1 runner, automatic metrics, calibrated judge, retrieval scorer | Reused as is; the managed evaluation job (P1 M5) is optional in the loop |
| Diagnosis | P2 validator, classifier, prompt diff, retrieval diagnostics, schema checks, `diagnose` | Runs only on failure |
| Deployment validation | EventBridge Scheduler → canary Lambda → EMF metrics → CloudWatch alarm → SNS and rollback Lambda | Cheap, scheduled, closes the loop |
| Tracing and logs | OpenTelemetry to X-Ray, JSON logs to an encrypted short-retention group, Logs Insights | Lets the canary failure name a stage |
| Feedback | FastAPI on Lambda, DynamoDB, sampler, review file | Reused from P1 |
| Reporting | HTML to S3, SNS link, CloudWatch dashboard | One page per release with the scorecard diff and the diagnosis |

---

## Milestones

Each milestone ends with a **decision log** entry and an updated `docs/results.md` row.

### Milestone 1 — Design note, budget guard, preflight, and the copy plan
**Exam skills:** 5.1.4, 5.1.2
**Source milestones:** P1 M1 (Design note, budget guard, preflight, and the assistant under test), P2 M1 (Design note, budget guard, preflight, and the reference app with fault switches)
**AWS cost:** cents

#### Why this matters — a concrete scenario
Two projects ago the golden set and the logs each had their own shape. If you copy both without deciding how they join, the first seam failure shows up in M5, when the canary reports a failing request ID and the diagnose module cannot find it in the golden set. Write the contract between the two halves before copying anything: the case schema, the prompt version string, the trace ID field, and the order of the stages.

#### How it works
```
seam contract (design-note.md):
   case id          "g014"                         used by: runner, scorer, gate, diagnose, canary, promote
   prompt version   "exceptions@v2"                used by: runner config, prompt_diff, spans, logs, report
   trace/request id uuid4, in every log line + span used by: diagnose, canary report, feedback records
   layer tag        validate|render|retrieve|converse|parse   used by: golden cases, diagnose output, report
   stage order      A (template, schema, diff) → B (run, score) → C (gate) → deploy → canary
preflight: union of P1 and P2 checks → OK / MISSING → fallback recorded
copy plan: table of every file, its source plan milestone, and the test to run after copying
```

#### What changes
| File | What changes |
|---|---|
| `docs/design-note.md` | New. Seam contract, stage order, thresholds (margins from P1 Decision 10 as starting values), canary thresholds, risk register |
| `docs/decision-log.md` | New. Entry 1: why the P2 shipment assistant is the single system under test (Decision 5) |
| `scripts/preflight.py` | New. Union feature check |
| `pyproject.toml` | New. `uv init`, pin 3.12, `uv add boto3 jsonschema pydantic fastapi mangum opentelemetry-sdk`, dev `pytest` |

#### AWS resources
**AWS Budgets alert**
- **Console:** **Services → Billing and Cost Management → Budgets → Create budget → Customize (advanced) → Cost budget → Budget name** `quality-loop-sandbox` → **Monthly** → **Budgeted amount** 25 USD → **Alert threshold** 80% → **Email recipients** → **Create budget**.
- **CLI:** `aws budgets create-budget --account-id $ACCOUNT_ID --budget file://budget.json --notifications-with-subscribers file://notifications.json` (JSON shapes: verify with `aws budgets create-budget help`).

**Preflight** (checks only, no resources)
- **Console:** **Bedrock → Model catalog** (generation, judge, embedding models), **Bedrock → Evaluations** (only if you keep the managed job), **CloudWatch → Traces**, **EventBridge → Scheduler**, **CodeBuild**.
- **CLI:**
  ```bash
  aws bedrock list-foundation-models --region ap-southeast-2 --by-output-modality TEXT \
    --query 'modelSummaries[].[modelId,modelName]' --output table
  aws scheduler list-schedules --region ap-southeast-2
  aws codebuild list-projects --region ap-southeast-2
  ```

#### Implementation checklist
1. Create the budget alert.
2. Run preflight; record fallbacks.
3. Write the seam contract and the copy plan table.
4. `uv init genai-quality-loop`; create `src/`, `tests/`, `infra/`, `README.md`. Work only inside it.
5. Write decision log entry 1.

**Checkpoint:** Which three identifiers must be identical across both halves, and where does each get written?

---

### Milestone 2 — Copy the P1 evaluation core and run it on the shipment assistant
**Exam skills:** 5.1.1, 5.1.2, 5.1.5, 5.1.6
**Source milestones:** P1 M2 (Golden dataset and metric definitions), P1 M3 (Candidate runner with usage records), P1 M4 (Automatic metrics and a price table), P1 M6 (Custom LLM-as-a-judge with calibration), P1 M7 (Retrieval quality tests)
**AWS cost:** low (60 cases, one candidate, small model, judge on a sample)

#### Why this matters — a concrete scenario
The copied P1 modules were written against an insurer assistant and its golden set. They will run, and they will measure the wrong thing, until the golden set describes the logistics assistant. A scorecard that says 0.91 for the wrong cases is worse than no scorecard.

#### How it works
```
copy P1 files → run their original tests in the new folder (green) → then edit
rewrite golden/cases.jsonl for the shipment assistant:
   carriers x4, topics: customs hold, damaged goods, missed pickup, address change
   each case: question, reference, expected_passages (runbook ids), layer tag (which stage a failure here would indicate)
   include the P2 failure shapes: very long email (end-of-input instruction), wrong-carrier lookalike, strict-JSON case
re-label 15 cases by hand; re-measure judge agreement on the new domain (the old agreement number does not transfer)
run: runner → metrics_auto → judge (sample) → retrieval_score → scorecard v0
```

#### What changes
| File | What changes |
|---|---|
| `src/quality_loop/` | Copied P1 modules (see layout). `schema.py` gets a `layer` field |
| `golden/cases.jsonl`, `human_labels.jsonl`, `METRICS.md` | New content for the logistics domain |
| `tests/` | Copied tests for schema, metrics, judge parsing, retrieval maths |
| `docs/results.md` | Scorecard v0, judge agreement, retrieval numbers |

#### AWS resources
No new resources. Bedrock Runtime calls only.
- **Console:** **Bedrock → Playgrounds → Chat** with the judge model: paste one rubric prompt to check the JSON-only output.
- **CLI:**
  ```bash
  aws bedrock-runtime converse --region ap-southeast-2 --model-id <judge-model-id> \
    --inference-config '{"maxTokens":300,"temperature":0}' \
    --messages '[{"role":"user","content":[{"text":"<rubric prompt with one case>"}]}]'
  ```

#### Implementation checklist
1. Copy P1 modules and tests; run the tests.
2. Rewrite the golden set and METRICS.md; validate with the copied schema check.
3. Run the candidate and print scorecard v0. Re-score from stored results and confirm identical numbers.
4. Re-label 15 cases and recompute judge agreement.
5. Decision log entry: which P1 thresholds you kept and which you changed.

**Checkpoint:** Why does the judge's agreement rate not transfer when the domain changes?

---

### Milestone 3 — Stage A: the P2 prompt and schema tests in front of the evaluation
**Exam skills:** 5.1.4, 5.2.1, 5.2.2, 5.2.3, 5.2.5
**Source milestones:** P2 M2 (Request validator and context overflow diagnostic), P2 M4 (Error classifier and response analysis), P2 M5 (Prompt regression tester), P2 M7 (Template tests and schema validation)
**AWS cost:** low

#### Why this matters — a concrete scenario
Someone edits the template and misspells a variable. In P1 alone that change would run all 60 cases through the model and the judge, cost a few dollars, and fail with a pile of low scores that look like a quality drop. A render check would have failed in one second for free. Stage A is the cheap filter in front of the expensive stage.

#### How it works
```
quality-loop stage-a --candidate configs/cand_v2.yaml
   1. template_check   render every template with edge-case variables           → fail fast on "{{" left over
   2. schema_check     validate the stored sample outputs (10 saved responses)   → fail on format drift
   3. validator        run the longest 5 inputs through estimate + budget        → report overflow risk (no model call)
   4. prompt_diff      current prod version vs candidate on the golden cases     → better/worse/same/flipped, decision rule
   exit 0 → proceed to Stage B       exit 1 → stop, print the failing check with its P2 cause
every failure line carries the P2 cause name and the runbook row
```
Stage A runs the model only for step 4, and only on the golden cases tagged `must_pass`, so the cost is bounded.

#### What changes
| File | What changes |
|---|---|
| `src/quality_loop/` | Copied P2 modules: validator, chunker, classifier, logging_json, template_check, schema_check, prompt_diff |
| `src/quality_loop/cli.py` | `stage-a` command |
| `prompts/exceptions/` | v1, v2, v3_weak |
| `tests/` | Copied P2 tests plus `test_stage_a_order.py` (cheap checks run before model calls) |
| `docs/results.md` | Stage A results for v2 (pass) and v3_weak (fail) |

#### AWS resources
No new resources. The error classifier needs no AWS setup here.

#### Implementation checklist
1. Copy P2 modules and tests; run them green.
2. Wire `stage-a` and confirm `FAULT_TEMPLATE_BUG=1` fails in Stage A in under a few seconds with zero model calls.
3. Confirm v3_weak is reported **worse** with named cases.
4. Decision log: what Stage A catches that Stage B would only have caught later and at higher cost.

**Checkpoint:** Which Stage A check costs nothing, and which makes a model call?

---

### Milestone 4 — Stage C: the gate with a diagnosis attached
**Exam skills:** 5.1.4, 5.1.8, 5.2.3, 5.2.4
**Source milestones:** P1 M10 (The regression gate), P2 M6 (Retrieval diagnostics)
**AWS cost:** low dollars per full gate run

#### Why this matters — a concrete scenario
The gate in P1 says "citation_ok fell from 0.92 to 0.78, exit 1". That is useful and still leaves the engineer asking "why?". A gate that also prints "11 of the 14 failing cases retrieved the wrong runbook; embedding model and chunk size unchanged; the prompt diff shows the rule 'cite runbook id' removed" turns a red build into a fix in minutes. This is the guide's first definition-of-done item.

#### How it works
```
quality-loop gate  → exit 1 on FAIL (as P1)
   on FAIL: attach.diagnose(failing_case_ids)
      for each failing case (cap at 20 to bound cost):
         if result.error             → classifier cause + action
         elif schema invalid         → schema check reason
         elif stop_reason max_tokens → truncation report
         elif expected passage not in top-k → retrieval_diag verdict
         else                        → prompt_diff against previous version on this case
      aggregate: counts per cause, top 3 causes, the layer tag most represented
   report.html:  [scorecard diff table] + [diagnosis section: cause counts, layer, example evidence, runbook rows]
   promote_failure.py: write each failing case not already in golden to review/candidates.jsonl
fail closed: diagnose itself errors → exit 2, report says "diagnosis unavailable" (the gate result still stands)
```
Diagnosis never changes the gate verdict. It explains it.

#### What changes
| File | What changes |
|---|---|
| `src/quality_loop/attach.py`, `diagnose.py` | New and changed. `diagnose` takes a list of case ids |
| `src/quality_loop/report.py` | Adds the diagnosis section |
| `src/quality_loop/promote_failure.py` | New |
| `buildspec.yml` | Stages A, B, C then diagnose-on-fail, upload report as artifact |
| `tests/test_attach.py` | New. Canned failing results route to the expected cause |
| AWS | CodeBuild project and role; S3 bucket for reports and results |

#### AWS resources
**S3 bucket**
- **Console:** **S3 → Create bucket → Bucket name** `qloop-<account-id>` → **Region** `ap-southeast-2` → **Block all public access** on → **Default encryption** SSE-S3 (or KMS) → **Create bucket**.
- **CLI:** `aws s3 mb s3://qloop-$ACCOUNT_ID --region ap-southeast-2`

**CodeBuild project**
- **Console:** **CodeBuild → Build projects → Create build project → Project name** `qloop-release` → **Source** GitHub (CodeConnections) or S3 → **Environment** managed image, Amazon Linux, standard runtime, new service role → **Buildspec** use a buildspec file → **Create**. Edit the service role to allow `bedrock:InvokeModel` on the candidate, judge and embedding models, S3 read/write on the bucket, and `lambda:PublishVersion` and `lambda:UpdateAlias` on the assistant function (added in M5).
- **CLI:**
  ```bash
  aws codebuild create-project --name qloop-release --source file://source.json \
    --artifacts file://artifacts.json --environment file://env.json \
    --service-role arn:aws:iam::$ACCOUNT_ID:role/qloop-codebuild-role --region ap-southeast-2
  aws codebuild start-build --project-name qloop-release --region ap-southeast-2
  ```
  JSON shapes: verify with `aws codebuild create-project help`.

#### Implementation checklist
1. Store the baseline from the passing candidate.
2. Run v3_weak through the whole pipeline; the gate must exit 1 and the report must name the cause and layer.
3. Run the `FAULT_BAD_CHUNK=1` build; the report must name a retrieval verdict (this is the "gate with a diagnosis attached" drill of M7).
4. Confirm candidate cases appear in the review file and are **not** in the golden set until reviewed.
5. Decision log: margin choices and the 20-case diagnosis cap.

**Checkpoint:** Why must diagnosis never change the gate verdict? What is the cost control on diagnosis?

---

### Milestone 5 — Deploy, canary, alarm, and rollback with trace IDs
**Exam skills:** 5.1.9, 5.1.8, 5.2.2, 5.2.5
**Source milestones:** P1 M11 (Deployment validation and the report), P2 M8 (Prompt observability with traces and logs)
**AWS cost:** low (hourly canary with a handful of requests, one alarm, one Lambda, one log group)

#### Why this matters — a concrete scenario
A gate pass proves the candidate was good on the golden set at release time. A provider-side model update, a changed environment variable, or an index that goes stale breaks the deployed system later. An error-rate alarm sees only exceptions. The canary compares output to approved answers, and when it fails, the on-call person needs more than "PassRate 0.6". The failure report must carry request IDs so the P2 trace can name the stage that failed.

#### How it works
```
deploy step (after gate PASS):
   aws lambda publish-version → new version N
   update-alias live → N        (previous version M stored in SSM or the report)
canary Lambda (hourly, Scheduler):
   for each of 10 fixed golden requests: call the Function URL (IAM-signed)
      record {case_id, request_id, trace_id, sim, schema_ok, stage_ms{...}, error?}
      pass = sim >= threshold AND schema_ok AND no error
   judge 3 sampled answers (faithfulness)
   EMF metrics: PassRate, DriftMean, SchemaFailRate, JudgeFaith ; failing request_ids written to a canary-failures log line
alarm: PassRate < 0.8 for 2 periods OR DriftMean > 0.15   (thresholds are starting values)
   ─► SNS email  AND  rollback Lambda:  update-alias live → previous version
   ─► diagnose run on the canary-failures request ids:
         X-Ray trace by trace_id → slowest / failing span → stage name
         Logs Insights: stage outcomes for that request_id → cause via classifier/schema check
         output: "stage=retrieve, cause=embedding_mismatch" (or converse/validation/parse ...)
```
The rollback is the only automatic remediation. It repoints the alias, it never edits prompts or the golden set.

#### What changes
| File | What changes |
|---|---|
| `src/quality_loop/canary.py`, `rollback.py`, `tracing.py` | Copied/changed/new |
| `infra/` | Assistant Lambda with alias `live`, Function URL (IAM auth), canary Lambda, Scheduler, alarm, SNS topic, rollback Lambda, log group (retention, encryption), dashboard |
| `docs/results.md` | Canary pass rate, alarm test, rollback test, trace screenshot description |

#### AWS resources
**Assistant Lambda, versions and alias**
- **Console:** **Lambda → Create function** `qloop-assistant` (Python 3.12, role with `bedrock:InvokeModel` on the chosen models) → upload zip → **Configuration → Monitoring and operations tools → Active tracing → Enable** → **Versions → Publish new version** → **Aliases → Create alias** `live` → version 1 → **Configuration → Function URL → Create** with **Auth type** `AWS_IAM`.
- **CLI:**
  ```bash
  aws lambda create-function --function-name qloop-assistant --runtime python3.12 \
    --handler quality_loop.app.lambda_handler.handler --zip-file fileb://build/app.zip \
    --role arn:aws:iam::$ACCOUNT_ID:role/qloop-assistant-role --tracing-config Mode=Active --region ap-southeast-2
  aws lambda publish-version --function-name qloop-assistant --region ap-southeast-2
  aws lambda create-alias --function-name qloop-assistant --name live --function-version 1 --region ap-southeast-2
  aws lambda create-function-url-config --function-name qloop-assistant --qualifier live --auth-type AWS_IAM --region ap-southeast-2
  ```
  ADOT layer for custom stage spans: ARN and setup for `ap-southeast-2` are unverified, check current docs before implementing.

**Canary schedule, alarm and SNS** (same pattern as `.claude/plans/domain5-project1-eval-release-gate-harness.md` M11)
- **Console:** **EventBridge → Scheduler → Schedules → Create schedule** `qloop-canary-hourly` (rate 1 hour, target the canary Lambda). **SNS → Topics → Create topic** `qloop-alerts` + email subscription. **CloudWatch → Alarms → Create alarm** on `PassRate` (< 0.8, 2 periods) with actions: SNS topic **and** invoke the rollback Lambda through an EventBridge rule on the alarm state change (alarm actions cannot invoke Lambda directly; use the rule, check current docs for the event pattern, unverified).
- **CLI:**
  ```bash
  aws scheduler create-schedule --name qloop-canary-hourly --schedule-expression "rate(1 hour)" \
    --flexible-time-window Mode=OFF --target '{"Arn":"<canary-arn>","RoleArn":"<scheduler-role-arn>"}' --region ap-southeast-2
  aws sns create-topic --name qloop-alerts --region ap-southeast-2
  aws cloudwatch put-metric-alarm --alarm-name qloop-canary-passrate --namespace QualityLoop --metric-name PassRate \
    --statistic Average --period 3600 --evaluation-periods 2 --threshold 0.8 --comparison-operator LessThanThreshold \
    --alarm-actions <sns-topic-arn> --region ap-southeast-2
  aws events put-rule --name qloop-alarm-to-rollback --event-pattern file://alarm-pattern.json --region ap-southeast-2
  aws events put-targets --rule qloop-alarm-to-rollback --targets 'Id=1,Arn=<rollback-lambda-arn>' --region ap-southeast-2
  ```
  The rule needs a Lambda resource permission (`aws lambda add-permission`). Verify flags with help.

**Log group**
- **Console:** **CloudWatch → Logs → Log groups → Create log group** `/qloop/app` → **Retention** 7 days → KMS key if used.
- **CLI:** `aws logs create-log-group --log-group-name /qloop/app` then `aws logs put-retention-policy --log-group-name /qloop/app --retention-in-days 7`.

#### Implementation checklist
1. Deploy v1 behind alias `live`. Send one request; confirm a trace with stage spans carrying `prompt_version`.
2. Add the canary and confirm metrics appear.
3. **Test failure:** deploy a deliberately degraded version (switch to a weaker model or enable `FAULT_BAD_CHUNK=1`) with the gate bypassed for the test. Confirm the alarm fires, the alias returns to the previous version, and the diagnose output names the stage.
4. Codify infra in CDK.
5. Decision log: threshold values, why EventBridge rule rather than a direct alarm action for the Lambda.

**Checkpoint:** Why must the canary failure carry request and trace IDs? Why does the rollback touch only the alias?

---

### Milestone 6 — Feedback and failures back into the golden set
**Exam skills:** 5.1.3, 5.1.5, 5.1.4
**Source milestones:** P1 M9 (Feedback capture and the review queue)
**AWS cost:** cents

#### Why this matters — a concrete scenario
A dispatcher marks an answer wrong on Tuesday morning. If nothing turns that into a test, the next prompt change can reintroduce the same fault and the gate passes. The guide's definition of done: a user complaint becomes a new golden case **within a day**. Two inputs feed the golden set here: user feedback and cases that failed the gate or the canary. Both go through a reviewer, never straight in.

#### How it works
```
thumbs-down ─► feedback API (DynamoDB: answer_id, request_id, prompt_version, question hash, reason)
daily EventBridge schedule ─► sampler Lambda ─► review/queue.jsonl in S3  (question, answer, passages, reason; question text only if retention allows)
gate/canary failure ─► promote_failure.py ─► review/candidates.jsonl
reviewer (you): for each item write {"should_be": "...", "layer": "retrieve", "keep": true|false}
promote.py: kept items → golden/cases.jsonl (schema check, new id, provenance field: "feedback"|"gate"|"canary", date)
next gate run includes the new case; baseline is regenerated only by an explicit commit
```
Store the request ID and prompt version with the feedback so the case can be traced and rebuilt. Do not store more personal data than needed.

#### What changes
| File | What changes |
|---|---|
| `src/quality_loop/feedback_app.py`, `sampler.py`, `promote.py` | Copied from P1, `request_id` and `prompt_version` fields added |
| `src/quality_loop/promote_failure.py` | Writes candidates (M4) |
| `infra/` | DynamoDB table, feedback Lambda, daily schedule, sampler Lambda |
| `golden/cases.jsonl` | Gains `provenance` and `added_on` fields |

#### AWS resources
**DynamoDB table and feedback Lambda** follow `.claude/plans/domain5-project1-eval-release-gate-harness.md` M9 exactly. Names here: `qloop-feedback`, `qloop-feedback-fn`.
- **Console:** **DynamoDB → Tables → Create table** `qloop-feedback` (partition `answer_id` String, sort `created_at` String, on-demand). **Lambda → Create function** `qloop-feedback-fn` (Python 3.12; `dynamodb:PutItem`, `dynamodb:Query` on the table only) with a Function URL, auth type `AWS_IAM`.
- **CLI:**
  ```bash
  aws dynamodb create-table --table-name qloop-feedback \
    --attribute-definitions AttributeName=answer_id,AttributeType=S AttributeName=created_at,AttributeType=S \
    --key-schema AttributeName=answer_id,KeyType=HASH AttributeName=created_at,KeyType=RANGE \
    --billing-mode PAY_PER_REQUEST --region ap-southeast-2
  aws lambda create-function --function-name qloop-feedback-fn --runtime python3.12 \
    --handler quality_loop.feedback_app.handler --zip-file fileb://build/feedback.zip \
    --role arn:aws:iam::$ACCOUNT_ID:role/qloop-feedback-role --region ap-southeast-2
  ```

**Daily sampler schedule**
- **Console:** **EventBridge → Scheduler → Create schedule** `qloop-sampler-daily` (cron or rate 1 day, target the sampler Lambda).
- **CLI:** `aws scheduler create-schedule --name qloop-sampler-daily --schedule-expression "rate(1 day)" --flexible-time-window Mode=OFF --target '{"Arn":"<sampler-arn>","RoleArn":"<scheduler-role-arn>"}'`

#### Implementation checklist
1. Deploy the feedback path. Post a thumbs-down with a `request_id` from a real answer.
2. Run the sampler by hand and confirm the item reaches the review file.
3. Review and promote it; confirm `validate` passes and the case has provenance.
4. Run the gate; confirm the new case is in the run.
5. Time the whole path from the thumbs-down to a case in the golden set, and write the number down (target: within a day).
6. Decision log: why a reviewer sits between feedback and the golden set.

**Checkpoint:** Why not add every thumbs-down to the golden set automatically?

---

### Milestone 7 — The three drills
**Exam skills:** 5.1.4, 5.1.8, 5.1.9, 5.2.1, 5.2.2, 5.2.3, 5.2.4, 5.2.5
**AWS cost:** low dollars (one full gate run per drill, a few canary cycles)

#### Why this matters — a concrete scenario
The loop is only credible if it works on a change you did not tune it for. The guide defines done as three outcomes. Each drill uses a fault you did not just build the diagnosis for, chosen by script so you do not know which it is.

#### How it works
```
Drill 1 — gate with a diagnosis attached
   scripts/drill.py picks a bad change (weakened prompt, 40-char chunks, a template variable bug) and hides which
   push it through CodeBuild
   expect: Stage A or the gate stops it, the report names layer + cause, candidate cases appear in the review file
Drill 2 — bad deployment caught by the canary and traced to a stage
   deploy a degraded version bypassing the gate (test flag), wait for canary cycles
   expect: alarm, alias rolls back, diagnose names the stage from X-Ray + Logs Insights (not just "PassRate low")
Drill 3 — complaint becomes a golden case within a day
   post a thumbs-down on a real answer, run the sampler, review, promote, run the gate
   expect: new golden case with provenance, present in the next gate run, time recorded
for each drill: symptom | stage that caught it | evidence | cause | fix | what the loop missed (if anything)
add a 4th fault the loop cannot see → record the tool you would add
```

#### What changes
| File | What changes |
|---|---|
| `scripts/drill.py` | New. Hidden fault injection (reuses the P2 fault switches) |
| `docs/drill-report.md` | New. Three drills and the fourth gap |
| `runbook/symptom_to_cause.md` | Updated with what the drills showed |

#### AWS resources
None new. Drills use the resources from M4 to M6.

#### Implementation checklist
1. Run drill 1 three times with different hidden faults.
2. Run drill 2 once; confirm rollback and stage naming.
3. Run drill 3 and time it.
4. Inject a fourth fault the loop cannot see; write the missing tool.
5. Decision log: for each drill, which diagnostic separated two plausible causes.

**Checkpoint:** Which stage caught each fault at the lowest cost? What would you move earlier?

---

### Milestone 8 — Cleanup and teardown
**Exam skills:** 5.1.8
**AWS cost:** stops the meter

#### Why this matters — a concrete scenario
This capstone leaves recurring things running: an hourly canary, a daily sampler, a Function URL, a CodeBuild project, log groups, and an alarm that can roll back a deployment. Forgetting the canary is the guide's named quiet money leak. A rollback rule left active can also change an alias unexpectedly the next time you deploy a test version.

#### How it works
```
order matters:
  1. stop writers:     disable EventBridge schedules (canary, sampler) and the alarm-to-rollback rule
  2. delete consumers: alarms, SNS topic, canary/sampler/rollback/feedback Lambdas, CodeBuild project
  3. delete app:       assistant Lambda (aliases and versions), Function URL
  4. delete data:      DynamoDB table, empty then delete S3 bucket, log groups
  5. delete IAM:       roles and policies created here
  6. verify:           tag-based resource listing and the next day's Billing view
```

#### What changes
| File | What changes |
|---|---|
| `docs/decision-log.md`, `docs/design-note.md`, `docs/drill-report.md` | Final, kept |
| AWS | Everything removed |

#### AWS resources
- **Schedules and rule.** Console: **EventBridge → Scheduler → Schedules → Delete**; **EventBridge → Rules → qloop-alarm-to-rollback → Delete**. CLI: `aws scheduler delete-schedule --name qloop-canary-hourly`, `aws scheduler delete-schedule --name qloop-sampler-daily`, `aws events remove-targets --rule qloop-alarm-to-rollback --ids 1` then `aws events delete-rule --name qloop-alarm-to-rollback`.
- **Alarm, SNS, dashboard.** CLI: `aws cloudwatch delete-alarms --alarm-names qloop-canary-passrate`, `aws sns delete-topic --topic-arn <arn>`, `aws cloudwatch delete-dashboards --dashboard-names qloop`.
- **Lambdas and Function URLs.** Console: **Lambda → Functions → select → Actions → Delete**. CLI: `aws lambda delete-function --function-name qloop-assistant` (and each other function).
- **CodeBuild.** CLI: `aws codebuild delete-project --name qloop-release`.
- **DynamoDB and S3.** CLI: `aws dynamodb delete-table --table-name qloop-feedback`; `aws s3 rm s3://qloop-$ACCOUNT_ID --recursive` then `aws s3api delete-bucket --bucket qloop-$ACCOUNT_ID` (versioned buckets need all versions removed).
- **Log groups.** CLI: `aws logs delete-log-group --log-group-name /qloop/app` and each `/aws/lambda/qloop-*`.
- **IAM.** Detach policies, then `aws iam delete-role --role-name <name>` for each `qloop-*` role.
- **Stack.** `cdk destroy --all` covers what CDK created; delete console-created resources by hand.
- **Verify.** `aws resourcegroupstaggingapi get-resources --tag-filters Key=project,Values=qloop` (requires tagging at creation).

#### Implementation checklist
1. Run the order above. Do step 1 first.
2. Verify nothing remains, including schedules and event rules.
3. Check Cost Explorer the next day.
4. Keep the design note, decision log and drill report. Exam scenarios resemble a design note more than a deployed system.
5. Never commit `.env`, API keys, or account IDs.

---

## Definition of done

The guide's three outcomes, then the seam checks.

**The guide's definition**
- [ ] A deliberately bad change is stopped by the gate with a diagnosis attached (the report names a layer and cause, not only the score drop).
- [ ] A bad deployment is caught by the canary and traced to a stage (the diagnose output names `validate`, `render`, `retrieve`, `converse` or `parse` from X-Ray and Logs Insights).
- [ ] A user complaint becomes a new golden case within a day (the recorded time from thumbs-down to golden case).

**Seams (this plan)**
- [ ] Every copied module's original tests pass in the new folder before any edit.
- [ ] The prompt version, case id and request/trace id appear identically in the runner results, the logs, the spans, the canary failure line and the report.
- [ ] Stage A fails a template bug with zero model calls, and the order of stages is cheapest first.
- [ ] A missing scorecard, a scorer error or a diagnose error exits non-zero; the gate verdict is never changed by diagnosis.
- [ ] A canary alarm moves the `live` alias back to the previous version without human action, and the next request logs the old version.
- [ ] Failing cases appear in the review file, not in the golden set, until reviewed.
- [ ] A fourth, invisible fault is recorded with the tool you would add.

**Habit and teardown**
- [ ] The decision log has one entry per milestone, each naming the evidence that ruled out an alternative.
- [ ] M8 teardown completed; no schedules, rules, alarms, Function URLs, log groups or CodeBuild projects remain.

---

## Cost, Region, and account notes

- **Use a sandbox account** and delete or empty it at the end. Set the Budgets alert first (M1).
- **Judging is the cost trap.** Judge a sample while iterating; the full golden set only on the release gate. The pipeline order (cheap checks first) is also a cost control. The canary judges 3 cases per run.
- **A scheduled canary left running** is the guide's named quiet leak. The M8 order starts with it.
- **Evaluation jobs** (if you keep P1 M5 in the loop) bill model and judge calls plus storage. Optional here.
- **X-Ray and CloudWatch Logs** bill by volume. Sample traces beyond the lab and keep retention short. Logs hold sizes, hashes and versions by default, never prompt text.
- **Function URL with IAM auth** is not public. Do not switch it to `NONE` for convenience.
- **Region:** Region availability for models, X-Ray, Scheduler features and CodeBuild is unverified for `ap-southeast-2`; confirm in M1 and keep all resources in one Region.
- **Expected spend:** the guide gives no capstone figure. Planning estimate, not a measurement: a few dollars to low tens of dollars, driven by full gate runs and judge calls. Check current prices before you start.
- Never commit `.env`, API keys, or account IDs.

---

## Stretch ideas

Add a pairwise judge to the gate for prompt-versus-prompt comparisons. Add the P1 agent trajectory scorer (P1 M8) if the shipment assistant gains tools. Replace the alias flip with a weighted alias and a CodeDeploy canary for a gradual rollout (see `.claude/plans/domain5-project3-evaluation-gaps-lab.md` M4 for the mechanism and stop rule). Add alarms on schema failure rate by prompt version. Add a replay tool that takes a request ID from the logs and re-runs it with stored versions. Connect the drift metric to the monitoring stack from Domain 4.

---

## Concept docs I suggest we write as we go

- `quality_loop_overview.md` (before M1): the loop diagram, who owns each stage, what each one costs
- `seam_contract_ids.md` (before M1): case id, prompt version, trace id, layer tag
- `cheap_first_pipeline.md` (before M3): ordering checks by cost, fail-fast, fail-closed
- `gate_plus_diagnosis.md` (before M4): why the diagnosis explains but never decides
- `canary_to_stage_trace.md` (before M5): from an alarm to a named stage using X-Ray and Logs Insights
- `feedback_to_golden_set.md` (before M6): reviewer in the middle, provenance, time-to-golden

Reuse the concept docs from the source plans where they exist (`quality_gate_design.md`, `synthetic_canary_and_drift.md`, `bedrock_error_taxonomy.md`, `traces_vs_logs.md`).
