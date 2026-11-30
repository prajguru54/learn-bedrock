# Plan: Domain 5 / Project 2 — genai-troubleshooting-toolkit

**Status:** Draft. No code or AWS resources created. Awaiting approval of the Decisions table before M1.
**Study guide source:** Domain 5 study guide → "Project workshop 2: A GenAI troubleshooting toolkit" (Chapter 2, Task 5.2), plus the skill coverage map, "What the projects leave out" and "Suggested order and effort" in the closing project map.
**Build after:** Chapter 2 (Task 5.2, Troubleshoot GenAI Applications). Independent of Project 1 in code. The guide says Project 2 reuses Project 1's golden-set cases: copy a handful of cases into `data/cases.jsonl`, never import.
**Format reference:** `.claude/plans/domain3-project1-safety-gateway.md`, `.claude/plans/domain1-project3-prompt-governance-service.md`
**Sibling plans:** `.claude/plans/domain5-project1-eval-release-gate-harness.md`, `.claude/plans/domain5-project3-evaluation-gaps-lab.md`, `.claude/plans/domain5-capstone-quality-loop.md`
**Effort (study guide):** about 3 days. M1 to M8 run locally. M9 adds X-Ray and Logs Insights on AWS. M10 is the fault drill. If short on time the guide says to build up to the fault drill and read the rest.

---

## Decisions (proposed defaults — change any before M1)

