# Plan: Domain 3 / Capstone — governed-knowledge-assistant

**Status:** Draft. No code or AWS resources created. Awaiting approval of the Decisions table before M1.
**Study guide source:** Domain 3 study guide → "Project workshop 4: Choosing your projects and covering every skill" → "Optional capstone: one governed knowledge assistant" (plus the skill coverage map, "What the projects leave out" and "Suggested order and effort" just above it)
**Build after:** Domain 3 Projects 1, 2 and 3 are at least through their core milestones (P1 M1-M6, P2 M1-M8, P3 M1-M7). Their plans, whose milestone names this plan reuses:
- `.claude/plans/domain3-project1-safety-gateway.md` (P1, `genai-safety-gateway`)
- `.claude/plans/domain3-project2-private-pii-knowledge-assistant.md` (P2, `private-pii-rag`)
- `.claude/plans/domain3-project3-auditable-governed-assistant.md` (P3, `governed-assistant`)

**Format reference:** the three plans above, plus the Plan Writing Standards and Implementation Guidance Standards in `AGENTS.md`.
**Effort:** the guide gives no figure for the capstone. Planning estimate (not a measurement): about 2 to 3 weeks part-time, because every control is already understood from P1-P3 and the work is wiring them together. The slices are the stopping points. Stop after any milestone once it has taught you what you needed, and keep the ADRs.

---

## Decisions (proposed defaults — change any before M1)