| # | Question | Default |
|---|---|---|
| 1 | Region | `ap-southeast-2`. **M1 preflight** confirms the model, `CountTokens` (guide: some features are limited to certain models or Regions), Prompt Management, Knowledge Bases or your own embedding model, and X-Ray. Availability in `ap-southeast-2` is unverified, check current docs before implementing. |
| 2 | IaC | CDK (Python), only for the small AWS footprint (log group with retention, Lambda, IAM role, X-Ray). Console and CLI first. The guide's default is Terraform; CDK matches the other plans. |
| 3 | Python | 3.12. |
| 4 | Compute | **Local scripts plus a FastAPI reference app run locally** (guide default; free). M9 runs the same app on **Lambda** (zip, Mangum adapter) so X-Ray active tracing is a function setting. ECS Fargate with an ADOT collector sidecar is a stretch. App Runner is dropped (guide says it is closed to new customers; unverified, check current guidance). |
| 5 | Retriever | Own small retriever over about 12 runbook documents (Titan Text Embeddings V2, in-process index). **No standing vector store.** This makes the "mis-chunked document" fault easy to inject and inspect (you hold the chunks). The guide mentions Knowledge Base `retrieve`; the diagnostics module takes a `Retriever` interface so a Knowledge Base adapter can be added as a stretch. If you use a Knowledge Base, use S3 Vectors or a managed store, not OpenSearch Serverless, and delete it after M7. |
| 6 | Prompt store | **Versioned files in Git** (`prompts/<name>/v1.md`, `v2.md`) by default (the guide says files are enough for a lab). Bedrock Prompt Management is an optional adapter in M6, because it gives immutable pinned versions you can compare. Prompt Management API shapes are unverified, check current docs before implementing. |
| 7 | Output contract | JSON with fields `action`, `carrier`, `runbook_id`, `urgency`, `reasoning` (5 fields, `jsonschema`). Validated on every response. |
| 8 | Logging | Structured JSON, one line per stage, with `request_id`, `trace_id`, `prompt_version`, token counts. **Default logs contain sizes, IDs, versions and hashes, never prompt text.** Full text only behind `DEBUG_PROMPTS=1` and a short-retention log group (the guide's privacy rule). |
| 9 | Tracing | OpenTelemetry (ADOT) exporting to X-Ray (the guide lists the X-Ray SDK or ADOT). Exact ADOT/Lambda layer ARN and setup for `ap-southeast-2` are unverified, check current docs before implementing. |
| 10 | Throttle experiment | Small model, short prompt, request cap of 30, stop at first throttle. **Never try to hit a quota on a shared account** (guide warning). |
| 11 | Data | Synthetic only: about 12 runbook documents for 4 fake carriers, 10 fake carrier emails (some very long), 15 test cases. |
| 12 | Tests | Unit tests with fakes for validator maths, classifier mapping, schema checker, diff rules, chunker. The fault drill is the integration test. No infra tests. |
| 13 | Account | Sandbox account. AWS Budgets alert before any other work. |

---

## Problem statement

A logistics company runs a shipment-exceptions assistant. Dispatchers paste long carrier emails and ask what to do. It retrieves from a runbook knowledge base, calls a model with a versioned prompt template, and returns structured JSON that a downstream system reads. In one week the support channel reports four things: some answers ignore the end of long emails, a nightly import fails with "unexpected format", answers about one carrier cite the wrong runbook, and the assistant sometimes returns a generic apology. Each complaint has a different cause, and the team currently debugs by reading raw logs.

Requirements (from the guide):
1. A small reference assistant with a prompt template store, a retriever, a Converse call and a JSON response contract, simple enough that every part can be broken on purpose.
2. A request validator before every model call that estimates tokens, compares them to the model's context window and the output reserve, and reports the exact reason a request would fail or be truncated. A dynamic chunking path splits oversized input and summarizes or selects parts, and reports what was dropped.
3. An error classifier mapping Bedrock exceptions and stop reasons to a cause and an action (retry, shrink, fix a permission, fix a request, report). Records request ID, model ID, Region and token counts for every failure.
4. A prompt testing tool that runs two template versions over a fixed case set, diffs outputs, and reports which cases got better, worse, or flipped, with a decision.
5. A retrieval diagnostic showing what was retrieved, scores, whether the expected passage exists in the index, how it was chunked, and whether query and document embeddings are made the same way.
6. A template and schema checker that renders every template with edge-case variables, validates model JSON against a schema, and counts format failures per template version.
7. A trace pipeline recording each stage (render, retrieval, model call, parse) as spans with prompt version and token counts, so one request can be followed in X-Ray and CloudWatch Logs.
8. A fault drill: five injected faults (oversized input, a wrong parameter, a weak prompt edit, a mis-chunked document, a template variable bug) found with the toolkit alone, each with a written root cause and fix.
9. Each tool's output names a **cause**, not just a symptom.

How the exam phrases it: "users report that responses cut off" (stopReason `max_tokens`), "intermittently returns a ValidationException" (request validation, token overflow), "a recent prompt change reduced quality" (versioned prompt test), "answers from the wrong document" (retrieval diagnostics), "trace a prompt through the pipeline" (X-Ray spans). Find the layer first, then the cause. The best answer names the cheapest diagnostic that separates the possible causes.

---

## Exam skills practiced

| Skill | Description | Where practiced |
|---|---|---|
| 5.2.1 | Content handling: context overflow diagnostics, dynamic chunking, truncation analysis | M2, M3, M10 (oversized input fault) |
| 5.2.2 | Integration issues: error logging, request validation, response analysis | M2, M4, M10 (wrong parameter fault) |
| 5.2.3 | Prompt problems: prompt testing, version comparison, systematic refinement | M5, M10 (weak prompt edit) |
| 5.2.4 | Retrieval problems: relevance analysis, embedding and chunking diagnostics, search performance | M6, M10 (mis-chunked document). Measurement side is Project 1 M7 |
| 5.2.5 | Prompt maintenance: template tests, log diagnosis, X-Ray prompt observability, schema validation | M7, M8, M10 (template variable bug) |

Not built (read, or stretch): real embedding drift over weeks (simulated in M6 and discussed in `.claude/plans/domain5-project3-evaluation-gaps-lab.md`), continuous quality gating (Project 1: `.claude/plans/domain5-project1-eval-release-gate-harness.md`).

---

## Architecture

```
 request ──► [1] validator + token estimator ──too large──► [1b] dynamic chunker (select / summarize, report dropped)
                    │ ok
                    ▼
             [2] template render (versioned, prompt_version in context)
                    ▼
             [3] retriever (own index)  ── scores, chunk ids
                    ▼
             [4] Converse  (classifier wraps ClientError, checks stopReason, usage)
                    ▼
             [5] parser + schema validator  ── failure counter by prompt_version
                    ▼
                 response

 every stage emits: JSON log line + OTel span (same trace_id, prompt_version, token counts)
                    └──► CloudWatch Logs (retention short, encrypted)  and  X-Ray

 triage tree encoded in the CLI (toolkit diagnose <request_id>):
   Error returned?            yes ─► error classifier
   no, output malformed?      yes ─► schema + template checks
   no, wrong or missing facts?
        retrieved passage wrong        ─► retrieval diagnostic
        passage right, answer wrong    ─► prompt version diff
        end of input ignored           ─► context overflow diagnostic
```

The validator sits first because it is the cheapest place to catch a problem: it knows the input size before any money is spent. The parser sits last so a format failure is counted, not discovered downstream. Trade-off: spans and structured logs add small latency and storage cost, and full prompt text in logs raises a privacy concern, hence Decision 8.

---

## Repo layout (follows AGENTS.md)

```
genai-troubleshooting-toolkit/
├── pyproject.toml / uv.lock / .python-version / .venv/
├── src/tkit/
│   ├── app/                 ← reference assistant: main.py (FastAPI), pipeline.py, retriever.py, templates.py, faults.py (env switches)
│   ├── bedrock_client.py    ← small Converse wrapper + botocore retry config (written here)
│   ├── validator.py         ← token estimate, window/reserve check, largest-contributor report
│   ├── chunker.py           ← structural split, select/summarize, dropped-parts report
│   ├── classifier.py        ← ClientError + stopReason → {cause, action}
│   ├── logging_json.py      ← structured logs, hashing, debug gate
│   ├── prompt_diff.py       ← run two versions over cases → better/worse/same/flipped
│   ├── retrieval_diag.py    ← retrieved chunks+scores, expected-in-index, chunking view, embedding check
│   ├── template_check.py    ← edge-case rendering, unrendered placeholder detection
│   ├── schema_check.py      ← jsonschema validation, per-version failure counters
│   ├── tracing.py           ← OTel setup, span helper per stage
│   ├── diagnose.py          ← triage tree, calls the tools above
│   └── cli.py               ← diagnose | validate | classify | diff | retrieval | templates | drill
├── prompts/exceptions/      ← v1.md, v2.md, v3_weak.md
├── schemas/response.schema.json
├── data/docs/               ← ~12 synthetic runbooks; data/emails/ (10, 2 very long); data/cases.jsonl (15)
├── samples/errors/          ← saved real error samples for the classifier
├── runbook/                 ← symptom-to-cause table (markdown), each tool's output links to a row
├── tests/
├── infra/                   ← CDK (Python): log group, Lambda, role, X-Ray
├── docs/                    ← design-note.md, drill-report.md, decision-log.md
└── README.md
```

---

## Tech stack

| Piece | Choice | Why |
|---|---|---|
| Context diagnostics | `CountTokens` where the model supports it (unverified for your model/Region), a characters-based fallback, `usage` and `stopReason` from each Converse response | The estimate catches overflow before the call; `stopReason` tells you if output was cut off |
| Integration diagnostics | boto3 `ClientError` parsing, `ResponseMetadata.RequestId`, JSON logs to CloudWatch Logs | Error code + request ID + token counts separate throttle, quota, permission and validation faults |
| Prompt testing | Versioned prompt files, diff runner over a case set | Reproducible comparisons; Prompt Management is optional |
| Retrieval diagnostics | Own retriever (chunks, scores) | You can see exactly what was embedded and how |
| Schema validation | `jsonschema` on every output, failure counter per template version | Cheap, deterministic, catches silent format drift |
| Observability | OpenTelemetry/ADOT → X-Ray, Logs Insights queries | Spans show where time and failures sit; Logs Insights answers "which version fails most" |
| Runbook | Markdown table in the repo | Keeps the method repeatable for the next person |

---

## Milestones

### Milestone 1 — Design note, budget guard, preflight, and the reference app with fault switches
**Exam skills:** 5.2.2, 5.2.5
**AWS cost:** cents

#### Why this matters — a concrete scenario
The team debugs by reading raw logs. If the first thing you build is a diagnostic tool, you have nothing to diagnose. If the reference app is large, you spend the week understanding it instead of the failures. Build the smallest pipeline that returns valid JSON, make every stage able to break on purpose, and make every stage log one line with the same request ID.

#### How it works
```
pipeline(request):  validate ─► render(template vN) ─► retrieve ─► converse ─► parse+schema ─► response
faults.py reads env switches, each changes exactly one thing:
  FAULT_OVERSIZE=1       pads the user input beyond the context budget
  FAULT_BAD_PARAM=1      sends a wrong inferenceConfig value (e.g. maxTokens too high for the model)
  FAULT_WEAK_PROMPT=1    uses prompts/exceptions/v3_weak.md (drops the "cite runbook id" rule)
  FAULT_BAD_CHUNK=1      rebuilds the index with 40-char chunks
  FAULT_TEMPLATE_BUG=1   renders a template with a misspelled variable name
log line per stage: {"ts","request_id","trace_id","stage","prompt_version","tokens_in","ms","outcome"}
```
Do not look at which switch is on when you do the drill (M10). Keep the app small enough to read in one sitting (guide).

#### What changes
| File | What changes |
|---|---|
| `docs/design-note.md` | New. Layers, triage tree, what is logged by default, retention |
| `scripts/preflight.py` | New. Feature availability check |
| `src/tkit/app/` | New. FastAPI app, pipeline, retriever over `data/docs/`, fault switches |
| `src/tkit/bedrock_client.py`, `logging_json.py` | New |
| `prompts/exceptions/v1.md`, `schemas/response.schema.json` | New |
| `pyproject.toml` | New. `uv init`, pin 3.12, `uv add boto3 fastapi uvicorn jsonschema pydantic mangum opentelemetry-sdk` (confirm packages for ADOT in M8), dev `pytest` |

#### AWS resources
**AWS Budgets alert**
- **Console:** **Services → Billing and Cost Management → Budgets → Create budget → Customize (advanced) → Cost budget → Budget name** `tkit-sandbox` → **Monthly** → **Budgeted amount** 15 USD → **Alert threshold** 80% → **Email recipients** → **Create budget**.
- **CLI:** `aws budgets create-budget --account-id $ACCOUNT_ID --budget file://budget.json --notifications-with-subscribers file://notifications.json` (JSON shapes: verify with `aws budgets create-budget help`).

**Preflight**
- **Console:** **Bedrock → Model catalog** (confirm the model and an embedding model in your Region). **Bedrock → Prompt management** (see if it is offered). **X-Ray / CloudWatch → Traces** (see if the page loads).
- **CLI:**
  ```bash
  aws bedrock list-foundation-models --region ap-southeast-2 --by-output-modality TEXT \
    --query 'modelSummaries[].[modelId,modelName]' --output table
  aws bedrock-runtime count-tokens help        # confirm the subcommand exists in your CLI; model support is unverified
  aws bedrock-agent list-prompts --region ap-southeast-2 --max-results 1    # confirm with help
  ```

#### Implementation checklist
1. `uv init genai-troubleshooting-toolkit`, pin 3.12, add dependencies. Create the Budgets alert.
2. Run preflight; record results and fallbacks (for example "CountTokens not available for this model, use the chars/4 fallback and the previous response `usage`") in the design note.
3. Write the 12 runbooks, 10 emails (2 very long, 8000+ words if the model window allows), 15 test cases. Copy a few cases from Project 1's golden set if you have one (copy only).
4. Build the pipeline, the five fault switches (all off) and the JSON logger.
5. Run one request; confirm valid JSON and one log line per stage with the same request ID.

**Checkpoint:** Why log sizes, IDs, versions and hashes rather than prompt text by default?

---

### Milestone 2 — Request validator and context overflow diagnostic
**Exam skills:** 5.2.1, 5.2.2
**AWS cost:** cents

#### Why this matters — a concrete scenario
A dispatcher pastes a 40-page carrier email. The request fails with a validation error about input length at 2 a.m., and the on-call engineer retries four times because "it might be throttling". A retry on a deterministic validation error never helps. Knowing the token count before the call, and which part of the prompt is the largest, tells you in one line: "retrieved context is 71% of the window; the user email is 24%".

#### How it works
```
estimate_tokens(parts): system, history, retrieved_context, user_input
   CountTokens (if supported) → exact;  else chars/4 fallback flagged "estimate"
window = lookup per model (read from docs/model card, do not guess; stored in config with the date)
budget = window - output_reserve (max_tokens)
if total > budget:  reject with {"reason":"context_overflow","largest":"user_input","tokens":{...},"over_by":N}
after the call: stopReason == "max_tokens" → flag truncated_output=true in the log and the response
                usage.inputTokens compared with the estimate (log the delta)
```
The validator never calls the model on a request that cannot fit.

#### What changes
| File | What changes |
|---|---|
| `src/tkit/validator.py` | New |
| `src/tkit/app/pipeline.py` | Calls the validator first; reads `stopReason` after Converse |
| `config/models.yaml` | New. Context windows and output limits per model, with the date checked |
| `tests/test_validator.py` | New. Boundary cases, largest-contributor picks |

#### AWS resources
No new resources. Check the token counting call by hand.
- **Console:** no console path for `CountTokens`; use **Bedrock → Playgrounds → Chat** and compare the token usage the playground shows to your estimate.
- **CLI:** `aws bedrock-runtime count-tokens --model-id <id> --input file://input.json --region ap-southeast-2` (exact input shape is unverified, run `aws bedrock-runtime count-tokens help`).

#### Implementation checklist
1. Look up the context window and max output tokens of your model from the current docs; write them and the date in `config/models.yaml`.
2. Write the validator and unit tests.
3. Enable `FAULT_OVERSIZE=1`; confirm rejection with a precise explanation and no model call (check the log has no `converse` stage).
4. Force `maxTokens` to 20; confirm `stopReason=max_tokens` is flagged as truncated.
5. Log the estimate versus the real `usage` for 10 requests; note the error of the fallback.

**Checkpoint:** Why is retrying a validation error wrong? What is the first thing you look at when a response ends mid-sentence?

---

### Milestone 3 — Dynamic chunking and the truncation report
**Exam skills:** 5.2.1
**AWS cost:** cents (a small summarizing model for oversized input)

#### Why this matters — a concrete scenario
The first complaint: "answers ignore the end of long emails." The decision on the oversized email is not "drop the end" and not "use a bigger model" (it delays the problem and raises cost, as the guide's practice question says). It is to split by structure, keep the parts that matter, summarize or drop the rest, and **tell the caller what was dropped**.

#### How it works
```
oversized user_input
   split by structure: headers, paragraphs, quoted reply chains (">")
   strategy A select: score parts (keyword overlap with the question, recency) → keep top parts within budget
   strategy B summarize: map-reduce with a small model: summarize each part, then combine
   output: {"text": ..., "kept":[part ids], "dropped":[{"id","chars","reason"}], "strategy":"select"}
the final answer log line carries dropped=[...]; the response includes "input_truncated": true
test: the instruction at the END of the long email ("deliver to dock 9, not dock 4") must now influence the answer
```
Trade-off: selecting is cheap and may miss a detail; summarizing costs an extra model call per part and may blur one.

#### What changes
| File | What changes |
|---|---|
| `src/tkit/chunker.py` | New. Structural split, select, summarize, report |
| `src/tkit/app/pipeline.py` | If validator says overflow and chunking is enabled, chunk then re-validate |
| `tests/test_chunker.py` | New. Report lists exactly the dropped parts |

#### AWS resources
No new resources. Summarization uses Bedrock Converse with a small model; confirm the model ID via preflight.

#### Implementation checklist
1. Write the splitter and the select strategy first (no model call).
2. Add the summarize strategy; compare cost and result against select on the two long emails.
3. Run the long-email case with `FAULT_OVERSIZE=1`; confirm success and a dropped-parts report.
4. Confirm the end-of-email instruction is used by the answer.

**Checkpoint:** When do you prefer select over summarize? What must the user be told?

---

### Milestone 4 — Error classifier and response analysis
**Exam skills:** 5.2.2
**AWS cost:** low (a short, capped throttle experiment; read Decision 10 first)

#### Why this matters — a concrete scenario
A nightly import fails with "unexpected format" and the support channel also sees "generic apology" answers. Both are integration-layer issues, but the cause and fix are different: one is a response-shape problem, the other may be a guardrail or content-filter stop, or an empty body. Without a classifier, every failure becomes "Bedrock is flaky".

#### How it works
```
call_model(...) wrapped:
  try converse
  except ClientError e:
      code = e.response["Error"]["Code"], req_id = e.response["ResponseMetadata"]["RequestId"]
      classify:
        ValidationException     → cause "bad request or too many tokens"   action "fix/shrink; do NOT retry"
        AccessDeniedException   → cause "missing permission or model access" action "fix IAM / model access"
        ThrottlingException     → cause "rate limit"                         action "retry with backoff + jitter"
        ModelNotReadyException / ServiceUnavailableException → "transient" action "retry"
        ModelTimeoutException   → "slow model" action "retry once, reduce output"
        others → "unclassified" action "report with request id"
  on success, response analysis:
      empty content?                         → cause "empty body"
      stopReason: end_turn / max_tokens / stop_sequence / guardrail_intervened / content_filtered / tool_use
      (exact stopReason value names unverified, read them from the current Converse docs)
log for every failure: request_id, model_id, region, tokens_in estimate, error code, cause, action
```
Exception names and the retry guidance above are the expected set; confirm the exact exception list in the current Bedrock Runtime docs before implementing.

#### What changes
| File | What changes |
|---|---|
| `src/tkit/classifier.py` | New. Mapping table and response analysis |
| `samples/errors/` | New. One saved sample per class, with the real error JSON |
| `tests/test_classifier.py` | New. Each saved sample maps to its class |
| `runbook/symptom_to_cause.md` | New. First rows |

#### AWS resources
**Produce real errors on purpose**
- **Validation error:** send `maxTokens` above the model limit, or an invalid message shape.
- **Access denied:** use a role without `bedrock:InvokeModel`.
  - **Console:** **IAM → Roles → (a test role) → Add permissions → Create inline policy** with an explicit `Deny` on `bedrock:InvokeModel`; assume it from the CLI.
  - **CLI:**
    ```bash
    aws iam create-role --role-name tkit-denied --assume-role-policy-document file://trust.json
    aws iam put-role-policy --role-name tkit-denied --policy-name deny-bedrock --policy-document file://deny.json
    aws sts assume-role --role-arn arn:aws:iam::$ACCOUNT_ID:role/tkit-denied --role-session-name denied
    ```
    Use the returned temporary credentials in a shell to run the failing call.
- **Throttle:** loop a small model with a short prompt, concurrency 8, cap 30 requests, stop on the first throttle. Do not run this on a shared account (Decision 10).

#### Implementation checklist
1. Write the classifier and response analysis.
2. Produce and save one real sample each for validation, access denied and throttling.
3. Add a table of test cases (saved samples) and assert each maps correctly.
4. Confirm every failure log line has request ID, model ID, Region and token counts.
5. Delete the `tkit-denied` role afterwards.

**Checkpoint:** Which of the three errors should be retried, and why not the other two?

---

### Milestone 5 — Prompt regression tester
**Exam skills:** 5.2.3, 5.1.4
**AWS cost:** low (15 cases × 2 versions × 1 small model)

#### Why this matters — a concrete scenario
Answers about one carrier started citing the wrong runbook after somebody "tightened" the prompt. Re-reading the prompt does not tell you which cases changed. A diff runner that pins both versions, runs the same 15 cases, and prints better, worse, same or flipped per case turns an argument into a list.

#### How it works
```
diff v1 v2 --cases data/cases.jsonl
  for each case: run v1 and v2 at temperature 0 with pinned model id, record output JSON
  compare per case on: schema valid, runbook_id equals expected, action equals expected, urgency
  classify:  better (fail→pass) | worse (pass→fail) | same | flipped (pass on one field, fail on another)
  print table + summary {better:3, worse:6, same:5, flipped:1}
  decision rule (in config): worse > better  OR  any worse on a must_pass tag  →  REJECT v2
pin: the report stores model_id, prompt version hashes and case-set hash so the run can be reproduced
```
Temperature 0 reduces noise but does not remove it. Run each case twice and flag cases that disagree between runs as "unstable" instead of counting them as flips.

#### What changes
| File | What changes |
|---|---|
| `src/tkit/prompt_diff.py` | New |
| `prompts/exceptions/v2.md`, `v3_weak.md` | New. v2 is an improvement attempt; v3 deliberately drops the citation rule |
| `tests/test_prompt_diff.py` | New. Classification logic with canned outputs |
| `runbook/symptom_to_cause.md` | Add "quality dropped after a prompt change" |

#### AWS resources (optional adapter)
**Bedrock Prompt Management** (optional; versioning is by file by default)
- **Console:** **Bedrock → Prompt management → Create prompt → Prompt name** `tkit-exceptions` → write the template with variables in `{{double braces}}` → **Create version**.
- **CLI:**
  ```bash
  aws bedrock-agent create-prompt --name tkit-exceptions --region ap-southeast-2 \
    --variants file://variants.json
  aws bedrock-agent create-prompt-version --prompt-identifier <prompt-id> --region ap-southeast-2
  ```
  JSON shapes and the template syntax are unverified; run `aws bedrock-agent create-prompt help` and check current docs before implementing. Pin an explicit version number in the tester, never the draft.

#### Implementation checklist
1. Write v2 and v3_weak; run `diff v1 v2` and `diff v1 v3_weak`.
2. Confirm the weak version is reported **worse** on named cases and rejected.
3. Add the unstable-case flag.
4. Record the decision rule in the design note.
5. (Optional) mirror v1 and v2 into Prompt Management and run the diff against pinned versions.

**Checkpoint:** Why pin versions explicitly? What does a "flipped" case tell you that a plain pass rate does not?

---

### Milestone 6 — Retrieval diagnostics
**Exam skills:** 5.2.4
**AWS cost:** cents (embedding calls)

#### Why this matters — a concrete scenario
Answers about one carrier cite the wrong runbook. The causes are different and have different fixes: the right runbook was never indexed, it was indexed but chunked so the carrier name sits in a different chunk from the procedure, the query was embedded with a different model than the documents, or the index is stale. One report must separate them.

#### How it works
```
diagnose-retrieval "What do I do when CarrierX reports a customs hold?" --expect runbook_x_customs
  1. retrieved top-k: [{chunk_id, runbook_id, score, text[:80]}]
  2. expected in index?        search the chunk store for runbook_x_customs         → yes / NO (missing from index)
  3. expected chunked how?     chunk sizes, overlap, was the carrier name in the same chunk as the procedure?
  4. embedding consistency:    model id + dimension + normalization used at index time vs query time (stored in index metadata)
                               mismatch → cause "query/document embedding mismatch"
  5. rank of expected passage and its score gap to rank 1
  6. retrieval latency
  verdict: one of {missing_from_index, chunk_split_losing_context, embedding_mismatch, low_similarity, stale_index, ok}
remediation experiment: re-chunk at 400/800 chars with 50 overlap → rerun → show rank of expected passage moving
embedding drift simulation: re-embed the question set with a second embedding model and measure change in top-3 overlap
```
Real drift needs time and changing data; the simulation is the lab version (the guide's approach for this gap).

#### What changes
| File | What changes |
|---|---|
| `src/tkit/retrieval_diag.py` | New. The six checks and verdict |
| `src/tkit/app/retriever.py` | Stores index metadata: embedding model, dimension, chunk params, built-at |
| `tests/test_retrieval_diag.py` | New. Each verdict reproduced with a tiny synthetic index |
| `docs/results.md` | New. Chunk size vs rank table; embedding-swap overlap result |

#### AWS resources
No new resources if you use your own retriever. If you add a Knowledge Base adapter as a stretch:
- **Console:** **Bedrock → Knowledge bases → Create knowledge base with vector store**, S3 data source, a managed or S3 Vectors store (not OpenSearch Serverless). **Test** the retrieval from the console.
- **CLI:** `aws bedrock-agent-runtime retrieve --knowledge-base-id <kb-id> --retrieval-query text="..." --region ap-southeast-2` and `aws bedrock-agent list-ingestion-jobs --knowledge-base-id <kb-id> --data-source-id <ds-id>` (verify flags with help). Delete the KB and store after this milestone.

#### Implementation checklist
1. Build the diagnostic and the verdict function.
2. Enable `FAULT_BAD_CHUNK=1`; confirm the wrong-carrier answer is traced to a specific verdict.
3. Run the re-chunk remediation and show the rank improving.
4. Run the embedding-swap simulation; record which production signals would reveal this (falling click-through, rising "no answer" rate, retrieval score distribution shift).
5. Add rows to the runbook.

**Checkpoint:** What single piece of metadata at index time makes the embedding-mismatch check possible?

---

### Milestone 7 — Template tests and schema validation
**Exam skills:** 5.2.5
**AWS cost:** $0 for the checks, cents for model runs

#### Why this matters — a concrete scenario
A nightly import fails with "unexpected format". The model returned prose around the JSON because a template variable was misspelled and the model improvised, or a prompt edit removed the "return only JSON" line. Nothing threw an exception. Two cheap checks would have caught it: render the template with edge-case variables and fail on any leftover placeholder, and validate every model output against a schema and count failures per template version.

#### How it works
```
template_check:
  for variables in [normal, empty string, very long (10k chars), special chars ({{ }} " \ newline), missing variable]:
      rendered = render(template, variables)
      FAIL if rendered still contains "{{" or "{var}" patterns, or a required section is empty
schema_check (every response):
  parse JSON (strip code fences if documented) → validate against schemas/response.schema.json
  counters: format_failures{prompt_version, reason}  logged as EMF metric FormatFailure
  reasons: not_json, missing_field, wrong_type, extra_text_around_json
Logs Insights (M8): count of schema_fail by prompt_version over the last day
```

#### What changes
| File | What changes |
|---|---|
| `src/tkit/template_check.py`, `schema_check.py` | New |
| `src/tkit/app/pipeline.py` | Calls the schema check on every response; emits the failure counter |
| `tests/test_template_check.py`, `tests/test_schema_check.py` | New |
| `runbook/symptom_to_cause.md` | Add "nightly import fails with unexpected format" |

#### AWS resources
No new resources in this milestone. EMF metrics are written to CloudWatch Logs by the app; the Logs setup is in M8.

#### Implementation checklist
1. Write the template checker; enable `FAULT_TEMPLATE_BUG=1` and confirm the checker (not production) fails first.
2. Write the schema checker; make `v3_weak` drop the JSON-only line and confirm the counter rises for that version.
3. Run both checks in CI as `pytest` (a local pre-commit or build step is enough).

**Checkpoint:** Why count format failures per prompt version rather than in total?

---

### Milestone 8 — Prompt observability with traces and logs
**Exam skills:** 5.2.5, 5.2.2
**AWS cost:** low (X-Ray and CloudWatch Logs bill by volume; sample traces beyond the lab)

#### Why this matters — a concrete scenario
Support says "it was slow and wrong at 3 p.m." Logs show five separate lines. Without a shared trace ID you hand-match timestamps. With one trace you see: validate 4 ms, render 1 ms, retrieve 640 ms, converse 8.2 s, parse 2 ms, and the prompt version on every span. The slow stage is obvious, and a Logs Insights query tells you which prompt version fails most.

#### How it works
```
request ─► root span "assistant.request"  (attributes: request_id, prompt_version)
            ├─ span validate  (tokens_total, largest_part)
            ├─ span render    (template_id, prompt_version)
            ├─ span retrieve  (k, top_score, ms)
            ├─ span converse  (model_id, tokens_in, tokens_out, stop_reason)
            └─ span parse     (schema_valid)
exported through ADOT / OpenTelemetry to X-Ray;  same trace_id written to every JSON log line
default: no prompt text in spans or logs (sizes, hashes, versions); DEBUG_PROMPTS=1 adds text to a short-retention group
Logs Insights:
  filter stage="parse" and outcome="schema_fail" | stats count() by prompt_version
  filter stage="converse" | stats pct(ms, 95) by prompt_version
```

#### What changes
| File | What changes |
|---|---|
| `src/tkit/tracing.py` | New. OTel setup, span helper |
| `src/tkit/app/pipeline.py` | Wrap each stage in a span |
| `infra/` | Log group with short retention and encryption, Lambda with active tracing, IAM for X-Ray |
| `docs/queries.md` | New. Saved Logs Insights queries |

#### AWS resources
**Log group with retention**
- **Console:** **CloudWatch → Logs → Log groups → Create log group → Log group name** `/tkit/app` → **Retention setting** 7 days → **KMS key** (optional for the lab, required in a real project) → **Create**.
- **CLI:**
  ```bash
  aws logs create-log-group --log-group-name /tkit/app --region ap-southeast-2
  aws logs put-retention-policy --log-group-name /tkit/app --retention-in-days 7 --region ap-southeast-2
  ```

**Lambda with active tracing (running the same FastAPI app via Mangum)**
- **Console:** **Lambda → Create function** `tkit-app` (Python 3.12) → upload zip → **Configuration → Monitoring and operations tools → Edit → Active tracing → Enable**. Role needs `bedrock:InvokeModel` on the chosen models, and X-Ray write permissions (the managed policy `AWSXRayDaemonWriteAccess` or an equivalent minimal one).
- **CLI:**
  ```bash
  aws lambda create-function --function-name tkit-app --runtime python3.12 --handler tkit.app.lambda_handler.handler \
    --zip-file fileb://build/app.zip --role arn:aws:iam::$ACCOUNT_ID:role/tkit-app-role --region ap-southeast-2
  aws lambda update-function-configuration --function-name tkit-app --tracing-config Mode=Active --region ap-southeast-2
  ```
  Adding the ADOT instrumentation layer for custom spans: layer ARN and setup for `ap-southeast-2` are unverified, check current docs before implementing. Plain active tracing gives you the Lambda and SDK spans; custom stage spans need the OTel SDK and an exporter that X-Ray accepts.

**View the trace and query logs**
- **Console:** **CloudWatch → Application Signals / Traces** (or **X-Ray → Traces**; the console layout changes, find where traces live in your account) → search by `request_id` annotation. **CloudWatch → Logs Insights** → select `/tkit/app` → paste the query.
- **CLI:**
  ```bash
  aws xray get-trace-summaries --start-time <t1> --end-time <t2> --region ap-southeast-2
  aws logs start-query --log-group-name /tkit/app --start-time <epoch> --end-time <epoch> \
    --query-string 'filter stage="parse" | stats count() by prompt_version' --region ap-southeast-2
  aws logs get-query-results --query-id <id>
  ```

#### Implementation checklist
1. Create the log group (7-day retention).
2. Wire the OTel spans locally first and look at them with a console exporter.
3. Deploy to Lambda; turn on active tracing; send one request.
4. Confirm one trace shows five stage spans each with `prompt_version`.
5. Save the two Logs Insights queries in `docs/queries.md`.
6. Confirm no prompt text is in logs or spans with `DEBUG_PROMPTS` off.

**Checkpoint:** What are the privacy risks of full prompt text in spans and logs, and what is the default that avoids them?

---

### Milestone 9 — The triage CLI
**Exam skills:** 5.2.1, 5.2.2, 5.2.3, 5.2.4, 5.2.5
**AWS cost:** cents

#### Why this matters — a concrete scenario
The four support complaints arrive together. On a bad day you do not want to remember which tool answers which question. The triage tree from the guide, encoded in one command, asks the cheapest question first and prints a cause, not a symptom.

#### How it works
```
toolkit diagnose <request_id>
   load log lines for the request_id (local file or Logs Insights)
   Q1 error recorded?              yes → classifier output + runbook link
   Q2 schema failed?               yes → schema/template check output
   Q3 stopReason == max_tokens     yes → "truncated output", validator report
   Q4 retrieval top-1 != expected? (needs --expect) → retrieval diagnostic verdict
   Q5 passage right, answer wrong  → prompt diff against previous version on this case
   Q6 input_truncated flag         → dropped-parts report
   prints:  SYMPTOM → LAYER → EVIDENCE → CAUSE → NEXT ACTION  and the runbook row
```

#### What changes
| File | What changes |
|---|---|
| `src/tkit/diagnose.py`, `cli.py` | New |
| `runbook/symptom_to_cause.md` | Complete: one row per symptom with the tool and the fix |
| `tests/test_diagnose.py` | New. Canned log files route to the expected tool |

#### AWS resources
None new. Logs Insights is used if you read logs from CloudWatch (M8 queries).

#### Implementation checklist
1. Implement the tree against local log files.
2. Add the CloudWatch reader (`start_query` and `get_query_results` through boto3).
3. For each of the four support complaints, write the command you would run.
4. Make sure every tool's output names a cause, not just a symptom (requirement 9).

**Checkpoint:** Why start with "was an error returned?" rather than with the retrieval report?

---

### Milestone 10 — The fault drill
**Exam skills:** 5.2.1, 5.2.2, 5.2.3, 5.2.4, 5.2.5
**AWS cost:** low (about 30 model calls)

#### Why this matters — a concrete scenario
A toolkit you have never used on an unknown fault is a toolkit you are not sure works. The drill removes the author's advantage: you do not look at which switch is on. The written diagnosis is also your best exam preparation, because exam questions give a symptom and several plausible fixes and ask for the best one.

#### How it works
```
a teammate (or future you after a break, using a script that picks one switch at random and hides it):
   enable exactly one of: OVERSIZE, BAD_PARAM, WEAK_PROMPT, BAD_CHUNK, TEMPLATE_BUG
you: use only toolkit commands (diagnose, validate, classify, diff, retrieval, templates) to find it
write for each fault:  symptom | layer | evidence (tool output pasted) | root cause | fix
final test: inject a 6th fault the toolkit cannot see (for example a stale index after a document update,
            or a wrong system prompt in one environment) → record what tool you would add
```

#### What changes
| File | What changes |
|---|---|
| `scripts/drill.py` | New. Picks and hides a fault switch; reveals it on request |
| `docs/drill-report.md` | New. Five diagnoses plus the sixth fault and the missing tool |
| `runbook/symptom_to_cause.md` | Update with anything the drill showed was missing |

#### AWS resources
None new.

#### Implementation checklist
1. Run the drill five times (one per fault) without looking at the switch.
2. Write the five diagnoses with evidence from tool output.
3. Inject the sixth fault; record the gap and the tool you would build.
4. Update the runbook.
5. Ask: which diagnostic separated two plausible causes each time? Add it to the decision log (guide's exam tip).

**Checkpoint:** For each fault, what was the cheapest diagnostic that separated it from the others?

---

### Milestone 11 — Cleanup
1. Delete the Lambda, function URL or API, and the X-Ray sampling rules if you added any. **Console:** **Lambda → Functions → tkit-app → Actions → Delete**. **CLI:** `aws lambda delete-function --function-name tkit-app`.
2. Delete the log group `/tkit/app` (and any `/aws/lambda/tkit-*`). **CLI:** `aws logs delete-log-group --log-group-name /tkit/app`.
3. Delete the `tkit-denied` role and `tkit-app-role`. **CLI:** `aws iam delete-role-policy ...` then `aws iam delete-role --role-name tkit-denied`.
4. Delete any Knowledge Base and vector store created for the stretch adapter. `aws bedrock-agent delete-knowledge-base --knowledge-base-id <id>` (verify with help).
5. Delete any Prompt Management prompts. `aws bedrock-agent delete-prompt --prompt-identifier <id>` (verify with help).
6. `cdk destroy` if you codified anything.
7. Verify with `aws resourcegroupstaggingapi get-resources --tag-filters Key=project,Values=tkit` (tag at creation).

Keep `docs/drill-report.md`, `runbook/symptom_to_cause.md` and the decision log. Never commit `.env` or account IDs.

---

## Definition of done

From the guide:
- [ ] The validator rejects an oversized request without calling the model and names the largest contributor to the token count.
- [ ] A response that stops with `max_tokens` is flagged as truncated in the output and in the logs.
- [ ] The dynamic chunking path handles the long-email case and prints a list of omitted parts.
- [ ] The error classifier correctly labels a validation error, an access denied error and a throttling error produced on purpose, and each log line contains request ID, model ID, Region and token counts.
- [ ] The prompt tester reports the weakened template version as worse and lists the affected cases.
- [ ] The retrieval report shows retrieved chunks with scores and states whether the expected passage exists in the index.
- [ ] Schema validation runs on every response, and the format failure counter by template version is visible in a Logs Insights query.
- [ ] One request appears in X-Ray as a trace with a span for each stage, and each span carries the prompt version.
- [ ] The written drill report identifies all five injected faults with evidence taken from the toolkit.

Added by this plan:
- [ ] `toolkit diagnose <request_id>` returns SYMPTOM, LAYER, EVIDENCE, CAUSE and NEXT ACTION for each of the four support complaints.
- [ ] With `DEBUG_PROMPTS` off, a grep of the log group for a unique string from a test email finds nothing.
- [ ] The sixth fault (invisible to the toolkit) is recorded with the tool you would add.
- [ ] M11 completed; no log groups, Lambdas or vector stores remain.

---

## Cost, Region, and account notes

- Run everything in `ap-southeast-2` and confirm there that the model, `CountTokens`, Prompt Management and (if used) Knowledge Bases are available. Some are limited to certain models or Regions (guide).
- **Throttling and quota experiments are the cost and risk trap.** Looping against a model to trigger throttling burns tokens and can exhaust your account's quota for other work. Small model, short prompt, low request cap, stop at the first throttle. Never try to hit a quota on a shared account.
- **Logs can leak data.** Prompts may contain customer text. Log sizes, hashes and versions by default, set short retention, encrypt the log group. X-Ray and CloudWatch Logs bill by volume; sample traces beyond a lab.
- A vector store that bills while it exists (for example an OpenSearch Serverless collection) is the main cost risk if you add a Knowledge Base adapter. This plan avoids it by default.
- The guide's estimate for the whole build is a few dollars with a small model, short prompts and a handful of runs per milestone. Check current prices before starting.
- Never commit `.env`, API keys, or account IDs.

---

## Stretch ideas (from the guide)

Run the prompt tester inside the Project 1 gate so a prompt change is blocked on both quality and format (this is the capstone: `.claude/plans/domain5-capstone-quality-loop.md`). Add automatic alarms on the schema failure rate by prompt version. Add a replay tool that takes a request ID from the logs and re-runs it with the stored versions. Extend the traces to cover tool calls from an agent. Connect the toolkit to the monitoring stack from Domain 4.

---

## Concept docs I suggest we write as we go

- `context_window_budget.md` (before M2): input, output reserve, what `max_tokens` really limits, where the window number comes from
- `bedrock_error_taxonomy.md` (before M4): exception name → cause → action, with saved real samples
- `prompt_versioning_and_pinning.md` (before M5): why a reproducible run needs pinned versions and a case-set hash
- `retrieval_failure_modes.md` (before M6): missing, mis-chunked, mismatched embeddings, stale, low similarity
- `traces_vs_logs.md` (before M8): what each answers and what to keep out of both