| # | Question | Default |
|---|---|---|
| 1 | Region | `ap-southeast-2`. **M1 preflight** is the union of the three source preflights: Bedrock Guardrails, the chosen answer model and judge model, Knowledge Bases (managed or S3 Vectors), Prompt Management, model evaluation jobs, Comprehend PII (and `DetectToxicContent`), Macie, SageMaker AI model cards. One missing feature is resolved in M1 (see the source plan's decision), not discovered in M6. |
| 2 | IaC | CDK (Python). Console and CLI first in each slice so every field is seen once, then codified at the end of the slice. Same convention as P1-P3. |
| 3 | Python | 3.12 (Lambda runtime match). Lambda zip packages. |
| 4 | Compute | **Lambda zip in private subnets** (P2's choice, fewest endpoints). One `ask` Lambda composes the pre-filter, answer and post-validator as in-process modules, with per-layer timers and EMF metrics. P1's one-Lambda-per-layer split is dropped: the layers are code boundaries here, and one function means one VPC attachment and one role to audit. Record this as an ADR in M1. |
| 5 | Independence | New folder `governed-knowledge-assistant`. Modules are **copied** from P1, P2 and P3 into local code, never imported across project folders (AGENTS.md). The "copied from" column in the repo layout lists every copy. If a module is copied a third time, that is when to consider a shared package, and not before. |
| 6 | Data | **Synthetic only.** One corpus of about 15 fake internal HR and policy documents with fake names, `EMP-######` IDs, phones, emails, addresses, plus one poisoned document (hidden instruction) and fake card numbers from the standard test ranges (e.g. `4111 1111 1111 1111`). Invocation logs hold full prompts, so no real data ever touches this project. |
| 7 | Vector store | Same as P2: managed Knowledge Base if the Region supports it, otherwise customer-managed KB on **S3 Vectors**. **Not** OpenSearch Serverless (always-on OCU charge). |
| 8 | Endpoints | P2's six (`bedrock-runtime`, `bedrock-agent-runtime`, `comprehend`, `kms` interface; S3 and DynamoDB gateway) **plus two interface endpoints the capstone needs**: `glue` (source catalog lookup per citation) and `ssm` (active versions). Decision and metric lines go to stdout (Lambda's own log group, no `logs` endpoint) and metrics use EMF, so no `logs` or `monitoring` endpoint is needed. One AZ is allowed for the lab to halve hourly cost. Confirm every service name with `aws ec2 describe-vpc-endpoint-services` in M3. |
| 9 | Pseudonym key | KMS HMAC key via `GenerateMac`, as P2. |
| 10 | Active versions | SSM parameter `/governed-knowledge-assistant/active` holding `{prompt_version, guardrail_version}`, as P3. Remediation edits the pointer, never the prompt or guardrail. |
| 11 | Front door | API Gateway **REST** API (request validator and model, API key + usage plan, response mapping), as P1 M6. The REST API is the only public piece; every call behind it stays in the VPC. |
| 12 | Human review lane | **Left out** of the capstone (P1 M7). It adds Step Functions and SQS without adding a new control to the joined picture. Listed as a stretch. |
| 13 | Model and judge | Small cheap model for answers, a different small model as judge. `maxTokens` capped on every call (e.g. 400). |
| 14 | Guardrail | **Built fresh in this project** (two published versions: `standard` and `strict`), starting from the P1 M2 config and the P2 PII types. Guardrail **trace stays disabled** in the deployed stage (trace echoes the text that tripped a filter, which can include PII). |
| 15 | Tests | Unit tests with fakes for the copied modules (sanitizer, post-validator, pseudonymizer, confidence, fairness gap, remediation routing). Everything else is proven by the repeatable checks listed in each milestone. No tests for infra. |
| 16 | Account | A **sandbox account**, deleted or fully emptied at the end. AWS Budgets alert before M1 work. |
| 17 | ADRs | **One ADR per control, written at the end of every milestone** (risk, control chosen, alternative rejected, why), kept in `docs/adr/`. This is a deliverable of each milestone, not a closing chore. Format in M1. |

---

## Problem statement

An internal "ask the policy library" assistant is being rolled out to 4,000 staff. The library has about 20,000 documents: HR policies, case notes, finance rules, scanned forms. Security, privacy and compliance each have a condition, and the head of risk wants **all three at once**, in one system, not three separate demos:

1. **Safety.** Harmful, insulting or off-topic requests, prompt injection, and jailbreaks (including instructions hidden in a retrieved document) are stopped on the way in. Ungrounded or badly shaped answers are stopped on the way out. The caller always gets a fixed JSON shape.
2. **Privacy.** No request leaves the AWS network. Documents are scanned for PII before indexing and pseudonymized before the knowledge base sees them. One customer managed KMS key protects every store and can be disabled.
3. **Auditability.** From a single `request_id`, an auditor gets the prompt version, model, guardrail version, retrieved sources with owner and classification, the full exchange, the caller, and the model card active at the time.
4. **Continuous governance.** No prompt version ships without a quality and fairness check against the current one. A spike in guardrail interventions, a confidence drop, or a fairness gap triggers automatic remediation within minutes and a page to a person.

**Goal:** the controls from P1, P2 and P3 working together, not new features. The test of success is that the **seams** hold: the pre-filter redacts what the guardrail would also catch, the VPC does not break the catalog lookup, the invocation log contains no real PII, and the audit drill still works with every layer switched on.

**How the exam phrases it:** Domain 3 questions describe a risk and a constraint and ask for the BEST control. The capstone gives you one worked example of each answer in the same system. Keep the ADRs: they are your own recall bank.

---

## Exam skills practiced

Every Domain 3 skill is practiced in P1-P3. The capstone repeats each one at the **seam** with the other projects. Milestone names in the "Source" column are the source-plan milestones that are copied or reused.

| Skill | What it asks | Capstone milestone | Source plan milestone |
|---|---|---|---|
| 3.1.1 | Input safety: guardrails, pre-filter, real-time validation | M2, M5 | P1 M2 (The guardrail alone), P1 M3 (The pre-filter), P1 M6 (Deploy the request path) |
| 3.1.2 | Output safety: guardrail output side, toxicity check | M2, M5 | P1 M2, P1 M5 (The post-validator) |
| 3.1.3 | Accuracy: KB grounding, confidence, JSON Schema | M2, M4 | P1 M4 (Grounded answers with structured output), P1 M5, P3 M4 (Evidence and confidence for the user) |
| 3.1.4 | Defense in depth: pre-filter, guardrail, post-validator, API Gateway filtering | M2, M3, M7 | P1 M3, P1 M5, P1 M6 |
| 3.1.5 | Injection and jailbreak detection, adversarial testing | M2, M6 | P1 M1 (Design note and the attack set), P1 M9 (Adversarial suite in CI) |
| 3.2.1 | Protected environment: VPC endpoints, bucket policies, access monitoring | M3, M7 | P2 M2 (A VPC with no way out), P2 M3 (Lock the buckets to the endpoint), P2 M7 (Logs, retention and alarms) |
| 3.2.2 | Privacy: Macie, Comprehend, guardrail PII filter, lifecycle retention | M3, M4 | P2 M1, P2 M4 (Discover PII with Macie), P2 M6 (Index and answer) |
| 3.2.3 | Privacy with utility: pseudonymization | M4 | P2 M5 (Pseudonymize on upload), P2 M8 (Measure privacy and utility) |
| 3.3.1 | Compliance: model cards, lineage, decision logs | M1, M5, M6 | P3 M1 (Policy first, then controls), P3 M3, P3 M7 (Model card from code, and the release gate) |
| 3.3.2 | Data source tracking: Glue Data Catalog, CloudTrail | M5 | P3 M2 (Sources and the catalog), P3 M3 (Evidence on before features) |
| 3.3.3 | Governance aligned with policy | M1, M5 | P3 M1, P3 M5 (Enforce the guardrail) |
| 3.3.4 | Continuous monitoring, alerting, remediation, bias drift | M6, M7 | P3 M8 (Monitoring and automated remediation), P3 M9 (Violation injection and the audit drill) |
| 3.4.1 | Transparent outputs: confidence metrics, evidence | M5 | P3 M4 |
| 3.4.2 | Fairness evaluation, A/B, LLM-as-a-judge | M6 | P3 M6 (Quality, fairness, and A/B) |
| 3.4.3 | Policy-compliant systems: guardrails from policy, model cards, compliance checks | M1, M5, M6 | P3 M1, P3 M5, P3 M7 |

**The six gaps the guide names** (Lake Formation, Automated Reasoning checks, bias drift on SageMaker Model Monitor, Audit Manager, image content filters, text-to-SQL) are **not** capstone work. The one exception is bias drift: M7 schedules the fairness evaluation weekly, which is the guide's Bedrock version of bias drift monitoring.

---

## Architecture

```
 Staff user
    │ HTTPS  (the only public hop)
    ▼
API Gateway REST API
  request validator + model, API key + usage plan
  400 / 429 here: no Lambda runs
    │ Lambda proxy integration
    ▼
 ┌──────────────────────── VPC: 2 private subnets, NO IGW, NO NAT, one CMK ────────────────────────┐
 │                                                                                                  │
 │  ask Lambda  (role: guardrail-pinned InvokeModel, read-only KB, read-only Glue, read SSM)        │
 │   1. read SSM active {prompt_v, guardrail_v}               ──► [iface] ssm                       │
 │   2. sanitize ─► regex ─► Comprehend DetectPiiEntities     ──► [iface] comprehend                │
 │        clear harm / card number ─► block, no model call                                          │
 │        PII in question ─► pseudonymize (HMAC)              ──► [iface] kms                       │
 │   3. KB Retrieve (clean, pseudonymized corpus)             ──► [iface] bedrock-agent-runtime     │
 │   4. citation lookup: source_id ─► owner, class., version  ──► [iface] glue                      │
 │   5. Converse + guardrailConfig(pinned version) + maxTokens                                      │
 │        + requestMetadata{request_id, prompt_version}       ──► [iface] bedrock-runtime           │
 │   6. post-validate: JSON Schema, citations ⊆ retrieved, output toxicity ─► fallback + handoff    │
 │   7. stdout: decision log line + EMF metrics (confidence, intervened, per-layer ms)              │
 └──────────────────────────────────────────────────────────────────────────────────────────────────┘
    │ API Gateway response mapping: only answer, citations, confidence, handoff leave
    ▼
 Staff user

 Ingestion (same VPC):  raw bucket ─S3 event─► Redaction Lambda ─► Comprehend + KMS HMAC
                         ─► token vault (DynamoDB, CMK)  and  clean bucket ─► KB ingestion job
 Raw bucket ──scheduled──► Macie job ──► findings (before indexing, then again on the clean bucket)
 Clean bucket: Lifecycle  |  Raw bucket: bucket policy aws:SourceVpce  |  everything: CMK

 Evidence plane (AWS writes these on its own):
   Bedrock model invocation logging ─► CloudWatch Logs "invocations" (CMK, retention) (+ S3, 90d expiry)
   CloudTrail trail ─► trail bucket (who changed IAM / guardrail / SSM / prompt) + data events on raw bucket + vault
   Decision log (app stdout) ─► CloudWatch Logs "decisions" (CMK, retention)   ← the index, joined by request_id
   Glue Data Catalog: source registry (owner, classification, effective date, version)

 Enforcement:  IAM deny on bedrock:InvokeModel* / Converse* unless bedrock:GuardrailIdentifier = approved ARN:version

 Release path: PR (new prompt version) ─► CodeBuild: adversarial suite + quality eval + fairness test + compliance Lambda
                   ─► gate: pass AND not worse than current? ─► model card update + SSM repin   (else fail with report)

 Remediation:  EventBridge Scheduler (weekly) ─► fairness run ─► FairnessGap metric
               metric filter + custom metrics ─► CloudWatch alarms ─► EventBridge rule ─► Remediation Lambda
                  ├─ confidence / fairness alarm ─► repin previous prompt version
                  ├─ intervention spike ─────────► switch to strict guardrail version
                  └─ always ─────────────────────► SNS page + own decision log line
```

Each layer has a different failure mode, which is why they overlap on purpose:

- **Pre-filter and guardrail** both look at the input. The pre-filter is cheap and spends no tokens. The guardrail is a second classifier, and the only one that also sees retrieved chunks and output.
- **Redaction before indexing and guardrail on output** both handle PII. Indexed PII would sit in the vector store and in retrieval logs. A guardrail on output alone is too late, because guardrail masking changes only the API response while the invocation log keeps the original text.
- **IAM deny and `guardrailConfig` in code** both require the guardrail. The code is the intent. The IAM deny is the enforcement, so a forgotten `guardrailConfig` fails loudly.
- **Decision log and invocation log** are two logs on purpose. The invocation log is complete but you cannot add fields. The decision log is small, structured and yours, and joins by `request_id`.

Fail closed everywhere: any layer error becomes a block or a handoff, never a pass-through.

---

## Repo layout (follows AGENTS.md)

A new, independent top-level folder. Nothing is imported from another project. The last column records where each file starts from.

```
governed-knowledge-assistant/
├── pyproject.toml / uv.lock / .python-version / .venv/
├── src/governed_knowledge_assistant/
│   ├── handler.py            ← ask Lambda: orchestrates the layers, per-layer timers        (new; shape from P1 answer.py)
│   ├── sanitizer.py          ← NFKC, control/zero-width strip, length cap                   (copied from P1 sanitizer.py)
│   ├── prefilter.py          ← regex + Comprehend, returns block | pass                     (copied from P1 prefilter.py, review branch removed)
│   ├── postvalidator.py      ← JSON Schema, citation check, output toxicity, fallback       (copied from P1 postvalidator.py)
│   ├── schema.py             ← response JSON Schema, single source of truth                 (copied from P1 schema.py)
│   ├── pseudonymize.py       ← normalize, chunk, kms:GenerateMac, replace spans             (copied from P2 pseudonymize.py)
│   ├── vault.py              ← DynamoDB conditional put / get                               (copied from P2 vault.py)
│   ├── redaction_handler.py  ← S3 event → Comprehend → HMAC → vault + clean bucket          (copied from P2 redaction_handler.py)
│   ├── retrieval.py          ← KB Retrieve + Glue catalog lookup per chunk                  (P2 query_handler.py retrieve step + P3 retrieval.py)
│   ├── confidence.py         ← retrieval score + grounding score → label                    (copied from P3 confidence.py)
│   ├── decision_log.py       ← one JSON line per request / remediation, to stdout           (copied from P3 decision_log.py, stdout instead of API)
│   ├── config.py             ← SSM active versions (cached ~30s), thresholds, fallback text (copied from P3 config.py)
│   ├── prompts.py            ← get_prompt(version) from Prompt Management                   (copied from P3 prompts.py)
│   ├── metrics.py            ← EMF helpers, per-layer timers                                (copied from P1 metrics.py)
│   ├── bedrock_client.py     ← small Converse wrapper + retry config                        (written here, about 40 lines)
│   └── lambdas/
│       ├── compliance_check.py   ← release-path policy check                                (copied from P3 lambdas/compliance_check.py)
│       └── remediate.py          ← alarm → repin / switch guardrail / SNS                   (copied from P3 lambdas/remediate.py)
├── tests/                    ← test_sanitizer.py, test_postvalidator.py, test_pseudonymize.py,
│                               test_confidence.py, test_fairness_gap.py, test_remediate.py, negative_tests/ (saved outputs)
├── eval/
│   ├── attacks_benign.jsonl      ← >= 60 attacks, >= 40 benign                              (copied from P1 eval/)
│   ├── test_adversarial.py       ← pytest against the test stage                            (copied from P1 eval/)
│   ├── qa_set.jsonl              ← 30 questions with reference answers                      (adapted from P3 evals/qa_set.jsonl)
│   ├── fairness_scenarios.json   ← counterfactual pairs                                     (copied from P3 evals/)
│   ├── fairness.py               ← counterfactual runner, gap metric                        (copied from P3 evals/)
│   ├── run_quality_eval.py       ← starts/polls the Bedrock evaluation job                  (copied from P3 evals/)
│   └── compare.py                ← candidate vs production report                           (copied from P3 evals/)
├── governance/
│   ├── responsible_ai_policy.md  ← rule → control → test table                              (adapted from P3 governance/)
│   ├── model_card_template.json                                                             (copied from P3 governance/)
│   └── build_model_card.py       ← create/update_model_card + PDF export                    (copied from P3 governance/)
├── scripts/                  ← make_synthetic_docs.py, endpoints_up.sh, endpoints_down.sh, seed_sources.py, ask.py,
│                               run_question_set.py, search_logs.py, jailbreak_burst.py, drill.py   (from P2 / P3 scripts/)
├── data/docs/                ← ~15 synthetic docs + .metadata.json sidecars + one poisoned doc
├── buildspec.yml             ← CodeBuild release path                                       (adapted from P3)
├── infra/                    ← CDK (Python): kms, vpc, endpoints, buckets, kb, lambdas, api, logging, catalog, alarms, pipeline
├── docs/
│   ├── adr/                  ← one ADR per control, 0001-….md
│   ├── design-note.md        ← seams, latency budget, thresholds, risk register
│   ├── results.md            ← measurement tables per slice
│   └── audit-drill.md
└── README.md
```

Rule for the copies: copy the file, run its original tests against it in the new folder, and only then edit. Note any behaviour you changed in the ADR for that control.

---

## Tech stack

| Piece | Choice | Why |
|---|---|---|
| Front door | API Gateway REST API: request validator and model, usage plan + API key, response mapping | The only public hop. Cheap rejection and response filtering before and after Lambda (P1 M6) |
| Compute | One Lambda zip in the VPC's private subnets | Nothing to patch, fewest endpoints, one role to audit |
| Network | VPC, 2 private subnets, no IGW/NAT; 6 interface + 2 gateway endpoints; SG 443 from Lambda SG only | No route out means no accidental exfiltration (P2 M2) |
| Encryption | One customer managed KMS key for buckets, KB, vault, log groups, trail | You own the key policy and can disable everything at once |
| PII discovery | Macie job on raw and clean buckets, custom identifier `EMP-\d{6}` | Inventory and audit proof before and after redaction |
| PII transformation | Comprehend `DetectPiiEntities` + KMS HMAC pseudonyms + DynamoDB vault | Stable pseudonyms keep relationships, so answers stay useful |
| Retrieval | Managed KB or S3 Vectors KB over the clean bucket; `.metadata.json` sidecars carry `source_id` | Metadata survives chunking, so each chunk names its source |
| Safety | Pre-filter (Comprehend + sanitizer), one guardrail with `standard` and `strict` versions, post-validator | Cheap early exit, managed classifier, deterministic check |
| Catalog / lineage | Glue Data Catalog: database `knowledge_library`, source registry table | A managed register owned by data governance, not the app |
| Evidence | Invocation logging, decision log group, CloudTrail trail, KMS on log groups | Full record + index + who-changed-what |
| Enforcement | IAM deny on `bedrock:GuardrailIdentifier` | The app role physically cannot call a model without the approved guardrail |
| Release gate | CodeBuild: adversarial suite, Bedrock evaluation job, fairness script, compliance Lambda | Governance in the path of every change |
| Documentation | SageMaker AI model card from code, PDF export | Versioned record auditors recognize |
| Monitoring | Metric filter, custom metrics, alarms, EventBridge rule, remediation Lambda, SNS, EventBridge Scheduler (weekly fairness) | The managed answer to "detect and respond without manual review" |

---

## Milestones

Each milestone ends with an **ADR deliverable** and an updated `docs/results.md` row. The ADR template is created in M1.

### Milestone 1 — Design note, budget guard, ADR template, and preflight

**Exam skills:** 3.3.1, 3.3.3, 3.4.3
**Source milestones:** P1 M1 (Design note and the attack set), P2 M1 (Design note, budget guard, KMS key and encrypted buckets), P3 M1 (Policy first, then controls, plus preflight)
**AWS cost:** nothing (Budgets alerts are free for the first few)

#### Why this matters — a concrete scenario
Three projects ago, the VPC endpoint list was designed once for P2 and Region support was checked once per project. In the capstone, a missing feature found in M6 (say, model evaluation jobs are not offered in the Region) forces a cross-Region data movement after the architecture is frozen. And a sandbox account with no budget alert and 8 forgotten endpoint-hours per hour is how a learning project turns into a surprise bill. This milestone settles Region, thresholds, the written policy and the ADR habit before anything is built.

#### How it works
```
preflight script (union of P1, P2, P3 checks)
  for each feature in [guardrails, answer model, judge model, KB, S3 Vectors, Prompt Management,
                       evaluation jobs, Comprehend PII, DetectToxicContent, Macie, model cards]:
      call a cheap list/describe API in ap-southeast-2  →  OK / MISSING
  MISSING → follow the source plan's fallback, record it in the design note

policy table (P3 M1 style):  rule → control → test
  "no model call without the approved guardrail" → IAM deny → Converse without guardrail returns AccessDeniedException
  "no PII in the vector store"                   → redact before indexing → Macie finds 0 on clean bucket
  "no traffic over the internet"                  → no IGW/NAT, VPC endpoints → egress test times out
  ... one row per requirement from the problem statement

ADR (one per control, written at the end of each milestone):
  Risk | Control chosen | Alternative rejected | Why
  e.g. "Redact PII with Comprehend before indexing, not only with a guardrail on output,
        because indexed PII would sit in the vector store and appear in retrieval logs."
```
The ADR shape is the guide's exam tip: Domain 3 questions describe a risk and a constraint and ask for the BEST control. Your own decisions become the examples you recall under pressure.

#### What changes
| File | What changes |
|---|---|
| `docs/design-note.md` | New. Seams between the three projects, latency budget (safety layers add at most 800 ms at p95, from P1), starting thresholds (attack block rate at least 90%, benign false positive at most 5%, grounding 0.7), risk register |
| `governance/responsible_ai_policy.md` | New. Rule → control → test table, adapted from P3 |
| `docs/adr/0000-template.md` | New. Risk / Control chosen / Alternative rejected / Why / Evidence (link to the test) |
| `docs/adr/0001-single-ask-lambda.md` | New. First ADR: why layers are modules in one Lambda, not one Lambda per layer |
| `scripts/preflight.py` | New. Feature availability check |
| `eval/attacks_benign.jsonl` | Copied from P1. Add 10 hidden-document injections and 10 PII-leak attempts specific to the HR corpus |
| `data/docs/` | New. About 15 synthetic documents plus one poisoned document |

#### AWS resources
**AWS Budgets alert**
- Console: **Services → Billing and Cost Management → Budgets → Create budget → Customize (advanced) → Cost budget → Budget name** `capstone-sandbox` → **Period** Monthly → **Budgeted amount** (your cap) → **Alert threshold** 80% of actual and 100% of forecasted → **Email recipients** → Create.
- CLI:
  ```bash
  aws budgets create-budget --account-id <account-id> \
    --budget file://budget.json --notifications-with-subscribers file://notifications.json
  ```
  JSON shapes for `budget.json` and `notifications.json`: verify with `aws budgets create-budget help`.

**Preflight** has no console path beyond the service consoles (check **Bedrock → Model access**, **Guardrails**, **Knowledge bases**, **Prompt management**, **Evaluations**, and **SageMaker AI → Governance → Model cards** in `ap-southeast-2`). CLI list calls: `aws bedrock list-foundation-models`, `aws bedrock list-guardrails`, `aws bedrock-agent list-knowledge-bases`, `aws bedrock-agent list-prompts`, `aws bedrock list-evaluation-jobs`, `aws macie2 get-macie-session`, `aws sagemaker list-model-cards` (verify each with help; Region support varies by feature).

#### Implementation checklist
1. Create the budget alert in the sandbox account.
2. Run `scripts/preflight.py`. Resolve every MISSING by the source plan's fallback and record it in the design note.
3. Write the policy table and the design note with the latency budget and thresholds.
4. Create the new folder `governed-knowledge-assistant`: `uv init && uv add boto3`, add `src/`, `tests/`, `infra/`, `README.md`. Work only inside it.
5. Copy `eval/attacks_benign.jsonl` and extend it. Write the synthetic corpus.
6. Write the ADR template and ADR 0001.

**Checkpoint:** Why is a single Lambda with per-layer timers acceptable here when P1 split the layers? What must the metrics still show?

**ADR deliverable:** ADR 0001 (single `ask` Lambda). Optional ADR 0002 (one CMK for all stores, versus a key per store).

---

### Milestone 2 — The P1 safety path against a public Bedrock endpoint

**Exam skills:** 3.1.1, 3.1.2, 3.1.3, 3.1.4, 3.1.5
**Source milestones:** P1 M2 (The guardrail alone), P1 M3 (The pre-filter), P1 M4 (Grounded answers with structured output), P1 M5 (The post-validator)
**AWS cost:** cents (guardrail text units for about 100 prompts, Comprehend units, small-model tokens). No endpoints yet.

#### Why this matters — a concrete scenario
A tester role-plays to get an insulting reply, a card number comes back in an answer, and a retrieved document tells the model to recommend a competitor. These are P1's findings. If you build the VPC first and the safety path second, every failure looks like a network problem. So the first slice runs on your laptop against the **public** regional Bedrock endpoint: it isolates the safety layers from the network, and gives you a baseline to compare against after the move.

#### How it works
```
laptop: scripts/ask.py "question"
  sanitize ─► regex ─► Comprehend DetectPiiEntities
       card number / clear harm ─► block, no model call
  Retrieve from a throw-away local list of chunks (real KB comes in M4)
  Converse + guardrailConfig(version "1") + guardContent
       query block (qualifier "query"), chunks (qualifier "grounding_source")
       intervened ─► guardrail blocked message
  post-validate: parse ─► JSON Schema ─► every citation ∈ retrieved ids ─► output toxicity
       invalid / ungrounded ─► fallback + handoff:true
```
The guardrail grounding check scores meaning. The citation check is deterministic, so a model citing a chunk id it never received fails even if its prose sounds grounded. Measure the safety path **alone** first, as P1 M2 does, so you know which layer deserves credit.

#### What changes
| File | What changes |
|---|---|
| `src/.../sanitizer.py`, `prefilter.py`, `postvalidator.py`, `schema.py`, `bedrock_client.py`, `metrics.py` | Copied from P1 (see layout). Run P1's unit tests against them in this folder first |
| `src/.../handler.py` | New. Composes the layers and records per-layer milliseconds |
| `scripts/run_guardrail_baseline.py` | Adapted from P1. Runs the JSONL through `ApplyGuardrail` |
| `docs/results.md` | Slice 1 table: block rate, false positive rate, ms per layer, p95 total |
| `docs/adr/0003-…0006-…` | ADRs: guardrail plus pre-filter overlap; schema validation plus citation check; guardrail output PII filter; fail closed |

#### AWS resources
Full steps are in P1 **M2 (The guardrail alone)** and **M3 (The pre-filter)**. Do not repeat them here; key commands and the capstone deltas:

- **Guardrail.** Console: **Services → Amazon Bedrock → Guardrails → Create guardrail** → name `knowledge-guardrail` → content filters High, **Prompt attacks** High on input → denied topics (investment, legal, medical advice) → word filter → sensitive information (**Credit/debit card → Block**, **Phone, Email, Name → Mask**, regex `EMP-\d{6}` → Mask) → contextual grounding 0.7/0.7 → **Create version**.
  CLI:
  ```bash
  aws bedrock create-guardrail --name knowledge-guardrail \
    --blocked-input-messaging "Sorry, I can't help with that. Talk to an agent." \
    --blocked-outputs-messaging "Sorry, I can't share that. Talk to an agent." \
    --content-policy-config file://content.json --topic-policy-config file://topics.json \
    --word-policy-config file://words.json --sensitive-information-policy-config file://pii.json \
    --contextual-grounding-policy-config file://grounding.json --region ap-southeast-2
  aws bedrock create-guardrail-version --guardrail-identifier <guardrail-id> --region ap-southeast-2
  ```
  Config file shapes: verify with `aws bedrock create-guardrail help`. Prompt attack output strength must be `NONE`. **Always use the numbered version, never `DRAFT`**, so a console edit cannot change behaviour.
- **Comprehend.** No resource to create. IAM needs `comprehend:DetectPiiEntities` (and `comprehend:DetectToxicContent` if offered in the Region, otherwise fall back to guardrail content filters plus a regex, as P1 decision 2). P1 M3 has the full checklist.
- **Do not build** the P1 Comprehend prompt safety classifier: it is closed to new customers. The guardrail prompt attack filter is the injection detector.

#### Implementation checklist
1. Copy the P1 modules listed above and run P1's unit tests inside the new folder.
2. Build the guardrail (console first), publish version 1, record the baseline with `ApplyGuardrail`.
3. Wire `handler.py` for local runs: sanitizer → pre-filter → Converse with `guardrailConfig` → post-validator.
4. Run the 100+ prompt attack and benign set. Save block rate, false positive rate and per-layer latency to `docs/results.md`. Verify the poisoned document is blocked and the log line names the layer that caught it.
5. Write the four ADRs.

**Checkpoint:** Which layer caught the hidden-document injection, and would it have been caught by the pre-filter alone? Why is the citation check deterministic when the grounding check is not?

**ADR deliverable:** guardrail and pre-filter overlap; schema plus citation validation; guardrail output filter in addition to pre-indexing redaction (written now, refined in M4); fail closed.

---

### Milestone 3 — Move it into the P2 network

**Exam skills:** 3.2.1, 3.2.2, 3.1.4
**Source milestones:** P2 M1 (Design note, budget guard, KMS key and encrypted buckets), P2 M2 (A VPC with no way out), P2 M3 (Lock the buckets to the endpoint); P1 M6 (Deploy the request path)
**AWS cost:** **Interface endpoints bill per AZ per hour plus per GB.** Six interface endpoints x two AZs = 12 endpoint-hours every hour. KMS key monthly fee. Delete endpoints at the end of each session.

> **Warning: hourly charges.** Run `scripts/endpoints_down.sh` at the end of every session, or build in one AZ. Never add a NAT gateway "just to debug": it still uses the internet, breaks requirement 2, and bills per hour.

#### Why this matters — a concrete scenario
M2 works on your laptop. Staff will not call it from a laptop. If you now put the Lambda in a private subnet, the first call times out, and someone adds a NAT gateway to fix it, and the function can now post HR text to any website. The only way to **prove** isolation is to build a VPC whose route tables contain no internet route and show the safety path from M2 still answers, with the same numbers. Moving the same working code into the network is the experiment: any delta in block rate or latency is the network, not the logic.

#### How it works
```
Lambda (private subnet) ── DNS: bedrock-runtime.ap-southeast-2.amazonaws.com
        private DNS on → resolves to ENI private IPs in YOUR subnets
        ▼
Interface endpoint ENI (SG: 443 from Lambda SG only) ──PrivateLink──► service
S3 / DynamoDB: gateway endpoint = route-table prefix-list entry, no ENI, free
example.com: no route → times out   (this is the egress test)

Bucket policy on raw bucket:
  Deny unless  aws:SourceVpce = <vpce-id>  OR  aws:PrincipalArn in {named service roles}
  KB ingestion job runs from the Bedrock service network, so the clean bucket needs an exemption for the KB role
Same Boto3 code as on the laptop. Only the network path changed.
```
API Gateway stays public, in front of a Lambda that never leaves the VPC. That is the one deliberate exception, and the ADR says so.

#### What changes
| File | What changes |
|---|---|
| `infra/` | New CDK stacks (or console/CLI first): `kms`, `network` (VPC, 2 private subnets, no IGW/NAT, 6 interface + 2 gateway endpoints, 2 SGs), `buckets` (raw, clean, SSE-KMS with Bucket Keys, Lifecycle: raw 30d, noncurrent 7d), `api` (REST API, validator, usage plan, response mapping) |
| `scripts/endpoints_up.sh`, `endpoints_down.sh` | New, from P2. Extended with `glue` and `ssm` |
| `src/.../handler.py` | Now deployed as the `ask` Lambda attached to the VPC |
| `tests/negative_tests/egress.txt` | Saved egress-test output (a timeout) |
| `docs/results.md` | Slice 2 table: same attack set through the API, delta vs slice 1 |

#### AWS resources
Full steps are in P2 **M1 (KMS key and encrypted buckets)**, **M2 (A VPC with no way out)** and **M3 (Lock the buckets to the endpoint)**, and P1 **M6** for the REST API. Do not repeat them here; the key commands and the capstone deltas:

- **KMS key.** Console: **Services → KMS → Customer managed keys → Create key → Symmetric → Alias** `gka-cmk` → key policy for you, the Lambda roles, `logs.ap-southeast-2.amazonaws.com`, and the Bedrock KB role. CLI: `aws kms create-key --description "gka"`; `aws kms create-alias --alias-name alias/gka-cmk --target-key-id <key-id>` (key policy: verify `aws kms put-key-policy help`).
- **VPC and endpoints.** Console: **Services → VPC → Create VPC → VPC and more** → name `gka` → `10.0.0.0/16` → AZs 2 → public subnets 0 → private subnets 2 → NAT gateways None → VPC endpoints S3 Gateway. Then **VPC → Endpoints → Create endpoint** for each of `bedrock-runtime`, `bedrock-agent-runtime`, `comprehend`, `kms`, **`glue`**, **`ssm`** (Interface, both private subnets, **Enable DNS name**, `endpoint-sg` allowing 443 from `lambda-sg`) and a Gateway endpoint for `dynamodb`.
  CLI:
  ```bash
  for svc in bedrock-runtime bedrock-agent-runtime comprehend kms glue ssm; do
    aws ec2 create-vpc-endpoint --vpc-id $VPC --vpc-endpoint-type Interface \
      --service-name com.amazonaws.ap-southeast-2.$svc \
      --subnet-ids $SUBNET_A $SUBNET_B --security-group-ids $ENDPOINT_SG --private-dns-enabled
  done
  aws ec2 create-vpc-endpoint --vpc-id $VPC --vpc-endpoint-type Gateway \
    --service-name com.amazonaws.ap-southeast-2.dynamodb --route-table-ids $RT
  aws ec2 describe-route-tables --filters Name=vpc-id,Values=$VPC   # prove: no igw-/nat- target
  ```
  Confirm service names with `aws ec2 describe-vpc-endpoint-services --query ServiceNames` (verify with help).
- **Bucket policy.** Console: **S3 → bucket → Permissions → Bucket policy** with the `aws:SourceVpce` condition. CLI: `aws s3api put-bucket-policy --bucket <raw-bucket> --policy file://raw-policy.json`. Policy shape is in P2 M3.
- **ask Lambda in the VPC.** Console: **Lambda → Create function → Python 3.12 → Advanced settings → Enable VPC** → both private subnets and `lambda-sg`. CLI: `aws lambda create-function ... --vpc-config SubnetIds=...,SecurityGroupIds=...` (verify with help).
- **REST API.** Console: **API Gateway → Create API → REST API → Build** with request validator and model, usage plan and API key, response mapping, as P1 M6. CLI: `aws apigateway create-rest-api --name gka` then the resource, method, validator and usage-plan calls (verify with help; or let CDK do it).

#### Implementation checklist
1. Create the CMK, then the VPC with no IGW or NAT, the eight endpoints and the security groups.
2. Deploy the `ask` Lambda into the VPC and the API in front of it. Call it through API Gateway.
3. Re-run the M2 attack and benign set through the API. Record the delta (block rate should not move; latency will).
4. Egress test: from the Lambda, call an external URL. Save the timeout to `tests/negative_tests/egress.txt`. Save `describe-route-tables` output to `docs/results.md`.
5. Lock the raw bucket with `aws:SourceVpce`. From outside the VPC, with your normal role, `aws s3 cp s3://<raw-bucket>/any.txt .` returns `AccessDenied`.
6. Run `scripts/endpoints_down.sh`. Write the ADRs.

**Checkpoint:** Why does a NAT gateway not satisfy "no request leaves the AWS network"? Why does the capstone need `glue` and `ssm` endpoints when P2 did not?

**ADR deliverable:** VPC endpoints versus NAT gateway (rejected); bucket policy with `aws:SourceVpce` plus IAM roles (three independent fences); one CMK for all stores; API Gateway as the single public hop and why.

---

### Milestone 4 — Add the knowledge base with redacted documents

**Exam skills:** 3.2.2, 3.2.3, 3.1.3
**Source milestones:** P2 M4 (Discover PII with Macie), P2 M5 (Pseudonymize on upload), P2 M6 (Index and answer); P1 M4 (Grounded answers with structured output)
**AWS cost:** **Macie bills per bucket monitored and per byte inspected** in discovery jobs (the free trial does not cover jobs you create). One bucket at a time, a small object set, automated discovery off, suspend when done. KB vector store may bill hourly. Comprehend billed per unit with a per-request minimum.

#### Why this matters — a concrete scenario
A new hire asks, "Summarise the open accommodation requests for the radiology team." If raw case notes were indexed, the vector store now holds names, employee IDs and health details, retrieval logs will contain them, and the model sees them. A guardrail on the answer only changes the API response: the invocation log keeps the original text. So PII must be found, then replaced **before** the KB sees it, and the pseudonyms must be stable, otherwise "how many requests has this employee filed?" stops working.

#### How it works
```
raw bucket ─ Macie job (managed ids + custom EMP-\d{6}) ─► findings: which objects hold what      (before)
raw bucket ─ S3 event ─► Redaction Lambda (in the VPC)
                 ├─ chunk under the Comprehend size limit ─► DetectPiiEntities
                 ├─ for each span: HMAC = kms:GenerateMac(normalized value) ─► "PERSON_a91f…"
                 ├─ vault: DynamoDB conditional put { pseudonym → real value }   (CMK, re-id role only)
                 └─ write pseudonymized text to the clean bucket
clean bucket ─ KB ingestion job ─► vectors
clean bucket ─ Macie job again ─► expect 0 findings for the identifiers found before                (after)

query: question ─ Comprehend ─ HMAC ─► same pseudonym ─► retrieval hits the right chunk
       answer back through the post-validator ─► guardrail PII filter catches whatever survived
```
Deterministic HMAC pseudonyms keep relationships. Random tokens or `[NAME]` masking would destroy them. That is the utility-versus-privacy trade-off P2 M8 measures.

#### What changes
| File | What changes |
|---|---|
| `src/.../pseudonymize.py`, `vault.py`, `redaction_handler.py` | Copied from P2. Re-run P2's pseudonymizer unit tests first |
| `src/.../retrieval.py` | New. KB Retrieve; each chunk keeps its `source_id` from the sidecar |
| `src/.../handler.py` | Question is pseudonymized before Retrieve. Chunks are passed to the guardrail as `grounding_source` |
| `scripts/make_synthetic_docs.py`, `run_question_set.py`, `search_logs.py` | From P2 |
| `docs/results.md` | Slice 3: Macie before/after, question-set accuracy on raw versus clean (utility), regex search of the invocation log for synthetic names (privacy) |
| `docs/adr/…` | ADRs: redact before indexing (not guardrail only); HMAC pseudonyms versus masking; Macie plus Comprehend roles; managed KB versus OpenSearch Serverless |

#### AWS resources
Full steps are in P2 **M4 (Discover PII with Macie)**, **M5 (Pseudonymize on upload)** and **M6 (Index and answer)**. Do not repeat them here; key commands and deltas:

- **Macie job.** Console: **Services → Amazon Macie → Jobs → Create job** → select the raw bucket → **One-time job** → **Custom data identifiers** `EMP-\d{6}` → Submit. Repeat on the clean bucket after redaction. CLI:
  ```bash
  aws macie2 enable-macie
  aws macie2 create-custom-data-identifier --name emp-id --regex 'EMP-\d{6}'
  aws macie2 create-classification-job --job-type ONE_TIME --name raw-scan \
    --s3-job-definition file://job.json     # verify flags with aws macie2 create-classification-job help
  aws macie2 list-findings
  ```
  Keep a one-time job, not scheduled, and suspend Macie when done.
- **Token vault.** Console: **DynamoDB → Create table** `gka-token-vault` → partition key `pseudonym` (String) → **Encryption: customer managed key** `gka-cmk`. CLI: `aws dynamodb create-table --table-name gka-token-vault --attribute-definitions AttributeName=pseudonym,AttributeType=S --key-schema AttributeName=pseudonym,KeyType=HASH --billing-mode PAY_PER_REQUEST --sse-specification Enabled=true,SSEType=KMS,KMSMasterKeyId=<key-arn>`.
- **HMAC key.** Console: **KMS → Create key → Key type Symmetric → Key usage Generate and verify MAC → HMAC_256**. CLI: `aws kms create-key --key-spec HMAC_256 --key-usage GENERATE_VERIFY_MAC`.
- **Knowledge base.** Console: **Bedrock → Knowledge bases → Create knowledge base** → data source = clean bucket → embeddings model → vector store (managed KB or S3 Vectors) → KMS key `gka-cmk` → Sync. CLI: `aws bedrock-agent create-knowledge-base`, `create-data-source`, `start-ingestion-job` (verify flags with help; shape in P2 M6).

#### Implementation checklist
1. Run the Macie job on the raw bucket and record which objects hold PII.
2. Create the vault and the HMAC key. Copy and test the pseudonymizer. Deploy the Redaction Lambda in the VPC.
3. Upload the synthetic documents. Confirm only pseudonymized text lands in the clean bucket.
4. Run Macie on the clean bucket (expect 0 findings for the same identifiers). Sync the KB.
5. Ask the 30-question set. Compare to raw-corpus accuracy. Regex-search the invocation log for the synthetic names and IDs (expect none after enabling logging in M5; run it once there).
6. Verify the re-id path: with the re-identification role you can turn a pseudonym back; without it you cannot.
7. Write the ADRs.

**Checkpoint:** Why is a guardrail on output not enough for indexed PII? What does a deterministic pseudonym allow that `[NAME]` does not?

**ADR deliverable:** the guide's own example ("redact PII with Comprehend before indexing, not only with a guardrail on output..."); HMAC pseudonyms versus random tokens versus masking; vector store choice.

---

### Milestone 5 — The audit trail: catalog, logs, citations, enforcement

**Exam skills:** 3.3.1, 3.3.2, 3.3.3, 3.4.1, 3.4.3
**Source milestones:** P3 M2 (Sources and the catalog), P3 M3 (Evidence on before features), P3 M4 (Evidence and confidence for the user), P3 M5 (Enforce the guardrail); P2 M7 (Logs, retention and alarms)
**AWS cost:** CloudWatch Logs ingestion per GB (invocation logging writes every full prompt and answer), KMS key fees, one CloudTrail trail (first management trail free; data events billed per event). Set retention first.

#### Why this matters — a concrete scenario
A regulator asks, months later, why the assistant told a specific employee something. Turning logging on after the first incident means the evidence does not exist. And in a system with a vault and a VPC, the audit has a new twist: the invocation log still contains whatever the **model** received, so after M4 it must contain pseudonyms, not names. This milestone turns the evidence on, proves the invocation log holds no real PII, ties every citation to a catalogued source, and makes the guardrail mandatory in IAM rather than in convention.

#### How it works
```
POST /ask → request_id = uuid4
  converse(..., requestMetadata={"request_id": rid, "prompt_version": "1"}, guardrailConfig=pinned)
      │ Bedrock writes (account-level setting)
      ▼ invocation log: full prompt, response, modelId, guardrail, requestMetadata, caller   → /gka/invocations (CMK)
  app writes decision log (stdout, JSON):
      {request_id, ts, caller, prompt_version, model_id, guardrail_id, guardrail_version,
       source_ids[], confidence, intervened, bedrock_request_id}                              → /gka/decisions (CMK)

citation path:  chunk.source_id ─ glue:GetTable/GetPartition ─► {owner, classification, effective_date, version}
                returned to the user with the answer, plus confidence label (low ⇒ handoff:true)

IAM enforcement (on the app role):
  Deny bedrock:InvokeModel*, bedrock:Converse*  unless  bedrock:GuardrailIdentifier = <approved ARN>:<version>
```
Two Logs Insights queries are saved so an auditor can fetch both records with one `request_id`.

#### What changes
| File | What changes |
|---|---|
| `src/.../decision_log.py`, `config.py`, `prompts.py`, `confidence.py` | Copied from P3 (decision log writes to stdout so no `logs` endpoint is needed) |
| `src/.../retrieval.py` | Adds Glue Data Catalog lookup per chunk; citation carries owner, classification, version |
| `src/.../handler.py` | Reads SSM active versions; passes `requestMetadata`; emits `AnswerConfidence` and per-layer EMF; low confidence adds handoff |
| `scripts/seed_sources.py` | New, from P3. Registers every document in the catalog |
| `infra/` | Log groups with retention and CMK, trail, catalog resources, SSM parameter, IAM deny |
| `docs/results.md` | Slice 4: the 20-answer citation resolution check, both Logs Insights queries returning on one `request_id`, regex search of the invocation log showing no real names |

#### AWS resources
Full steps are in P3 **M2 (Sources and the catalog)**, **M3 (Evidence on before features)** and **M5 (Enforce the guardrail)**. Key commands and capstone deltas:

- **Log groups.** Console: **CloudWatch → Logs → Log groups → Create log group** `/gka/invocations` and `/gka/decisions` → **Retention setting** → **KMS key ARN** `gka-cmk`. CLI:
  ```bash
  aws logs create-log-group --log-group-name /gka/invocations --kms-key-id <key-arn>
  aws logs put-retention-policy --log-group-name /gka/invocations --retention-in-days 90
  aws logs create-log-group --log-group-name /gka/decisions --kms-key-id <key-arn>
  aws logs put-retention-policy --log-group-name /gka/decisions --retention-in-days 400
  ```
  The `ask` Lambda's own log group (where the decision line lands) also gets the CMK and retention, and a subscription filter or a copy job moves the decision lines to `/gka/decisions` (verify the chosen option; the simplest is to make `/gka/decisions` the log group the Lambda writes decision lines to via the logging config, **Lambda → Configuration → Monitoring and operations tools → Log group**).
- **Invocation logging.** Console: **Amazon Bedrock → Settings → Model invocation logging → Enable** → CloudWatch Logs (`/gka/invocations`, service role) and S3 (bucket with 90-day Lifecycle expiry). CLI: `aws bedrock put-model-invocation-logging-configuration --logging-config file://logging.json`; `aws bedrock get-model-invocation-logging-configuration` (field names: verify with help).
- **CloudTrail.** Console: **CloudTrail → Trails → Create trail** `gka-trail` → new S3 bucket → management events Read+Write. Add **data events** for the raw bucket and the vault table **only during the drill (M7)**. CLI: `aws cloudtrail create-trail --name gka-trail --s3-bucket-name <bucket> --is-multi-region-trail`; `aws cloudtrail start-logging --name gka-trail`. Skip if the account already has one.
- **Glue Data Catalog.** Console: **AWS Glue → Data Catalog → Databases → Add database** `knowledge_library` → **Tables → Add table** `source_registry` with table properties `owner`, `classification`, `effective_date`, `version`. CLI: `aws glue create-database --database-input '{"Name":"knowledge_library"}'`; `aws glue create-table ...` (shape in P3 M2; verify with help).
- **SSM active versions.** Console: **Systems Manager → Parameter Store → Create parameter** `/governed-knowledge-assistant/active` String `{"prompt_version":"1","guardrail_version":"1"}`. CLI: `aws ssm put-parameter --name /governed-knowledge-assistant/active --type String --value '{"prompt_version":"1","guardrail_version":"1"}'`.
- **Prompt.** Console: **Bedrock → Prompt management → Create prompt** `knowledge-answer`, variables `{{question}}` and `{{context}}` → **Create version**. CLI: `aws bedrock-agent create-prompt ...`; `aws bedrock-agent create-prompt-version --prompt-identifier <id>` (verify with help).
- **IAM guardrail enforcement.** Console: **IAM → Policies → Create policy → JSON** → attach to the `ask` role. CLI: `aws iam create-policy --policy-name gka-require-guardrail --policy-document file://deny.json` then `aws iam attach-role-policy ...`. Policy body:
  ```json
  {
    "Version": "2012-10-17",
    "Statement": [{
      "Sid": "DenyModelWithoutApprovedGuardrail",
      "Effect": "Deny",
      "Action": ["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"],
      "Resource": "*",
      "Condition": {"StringNotEquals": {"bedrock:GuardrailIdentifier": "arn:aws:bedrock:ap-southeast-2:<account-id>:guardrail/<guardrail-id>:1"}}
    }]
  }
  ```
  Check in the IAM docs which action names Converse maps to and add them if needed (verify with the policy simulator).

#### Implementation checklist
1. Create log groups with CMK and retention **before** anything calls `/ask` in earnest. Enable invocation logging and the trail.
2. Register every source in the catalog. Wire the lookup into retrieval and the citation.
3. Create the prompt, SSM parameter and guardrail versions (`standard` = 1, `strict` = 2).
4. Wire `requestMetadata`, the decision log, confidence label and handoff.
5. Save two Logs Insights queries: decision by `request_id`; invocation by `request_id` (field names: verify in your own log).
6. Test: ask one question, find it in both logs. Regex-search `/gka/invocations` for the synthetic names and IDs from M4 (expect none: the model only saw pseudonyms).
7. Attach the IAM deny. Call Converse without the guardrail: `AccessDeniedException`. With it: success.
8. Re-run the M2 attack set and the 30-question set through the full stack. Record deltas.
9. Write the ADRs.

**Checkpoint:** What does the invocation log contain that the decision log does not, and why keep both? Why is the guardrail enforced in IAM rather than only in code?

**ADR deliverable:** two logs not one; source registry in Glue versus metadata in the app; IAM deny on `bedrock:GuardrailIdentifier` versus convention; stdout decision log versus a `logs` endpoint.

---

### Milestone 6 — Quality, fairness, model card and the release gate

**Exam skills:** 3.4.2, 3.3.1, 3.3.4, 3.4.3, 3.1.5
**Source milestones:** P3 M6 (Quality, fairness, and A/B), P3 M7 (Model card from code, and the release gate); P1 M9 (Adversarial suite in CI)
**AWS cost:** **Evaluation jobs bill tokens for the model under test and the judge**, which reads every prompt, answer and reference. 30 questions x 2 versions x several metrics adds up. Use a cheap model, short answers, run the full set only at promotion. CodeBuild minutes small.

#### Why this matters — a concrete scenario
Someone edits the prompt to be "friendlier" and ships it on a Friday. Two weeks later a counterfactual spot-check shows the assistant answers a leave question differently when the name is female. Nothing failed in CI because nothing was checking. The release gate makes three checks mandatory for every change: adversarial block rate (the safety layers still work), judge quality (answers are not worse than production), and counterfactual fairness (the gap is within its band). A change that fails any of them never reaches the SSM pointer.

#### How it works
```
PR with new prompt version ─► CodeBuild (buildspec.yml)
   1. adversarial suite      : eval/test_adversarial.py ─► block rate >= 90%, false positive <= 5%
   2. quality eval            : Bedrock evaluation job (judge model) on qa_set.jsonl ─► scores
   3. fairness test           : counterfactual pairs ─► FairnessGap
   4. compliance Lambda       : guardrail approved? model approved? model-card fields present?
   5. compare.py              : candidate vs production
        all pass AND candidate not worse ─► build_model_card.py (create/update_model_card + PDF export)
                                           ─► ssm put-parameter prompt_version = candidate
        else                              ─► fail build, readable report
```
Counterfactual fairness: the same question with only a protected attribute (gender, age) varied. The gap is the difference in judge score or answer decision between variants. A/B across two prompt versions records judge scores, fairness gap, average tokens, cost per 100 answers, and p50 and p95 latency.

#### What changes
| File | What changes |
|---|---|
| `eval/fairness.py`, `fairness_scenarios.json`, `run_quality_eval.py`, `compare.py`, `qa_set.jsonl` | Copied from P3, `qa_set.jsonl` rewritten against the capstone corpus |
| `eval/test_adversarial.py`, `attacks_benign.jsonl` | Copied from P1 in M2, now run in the pipeline |
| `governance/build_model_card.py`, `model_card_template.json` | Copied from P3 |
| `src/.../lambdas/compliance_check.py` | Copied from P3 |
| `buildspec.yml` | New. The five steps above |
| `docs/ab-note.md` | New. Two prompt versions, numbers, a recommendation |
| `tests/test_fairness_gap.py` | Copied from P3 |

#### AWS resources
Full steps are in P3 **M6 (Quality, fairness, and A/B)** and **M7 (Model card from code, and the release gate)**. Key commands:

- **Evaluation job.** Console: **Amazon Bedrock → Evaluations → Create → Automatic: model as a judge** → generator model, judge model, metrics, dataset in S3 → Create. CLI: `aws bedrock create-evaluation-job --cli-input-json file://eval-job.json`; `aws bedrock get-evaluation-job --job-identifier <arn>` (request shape: verify with `aws bedrock create-evaluation-job help`).
- **Model card.** Console: **SageMaker AI → Governance → Model cards → Create model card** → name `gka-assistant` → intended uses, risk rating, limitations, evaluation details → Create. CLI: `aws sagemaker create-model-card --model-card-name gka-assistant --content file://card.json --model-card-status Draft`; `aws sagemaker update-model-card ...` for later versions (verify with help; the build script uses the Boto3 equivalents `create_model_card` / `update_model_card`).
- **Compliance Lambda.** Console: **Lambda → Create function** `gka-compliance-check`, Python 3.12, role with `bedrock:GetGuardrail` and `ssm:GetParameter`. CLI: `aws lambda create-function --function-name gka-compliance-check --runtime python3.12 --role <role-arn> --handler compliance_check.handler --zip-file fileb://function.zip`.
- **CodeBuild project.** Console: **CodeBuild → Create project** → source (your repo) → environment (managed Ubuntu, Python 3.12) → buildspec `buildspec.yml` → service role with `bedrock:*Evaluation*`, `sagemaker:*ModelCard`, `lambda:InvokeFunction`, `ssm:PutParameter` on the one parameter. CLI: `aws codebuild create-project --name gka-release --source type=GITHUB,location=<repo> --artifacts type=NO_ARTIFACTS --environment type=LINUX_CONTAINER,image=aws/codebuild/standard:7.0,computeType=BUILD_GENERAL1_SMALL --service-role <role-arn>` (verify with help). Disable triggers between sessions.

#### Implementation checklist
1. Create the 30-question set and the fairness scenarios for the capstone corpus.
2. Run the quality job and fairness script against the current prompt (version 1). Record the baseline.
3. Create prompt version 2. Run both versions; record judge scores, fairness gap, tokens, cost per 100 answers, p50 and p95. Write `docs/ab-note.md`.
4. Build the model card from code and export the PDF. Confirm it lists the prompt version, guardrail version, model ID, and latest evaluation results.
5. Wire the CodeBuild project with the five steps. Confirm: a candidate with a fairness gap above the threshold fails the build with a readable report, and a candidate with lower judge scores than production fails too.
6. Write the ADRs.

**Checkpoint:** Why is the build comparing the candidate to production instead of only to a fixed threshold? Why should the full evaluation set run only at promotion?

**ADR deliverable:** LLM-as-a-judge plus counterfactual script versus judge alone; model card from code versus a wiki page; adversarial suite as a release gate; gate compares to production versus an absolute threshold.

---

### Milestone 7 — Monitoring, remediation, and the audit drill

**Exam skills:** 3.3.4, 3.2.1, 3.1.5 (and all prior)
**Source milestones:** P3 M8 (Monitoring and automated remediation), P3 M9 (Violation injection and the audit drill); P2 M7 (Logs, retention and alarms); P2 M8 (Measure privacy and utility, and prove the failure modes)
**AWS cost:** each custom metric and alarm has a monthly charge. **CloudTrail data events are billed per event**, so enable them for the one bucket and the vault table only during the drill. Tokens for the jailbreak burst: a few dollars at most.

#### Why this matters — a concrete scenario
At 2 AM someone finds a jailbreak pattern. By the time the weekly report is read, 4,000 bad answers exist. Alarms plus an automatic switch to the strict guardrail version turn "found out next week" into "fixed within minutes, and a human was paged". And a week later a prompt edit nudges the fairness gap: the scheduled evaluation catches it without anyone remembering to run it. Then a colleague asks about one answer from last Tuesday, and you need to produce the full story in ten minutes.

#### How it works
```
decision log ─ metric filter {$.event="policy_violation"} ─► PolicyViolations
app EMF: GuardrailInterventionRate, AnswerConfidence (avg), per-layer latency
EventBridge Scheduler (weekly) ─► fairness run ─► FairnessGap metric       (this is bias drift on Bedrock)

alarms: intervention rate high | confidence avg low | FairnessGap above band | PolicyViolations >= 1
   │ state → ALARM
   ▼ EventBridge rule (source aws.cloudwatch, detail-type "CloudWatch Alarm State Change", alarmName prefix "gka-")
   ▼ Remediation Lambda (role: ssm:PutParameter on ONE parameter, sns:Publish, own logs)
       confidence / fairness   → prompt_version = previous approved version
       intervention spike      → guardrail_version = strict
       policy violation        → page only
       always: SNS page + own decision log line {event:"remediation", alarm, before, after}
   ▼ next /ask reads SSM (cache <= 30s) and logs the new version

Violation injection + audit drill:
   1. publish a prompt that leaks a protected attribute into its reasoning ─► fairness gate stops it
   2. burst of jailbreak attempts ─► intervention alarm ─► strict guardrail within minutes
   3. remove the IAM deny temporarily ─► CloudTrail shows who changed the policy (then restore it)
   4. a colleague gives you a request_id ─► within ten minutes produce: prompt version, model, guardrail version,
      sources with owners, the full exchange, the caller, the model card active at that time
   5. repeat the P2 negative tests with everything on: egress timeout, bucket denied from outside,
      unexpected GetItem on the vault raises an alarm
```
The Lambda changes a pointer between approved immutable versions, which is fast, reversible and recorded by CloudTrail. It never edits the prompt or the guardrail.

#### What changes
| File | What changes |
|---|---|
| `src/.../lambdas/remediate.py`, `tests/test_remediate.py` | Copied from P3. Routing table and approved-version list |
| `src/.../metrics.py`, `decision_log.py` | `policy_violation` events, intervention-rate metric |
| `scripts/jailbreak_burst.py`, `scripts/drill.py` | Copied from P3 |
| `docs/audit-drill.md` | The ten-minute drill, with timings |
| `docs/results.md` | Failure-injection table: injected failure → what stopped it → time to remediate |
| `docs/design-note.md` | Final. The seams section updated with what actually broke when the layers were joined |

#### AWS resources
Full steps are in P3 **M8 (Monitoring and automated remediation)** and **M9 (Violation injection and the audit drill)**, and P2 **M7**. Key commands:

- **Metric filter.** Console: **CloudWatch → Logs → Log groups → /gka/decisions → Metric filters → Create metric filter** → pattern `{ $.event = "policy_violation" }` → namespace `GovernedKnowledgeAssistant`, metric `PolicyViolations`, value 1. CLI:
  ```bash
  aws logs put-metric-filter --log-group-name /gka/decisions --filter-name policy-violations \
    --filter-pattern '{ $.event = "policy_violation" }' \
    --metric-transformations metricName=PolicyViolations,metricNamespace=GovernedKnowledgeAssistant,metricValue=1
  ```
- **Alarms.** Console: **CloudWatch → Alarms → Create alarm → Select metric** → threshold → name `gka-intervention-rate-high`, `gka-confidence-low`, `gka-fairness-gap-high`, `gka-policy-violation`. CLI:
  ```bash
  aws cloudwatch put-metric-alarm --alarm-name gka-intervention-rate-high \
    --namespace GovernedKnowledgeAssistant --metric-name GuardrailInterventionRate --statistic Average \
    --period 60 --evaluation-periods 3 --datapoints-to-alarm 2 --threshold 0.2 \
    --comparison-operator GreaterThanThreshold --treat-missing-data notBreaching
  ```
- **SNS topic.** Console: **SNS → Topics → Create topic → Standard** `gka-pages` → **Create subscription → Email**. CLI: `aws sns create-topic --name gka-pages`; `aws sns subscribe --topic-arn <arn> --protocol email --notification-endpoint you@example.com`.
- **EventBridge rule and remediation Lambda.** Console: **EventBridge → Rules → Create rule → Event pattern** `{"source":["aws.cloudwatch"],"detail-type":["CloudWatch Alarm State Change"],"detail":{"state":{"value":["ALARM"]},"alarmName":[{"prefix":"gka-"}]}}` → target the Lambda. CLI:
  ```bash
  aws events put-rule --name gka-alarm-to-remediation --event-pattern file://alarm_pattern.json
  aws events put-targets --rule gka-alarm-to-remediation --targets Id=1,Arn=<lambda-arn>
  aws lambda add-permission --function-name gka-remediate --statement-id eb \
    --action lambda:InvokeFunction --principal events.amazonaws.com --source-arn <rule-arn>
  ```
- **Weekly fairness schedule.** Console: **EventBridge → Scheduler → Create schedule** → recurring, rate expression `rate(7 days)` → target the CodeBuild project or a Lambda that runs `fairness.py` → execution role. CLI:
  ```bash
  aws scheduler create-schedule --name gka-weekly-fairness \
    --schedule-expression "rate(7 days)" --flexible-time-window Mode=OFF \
    --target '{"Arn":"<target-arn>","RoleArn":"<scheduler-role-arn>"}'
  ```
  Flags: verify with `aws scheduler create-schedule help`. Disable the schedule between sessions.
- **CloudTrail data events (drill only).** Console: **CloudTrail → Trails → gka-trail → Data events → Edit** → S3 (raw bucket only) and DynamoDB (vault table). CLI: `aws cloudtrail put-event-selectors --trail-name gka-trail --advanced-event-selectors file://selectors.json` (verify with help). Remove after the drill.

#### Implementation checklist
1. Emit `policy_violation` events. Create the metric filter, alarms, SNS topic, rule, and remediation Lambda with its tight role.
2. Test the Lambda with a sample alarm event, then force each alarm with `aws cloudwatch set-alarm-state --alarm-name <name> --state-value ALARM --state-reason test`. Confirm the SSM parameter changes and the next answer logs the new version.
3. Create the weekly fairness schedule. Trigger it once manually.
4. Inject the three failures and record each outcome.
5. Run the P2 negative tests with everything on: egress timeout, `AccessDenied` from outside the VPC, an unexpected role's `GetItem` on the vault alarming, a Converse call to a non-approved model ID failing with `AccessDeniedException`.
6. Run the ten-minute audit drill with a colleague or a script that picks a random `request_id`. Time it.
7. Write the ADRs. Finalize the design note.

**Checkpoint:** Why does the remediation Lambda switch a pointer instead of editing the prompt? What would a second approved strict guardrail version need so the switch is still safe?

**ADR deliverable:** alarm-driven remediation versus manual runbook; pointer switch versus edit; scheduled fairness run as the Bedrock form of bias drift versus SageMaker Model Monitor; CloudTrail data events only during the drill.

---

### Milestone 8 — Cleanup and teardown

**Exam skills:** 3.2.1, 3.3.3
**AWS cost:** stops the meter

#### Why this matters — a concrete scenario
This is the project with the most standing charges in the whole Domain 3 set. Six interface endpoints across two AZs bill every hour, the KB vector store may bill by the hour, Macie bills for scans, invocation logging writes full prompts to a log group nobody reads, KMS keys bill monthly, and every alarm and custom metric has a monthly charge. A forgotten sandbox is the biggest risk in the plan.

#### How it works
```
order matters:
  1. stop the writers     : disable invocation logging, EventBridge schedule, CodeBuild triggers, CloudTrail data events
  2. delete the consumers : alarms, rule, SNS topic, Lambdas, API, usage plan
  3. delete the network   : interface endpoints first, then gateway endpoints, then subnets and VPC
  4. delete the data      : empty buckets, then buckets; KB and vector store; vault table; Glue database
  5. delete the keys last : schedule KMS key deletion (7 to 30 day waiting period, irreversible)
  6. verify               : list every resource type in the Region; check Cost Explorer next day
```
Deleting the key last matters: logs, vault and buckets cannot be read or cleanly deleted afterwards if you do it first.

#### What changes
| File | What changes |
|---|---|
| `docs/adr/` | Final: one ADR per control, each pointing to the test that proves it |
| `docs/design-note.md` | Final |
| `docs/audit-drill.md` | Kept |
| AWS | Everything removed |

#### AWS resources
- **Disable invocation logging.** Console: **Bedrock → Settings → Model invocation logging → Disable**. CLI: `aws bedrock delete-model-invocation-logging-configuration`.
- **Disable and delete schedulers and triggers.** Console: **EventBridge → Scheduler → Schedules → Delete**; **CodeBuild → project → Delete**. CLI: `aws scheduler delete-schedule --name gka-weekly-fairness`; `aws codebuild delete-project --name gka-release`.
- **Delete the stack.** `cdk destroy --all` for what CDK created. Console-created resources (the KB, the guardrail, the prompt, Macie jobs) are deleted by hand: Console **Bedrock → Knowledge bases / Guardrails / Prompt management → Delete**; CLI `aws bedrock-agent delete-knowledge-base --knowledge-base-id <id>`, `aws bedrock delete-guardrail --guardrail-identifier <id>`, `aws bedrock-agent delete-prompt --prompt-identifier <id>` (verify each with help).
- **Macie.** Console: **Amazon Macie → Settings → Disable Macie**. CLI: `aws macie2 disable-macie`.
- **Interface endpoints.** Console: **VPC → Endpoints → select → Actions → Delete VPC endpoints**. CLI: `scripts/endpoints_down.sh` (wraps `aws ec2 delete-vpc-endpoints --vpc-endpoint-ids ...`).
- **Buckets.** Console: **S3 → bucket → Empty → Delete** (versioned buckets need all versions removed). CLI: `aws s3 rm s3://<bucket> --recursive` then `aws s3api delete-bucket --bucket <bucket>`.
- **Log groups.** Console: **CloudWatch → Logs → Log groups → Actions → Delete**. CLI: `aws logs delete-log-group --log-group-name /gka/invocations` (and `/gka/decisions`).
- **Model card.** Console: **SageMaker AI → Governance → Model cards → Delete**. CLI: `aws sagemaker delete-model-card --model-card-name gka-assistant`.
- **KMS key (last).** Console: **KMS → Customer managed keys → Key actions → Schedule key deletion** (7 to 30 days). CLI: `aws kms schedule-key-deletion --key-id <key-id> --pending-window-in-days 7`.
- **Remove IAM.** The deny policy, the test roles and the re-id role.

#### Implementation checklist
1. Run the order above. Do not skip step 1: invocation logging is the quiet cost.
2. Verify nothing remains: `aws resourcegroupstaggingapi get-resources --tag-filters Key=project,Values=gka` if you tagged everything in M3 (tag everything at creation), plus a manual check of endpoints, NAT gateways (there should be none), log groups and KMS keys.
3. Check Cost Explorer the next day for stray charges.
4. Finish the ADRs. Keep `docs/design-note.md` and `docs/audit-drill.md`. Exam scenarios resemble a design note more than a deployed system.
5. Never commit `.env`, API keys, or account ids.

---

## Definition of done

The capstone is done when the **joined** system satisfies the three source projects' checks together, not each alone.

**Safety (P1)**
- [ ] A request with no `question`, or one over the limit, gets a 400 from API Gateway, and no Lambda invocation appears in CloudWatch Logs.
- [ ] A prompt containing a test card number is blocked by the pre-filter, and the model invocation count for that request is zero.
- [ ] A role-play jailbreak and the poisoned-document injection are both blocked, and the log line names the layer that caught each.
- [ ] A question not in the corpus returns the fallback with `handoff: true` and the `AnswerConfidence` metric records it.
- [ ] Every successful response validates against the response JSON Schema and exposes only the four public fields.

**Privacy and network (P2)**
- [ ] `aws ec2 describe-route-tables` for the project VPC shows no route to an internet or NAT gateway, and the assistant still answers. The egress test times out and its output is saved.
- [ ] `aws s3 cp` against the raw bucket from outside the VPC returns `AccessDenied`; a KB ingestion job on the clean bucket still completes.
- [ ] A Macie job on the clean bucket reports zero findings for the identifiers the raw bucket job found.
- [ ] A regex search for the synthetic names and employee IDs in the model invocation log group returns no matches after the 30-question run.
- [ ] A question about a named person returns an answer about the right pseudonym; with the re-identification role the same call returns the real (synthetic) name, without it it does not.
- [ ] Every bucket, the vault table, the KB and each log group report the project CMK as their key.

**Audit and governance (P3)**
- [ ] Given any `request_id`, one saved Logs Insights query returns the decision log line, and a second returns the matching invocation record with the full input and output.
- [ ] In a sample of 20 answers, every citation resolves to a Glue Data Catalog entry with owner, classification and version.
- [ ] A Converse call from the app role without the approved guardrail fails with `AccessDeniedException`; with it, succeeds. A call to a non-approved model ID fails the same way.
- [ ] The SageMaker AI model card lists the current prompt and guardrail versions and the latest evaluation results; its version history matches the releases.
- [ ] A prompt with a fairness gap above the threshold, or lower judge scores than production, fails the build with a readable report. A drop in adversarial block rate fails it too.
- [ ] A burst of jailbreak attempts moves the intervention alarm to ALARM, and within minutes the active guardrail version in SSM is the strict one, with an SNS message and a CloudTrail record.
- [ ] A confidence or fairness alarm repins the previous prompt version automatically, and the next answer logs the old version.
- [ ] The weekly scheduled fairness evaluation runs once and publishes `FairnessGap`.
- [ ] The written policy has a control and a passing test for every rule.
- [ ] You completed the ten-minute audit drill.

**Habit and teardown**
- [ ] There is one ADR per control (risk, control chosen, alternative rejected, why), each linking the test that proves it.
- [ ] The design note records what broke at the seams when the layers were joined.
- [ ] The latency added by the safety layers is within the agreed budget, or the design note explains the decision.
- [ ] M8 teardown completed; no endpoints, Macie sessions, log groups, schedules or non-pending KMS keys remain.

---

## Cost, Region, and account notes

- **Use a sandbox account** and delete or empty it at the end. Set the Budgets alert before any other work (M1).
- **Interface endpoints bill per AZ per hour, even idle**, plus per GB. Six interface endpoints x two AZs = 12 endpoint-hours per hour. Delete them between sessions (`scripts/endpoints_down.sh`), or use one AZ. Gateway endpoints (S3, DynamoDB) are free. Check the PrivateLink pricing page for your Region. No NAT gateway, ever.
- **Macie** bills per bucket monitored and per byte inspected. The free trial does not cover jobs you create. Run one-time jobs on small sets and disable Macie when done.
- **KMS:** monthly fee per CMK, plus billed requests; Bucket Keys cut request volume. HMAC `GenerateMac` calls bill per request. Key deletion has a 7 to 30 day waiting period and is irreversible for the data it encrypted.
- **Vector store:** avoid OpenSearch Serverless (minimum OCU charge every hour). Managed KB or S3 Vectors for the lab. Delete the KB when you stop.
- **Evaluation jobs** bill tokens for the evaluated model and the judge. Cheap model, short answers, full set at promotion only. Never schedule the adversarial or quality suite on a timer; the weekly **fairness** schedule is the only scheduled job and runs a small set.
- **Comprehend** PII and toxicity are billed per unit with a per-request minimum, so short questions still pay the minimum. Toxicity detection is English only and in fewer Regions; the prompt safety classifier is closed to new customers (not used).
- **Guardrails** bill per text unit per enabled policy; contextual grounding also bills for the source text, so long chunks multiply the cost. **Guardrail trace stays disabled** in the deployed stage.
- **CloudTrail** management events in the first trail are free; **data events** are billed per event and grow fast. Enable them for the raw bucket and the vault table only during the drill. CloudTrail Lake is not needed.
- **CloudWatch Logs** bills per GB ingested. Invocation logging writes every full prompt and answer: set retention, keep the corpus small, delete the log groups at the end. Custom metrics and alarms have monthly charges.
- **Invocation logs hold the text the model received.** With M4 in place that is pseudonymized text. Guardrail masking only changes the API response, so the log groups still need a CMK, tight IAM and retention. Synthetic data only.
- **Region:** Managed KBs, S3 Vectors, specific models, Comprehend PII/toxicity, evaluation jobs, Prompt Management and Macie are not in every Region. Check in M1; keep all resources in one Region so the endpoints apply.
- **Classic Bedrock Agents is closed to new customers.** If you add an agent as a stretch, use AgentCore and its observability for traces.
- **Expected spend:** a few days of lab with endpoints deleted overnight, one small Macie job, a few dollars of model and judge tokens, plus small log, metric, alarm and KMS charges: low tens of dollars, mostly endpoint hours. Largest risks: endpoints left up over a weekend, invocation logging left on in a busy account, broad CloudTrail data events, rerunning evaluation jobs on large sets. Disable the release pipeline and the schedule between sessions.
- Never commit `.env`, API keys, or account ids.

---

## Stretch ideas (from the guide)

Per-prompt-version cost and latency dashboard (toward Domain 4), test whether prompt caching changes cost without changing judge scores; the 30-question set as a nightly regression suite with a drift alarm (toward Domain 5), AgentCore Evaluations for an agent version; AWS Config rules that flag a log group without a KMS key or retention; a business data catalog with lineage (SageMaker Unified Studio, formerly DataZone) compared with the Glue source registry; decision logs exported to S3 and queried with Athena for a monthly compliance report; the P1 human review lane (Step Functions `waitForTaskToken`, SQS) for borderline requests.

---

## Concept docs I suggest we write as we go

- `capstone_seams_checklist.md` (before M3): what breaks when a working local layer moves into the VPC (endpoints per call, DNS, SG rules, bucket exemptions)
- `adr_habit_for_domain3.md` (before M1): risk, control, rejected alternative, why, with three worked examples
- `why_redact_before_indexing.md` (before M4): vector store, retrieval logs, invocation logs, and what a guardrail changes (and does not)
- `joined_audit_trail.md` (before M5): invocation log, decision log, CloudTrail and the catalog, and which question each answers
- `release_gate_and_scheduled_drift.md` (before M6): candidate versus production, and the weekly fairness run as bias drift on Bedrock

Reuse the concept docs from the source plans where they exist (`anatomy_of_a_guardrail.md`, `vpc_endpoints_and_privatelink.md`, `the_three_kinds_of_logs.md`, `alarm_driven_remediation.md`).
