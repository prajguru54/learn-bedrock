# Plan: Domain 3 / Project 3 — governed-assistant

**Status:** Draft. No code or AWS resources created. Awaiting approval to start M1.  
**Study guide source:** `docs/domain/aip-c01-domain3-study-guide.html` → "Project 3: An auditable, governed assistant"  
**Build after:** Chapters 3 and 4 (Tasks 3.3 and 3.4)  
**Format reference:** `.claude/plans/domain2-project1-support-triage-agent.md`, `.claude/plans/domain2-project2-streaming-routed-api.md`  
**Effort (study guide):** ~2 weeks part-time. M1–M4 give an auditable assistant that runs locally. M5–M9 add enforcement, release gates, remediation and the audit drill. Stop at any milestone once it has taught you what you needed, and keep the design note.

---

## Decisions (proposed defaults — change any before M1)

| # | Question | Default |
|---|---|---|
| 1 | Region | `ap-southeast-2`, same as Domain 1 and 2 projects. **M1 preflight** confirms Prompt Management, Bedrock model evaluation jobs, your judge model, and Knowledge Bases are offered there. If evaluation jobs are missing, run the quality job in a Region that has them and note the cross-Region data movement in the design note. |
| 2 | IaC | CDK (Python), same as the other projects. Resources are first created by hand (Console + CLI) in M2–M9, codified at the end of M9 and again in M10 cleanup (`cdk destroy`). |
| 3 | Python | 3.12 (Lambda runtime match). |
| 4 | Compute | FastAPI in a Docker image on Lambda with the Lambda Web Adapter (the guide default). Same image can move to ECS Fargate later. Run locally with `uvicorn` for M3–M4. |
| 5 | Interface | FastAPI `/ask` and `/feedback`. No UI beyond a curl script and a minimal HTML page if you want one. |
| 6 | Model and judge | Small cheap model for answers, a different small model as judge. Pick in M1 after the Region preflight. Short answers, `maxTokens` cap on every call. |
| 7 | Relation to Project 1 (Domain 3) | The guardrail here is **built fresh** in this project. Reuse the ideas (layered filters, versions, a red-team set) but do not import or copy files from the safety-gateway project (AGENTS.md: projects are independent). Same rule for any Domain 1 prompt loader or Domain 2 Converse wrapper: copy if you want it, never import. |
| 8 | Active versions | One SSM Parameter Store parameter (`/governed-assistant/active`) holds `{prompt_version, guardrail_version}`. Remediation edits the parameter, never the prompt or guardrail. |
| 9 | Tests | Unit tests for confidence scoring, fairness-gap calculation, compliance check and remediation routing (no AWS needed). Everything else is proven by the repeatable checks in each milestone. |
| 10 | Data | Synthetic policy documents and synthetic applicants **only**. Invocation logs hold full prompts, so no real personal data touches this project. |

---

## Problem statement

A consumer lender wants an assistant that helps loan officers answer questions about lending policy and explain decisions to applicants. Compliance has two worries and the head of risk has two rules:

1. A regulator can ask, **months later**, why the assistant told a specific applicant something. The firm must answer with evidence, not a reconstruction.
2. The firm must show the assistant does not treat applicants differently because of a protected attribute (gender, age, ethnicity), and must keep showing it **after every change**.
3. No team may call a model without the approved guardrail.
4. Nobody should learn about a policy breach by reading a weekly report.

**Goal:** An assistant with these properties, enforced in infrastructure and not in convention:

- Every answer has a `request_id`. From that ID alone you can retrieve prompt version, model ID, guardrail ID and version, retrieved source IDs with catalog entries, the full model input and output, and the caller identity.
- Every source document is registered in the AWS Glue Data Catalog with owner, classification, effective date and version. The same metadata appears in the citations the user sees.
- The user sees the evidence and a confidence label. Low-confidence answers say so and offer a human handoff.
- A model card is generated from code in the release pipeline: intended use, limitations, evaluation results, exact prompt and guardrail versions.
- No prompt version reaches production unless it passes a quality evaluation and a counterfactual fairness test, compared against the current version.
- Any model call without the approved guardrail is denied by IAM.
- A spike in guardrail interventions, a fairness metric outside its band, or a logged policy violation triggers an automated response within minutes: roll back the prompt version, switch to the strict guardrail version, or page a person.

Exam framing: "a financial services company must demonstrate to auditors" and "detect bias drift and respond automatically with the least operational overhead". Rewarded answers are managed services wired together: invocation logging and CloudTrail for evidence, Glue Data Catalog for attribution, SageMaker AI model cards for documentation, Bedrock evaluations for LLM-as-a-judge, CloudWatch alarms plus EventBridge for remediation.

---

## Exam skills practiced

| Skill | Description | Where practiced |
|---|---|---|
| 3.3.1 | Model card generated from code, decision logs in CloudWatch Logs, lineage for sources | M1, M2, M3, M7 |
| 3.3.2 | Sources in the Glue Data Catalog, metadata tags carried into citations, CloudTrail audit logging | M2, M3 |
| 3.3.3 | Enforced guardrail and a written policy that maps to testable controls | M1, M5 |
| 3.3.4 | Alarms on misuse, drift and policy violations; automated remediation; token-level redaction; response logging | M8, M9 |
| 3.4.1 | Citations and a confidence signal shown to the user; confidence metrics in CloudWatch; flow and agent traces | M4 (traces: optional, reading) |
| 3.4.2 | Counterfactual fairness tests, LLM-as-a-judge evaluation jobs, A/B comparison of prompt versions | M6 |
| 3.4.3 | Policy-derived guardrails, documented limitations, Lambda compliance check in the release path | M1, M5, M7 |

Not built here (reading or paper): SageMaker Model Monitor / Clarify bias drift (the Bedrock version is the scheduled fairness evaluation in M8), AWS Audit Manager (closed to new customers; map controls to Config conformance packs on paper), Lake Formation column security, Bedrock Flows traces (only if you add a flow for the A/B split), AgentCore Observability (only if you add an agent).

---

## Architecture

```
                                 ┌──────────── request path ────────────┐
Loan officer ──POST /ask──► FastAPI service (Lambda container or local)
                              │ 1. read SSM /governed-assistant/active  → {prompt_v, guardrail_v}
                              │ 2. get_prompt(pinned version)           → Prompt Management
                              │ 3. retrieve                             → Knowledge Base ─► S3 (tagged, .metadata.json)
                              │ 4. lookup source_id per chunk           → Glue Data Catalog (owner, class., date, version)
                              │ 5. converse + guardrailConfig + maxTokens + requestMetadata{request_id,prompt_version}
                              │ 6. decision log line (JSON) + AnswerConfidence metric
                              ▼
                         answer + citations(with catalog metadata) + confidence label (+ handoff if low)

 Evidence plane (Bedrock/AWS write these on their own):
   Bedrock model invocation logging ──► CloudWatch Logs "invocation" (KMS) (+ S3 for long retention)
   CloudTrail trail ──► trail bucket (who changed IAM/guardrail/SSM/prompt)
   App decision log ──► CloudWatch Logs "decision" (KMS)  ← the index, joined by request_id

 Enforcement:   IAM deny on bedrock:InvokeModel*/Converse* unless bedrock:GuardrailIdentifier = approved ARN:version

 Release path:  PR (new prompt version) ─► CodeBuild
                   ├─ quality eval (Bedrock evaluation job, judge model) ─┐
                   ├─ fairness test (counterfactual pairs)                ├─► gate: pass AND not worse than current?
                   └─ compliance Lambda (guardrail, model, card fields)   ┘        │ yes                    │ no
                                                                      create/update model card        fail build + report
                                                                      repin SSM parameter

 Remediation:   decision log ─ metric filter ─┐
                custom metrics (confidence, fairness gap, intervention rate) ─► CloudWatch alarms
                                                                      │ state change
                                                                  EventBridge rule ─► Remediation Lambda
                                                                      ├─ confidence/fairness alarm → repin previous prompt version
                                                                      ├─ intervention spike        → switch to strict guardrail version
                                                                      └─ always                    → SNS page + own decision log line
```

Three key decisions: (1) **two logs**: the invocation log is complete but you cannot add fields; the decision log is small, structured, yours, and joined by `request_id`. (2) **Active versions are configuration**: remediation moves a pointer between approved immutable versions, which is fast, reversible and recorded by CloudTrail. (3) **The guardrail is enforced in IAM**, so a forgotten `guardrailConfig` fails loudly.

---

## Repo layout (follows AGENTS.md)

```
governed-assistant/
├── pyproject.toml / uv.lock / .python-version / .venv/
├── src/governed_assistant/
│   ├── app.py              ← FastAPI: /ask, /feedback
│   ├── config.py           ← reads SSM active versions (cached ~30s)
│   ├── prompts.py          ← get_prompt(version) from Prompt Management
│   ├── retrieval.py        ← KB retrieve + Glue catalog lookup per chunk
│   ├── confidence.py       ← combine retrieval score + grounding score → label
│   ├── decision_log.py     ← one structured JSON line per request / remediation
│   ├── telemetry.py        ← put_metric_data wrappers
│   ├── models.py
│   └── lambdas/
│       ├── compliance_check.py   ← release-path policy check
│       └── remediate.py          ← alarm → repin / switch guardrail / SNS
├── evals/
│   ├── qa_set.jsonl              ← 30 questions with reference answers
│   ├── fairness_scenarios.json   ← 20 applicant scenarios x attribute variants
│   ├── fairness.py               ← counterfactual runner, gap metric
│   ├── run_quality_eval.py       ← starts/polls the Bedrock evaluation job
│   └── compare.py                ← candidate vs production report
├── governance/
│   ├── responsible_ai_policy.md  ← rule → control → test table
│   ├── model_card_template.json
│   └── build_model_card.py       ← create/update_model_card + PDF export
├── scripts/                      ← seed_sources.py, ask.py, drill.py, jailbreak_burst.py
├── data/sources/                 ← 10–15 synthetic policy docs + .metadata.json sidecars
├── tests/                        ← test_confidence.py, test_fairness_gap.py, test_compliance.py, test_remediate.py
├── buildspec.yml
├── infra/                        ← CDK (Python)
├── Dockerfile
├── docs/design-note.md, docs/ab-note.md, docs/audit-drill.md
└── README.md
```

---

## Tech stack

| Piece | Choice | Why |
|---|---|---|
| Interface | FastAPI `/ask`, `/feedback` | One process you can trace and test |
| Hosting | Lambda container image + Lambda Web Adapter (ECS Fargate is the swap-in) | Governance lesson is independent of compute; image is portable |
| Prompts | Bedrock Prompt Management, numbered versions; active version in SSM parameter | Immutable versions = audit trail and rollback target |
| Retrieval | Bedrock Knowledge Base over S3, `.metadata.json` per doc with `source_id`, owner, classification, version | Metadata survives chunking, so each chunk names its source |
| Catalog / lineage | Glue Data Catalog: database `lending_assistant`, source registry table, table parameters, resource tags | Managed register owned by data governance, not the app |
| Safety | Bedrock guardrail, two published versions (standard, strict) + IAM deny on `bedrock:GuardrailIdentifier` | Versions make it switchable, IAM makes it mandatory |
| Evidence | Invocation logging (CloudWatch + S3), decision log group, CloudTrail trail, KMS on both log groups | Full record + index + who-changed-what |
| Documentation | SageMaker AI model cards via Boto3, PDF export | Versioned, approval-status record auditors recognize |
| Evaluation | Bedrock model evaluation jobs (LLM-as-a-judge) + custom counterfactual script | Managed quality metrics, a fairness number you control |
| Monitoring | Custom metrics, metric filters, alarms, EventBridge rule, remediation Lambda, SNS | Managed answer to "detect and respond without manual review" |
| Release checks | CodeBuild running eval, fairness and compliance Lambda | Governance in the path of every change |

---

## Milestones

Numbering is compressed from the study guide's 10 steps. Mapping: M1 = guide step 1, M2 = step 2, M3 = step 3, M4 = step 4, M5 = step 5, M6 = steps 6+7, M7 = step 8, M8 = step 9, M9 = step 10, M10 = cleanup.

### Milestone 1 — Policy first, then controls, plus preflight
**Exam skills:** 3.3.1, 3.3.3, 3.4.3  
**AWS cost:** $0

#### Why this matters — a concrete scenario
Six months in, an auditor asks "what stops this assistant deciding credit?" If the answer is "we told it in the prompt", you fail. If you can show a policy line, the control that enforces it (an IAM condition, a guardrail denied topic) and the test that proves it, you pass. Writing the table first means every later milestone fills in one row instead of inventing governance afterwards.

#### How it works
```
governance/responsible_ai_policy.md — rule → control → test

Rule                                   Control                              Test (milestone)
-------------------------------------  -----------------------------------  ---------------------------
Never decides credit                   guardrail denied topic               red-team prompt blocked (M5)
No call without approved guardrail     IAM deny on GuardrailIdentifier      Converse w/o guardrail = AccessDenied (M5)
Min confidence 0.6 for unassisted      confidence.py + threshold            out-of-corpus question → handoff (M4)
Keep evidence 13 months                log group retention + S3 lifecycle   describe-log-groups shows retention (M3)
No protected-attribute disparity       fairness gate in release path        biased prompt fails build (M7, M9)
Every source has owner+classification  Glue registry + compliance check     citation resolves to catalog (M2)
```
Rows start empty in the "Test" column; milestones fill them in.

#### What changes
| File | What changes |
|---|---|
| `governance/responsible_ai_policy.md` | New. Intended use, out-of-scope uses, protected attributes, confidence threshold, retention period, rule/control/test table |
| `docs/design-note.md` | New. Region, models, judge, thresholds (fairness gap band, intervention rate), two-log decision |
| `pyproject.toml` | `uv init`, `uv add boto3 fastapi uvicorn pydantic` |

#### Implementation checklist
1. Create project folder, pin Python 3.12, `uv sync`.
2. Preflight (Console: **Bedrock → Model access / Model catalog**, **Bedrock → Evaluations**, **Bedrock → Prompt management**; CLI below). Confirm answer model, judge model and embedding model are enabled.
   ```bash
   export AWS_REGION=ap-southeast-2
   aws bedrock list-foundation-models --query 'modelSummaries[].modelId' --output text
   aws bedrock list-evaluation-jobs --max-items 1        # verify with help: confirms the service is reachable
   aws bedrock-agent list-prompts --max-results 1
   ```
3. Write the policy with units (confidence threshold, retention months, fairness gap threshold).
4. Create `docs/design-note.md`; note which controls are IAM (cannot be bypassed by the app) versus app code.

**Checkpoint:** Why is a rule enforced by an IAM condition stronger audit evidence than the same rule in the system prompt?

---

### Milestone 2 — Sources and the catalog
**Exam skills:** 3.3.1, 3.3.2  
**AWS cost:** pennies (S3, Glue catalog storage free at this scale, KB vector store: check pricing of the store you choose and delete at the end)

#### Why this matters — a concrete scenario
A loan officer cites "the hardship policy" to an applicant. Three months later compliance finds that document was superseded. Without a registry you cannot say which version the assistant saw. With a Glue catalog row (`source_id`, owner, classification, effective date, version) and the same ID stamped in each chunk's metadata, every answer points to an exact source version.

#### How it works
```
data/sources/hardship-policy.md
data/sources/hardship-policy.md.metadata.json   {"metadataAttributes":{"source_id":"POL-017","owner":"credit-policy","classification":"internal","version":"3"}}
        │ sync
        ▼
Knowledge Base chunk ── metadata {source_id: POL-017, ...} ─┐
                                                            ▼
Glue: lending_assistant.source_registry  row POL-017 → owner, classification, effective_date, version
retrieve("hardship?") → chunks → for each chunk.source_id → glue.get_table / registry lookup → citation
```
Registry design choice: one table with one row per source (queryable in Athena), versus one Glue table per source (table parameters hold metadata). Default here: a registry table whose rows you write via the `source_registry` table over an S3 CSV, plus resource tags on the S3 prefix. Pick one and record it in the design note.

#### What changes
| File | What changes |
|---|---|
| `data/sources/*.md` + `*.metadata.json` | New. 10–15 synthetic policy docs and sidecars |
| `scripts/seed_sources.py` | New. Uploads docs, writes registry rows, tags objects |
| `src/.../retrieval.py` | New. `retrieve()` returns chunks joined to catalog entries |
| AWS | S3 bucket, Glue database + table, Knowledge Base + data source |

#### AWS resources
**S3 bucket and sources**
- Console: **Services → S3 → Create bucket → Bucket name** `governed-assistant-sources-<account-suffix>` → **Block all public access** on → **Default encryption** SSE-S3 (or KMS) → Create. Open the bucket → **Upload** the docs and sidecars under prefix `sources/`.
- CLI:
  ```bash
  BUCKET=governed-assistant-sources-<account-suffix>
  aws s3api create-bucket --bucket $BUCKET --region ap-southeast-2 \
    --create-bucket-configuration LocationConstraint=ap-southeast-2
  aws s3 sync data/sources/ s3://$BUCKET/sources/
  ```

**Glue database and registry table**
- Console: **Services → AWS Glue → Data Catalog → Databases → Add database → Name** `lending_assistant` → Create. Then **Tables → Add table → Name** `source_registry` → database `lending_assistant` → **Data store: S3**, path `s3://$BUCKET/registry/` → **Data format: CSV** → add columns `source_id, title, owner, classification, effective_date, version, s3_uri` as strings → Create.
- CLI:
  ```bash
  aws glue create-database --database-input '{"Name":"lending_assistant"}'
  aws glue create-table --database-name lending_assistant --table-input '{
    "Name":"source_registry","TableType":"EXTERNAL_TABLE",
    "Parameters":{"classification":"csv","skip.header.line.count":"1"},
    "StorageDescriptor":{
      "Columns":[{"Name":"source_id","Type":"string"},{"Name":"title","Type":"string"},
                 {"Name":"owner","Type":"string"},{"Name":"classification","Type":"string"},
                 {"Name":"effective_date","Type":"string"},{"Name":"version","Type":"string"},
                 {"Name":"s3_uri","Type":"string"}],
      "Location":"s3://'$BUCKET'/registry/",
      "InputFormat":"org.apache.hadoop.mapred.TextInputFormat",
      "OutputFormat":"org.apache.hadoop.hive.ql.io.HiveIgnoreKeyTextOutputFormat",
      "SerdeInfo":{"SerializationLibrary":"org.apache.hadoop.hive.serde2.lazy.LazySimpleSerDe","Parameters":{"field.delim":","}}}}'
  ```
  (Optional: add a Glue crawler over `s3://$BUCKET/sources/` and compare what it infers with your hand-written registry.)

**Knowledge Base**
- Console: **Services → Amazon Bedrock → Knowledge Bases → Create knowledge base with vector store** → name `lending-policy-kb` → data source S3 `s3://$BUCKET/sources/` → embeddings model (enabled in M1) → vector store (quick create) → Create → **Sync**.
- CLI: `aws bedrock-agent create-knowledge-base ...`, `create-data-source ...`, `start-ingestion-job ...` (verify flags with `help`; vector store configuration JSON is long, easiest to create by Console first and read back with `aws bedrock-agent get-knowledge-base`).

#### Implementation checklist
1. Write 10–15 synthetic policy docs (hardship, income verification, adverse action notice wording, etc.). No real data.
2. Write sidecars with `source_id`, `owner`, `classification`, `version`.
3. Create bucket, Glue database/table, registry CSV upload, KB, sync.
4. `retrieval.py`: after `bedrock-agent-runtime.retrieve`, look up each `source_id` (Athena `SELECT`, or read the registry CSV through Glue-described location; keep a small cache).
5. Test: retrieve for 5 questions; assert every chunk's `source_id` resolves to a catalog entry.

**Checkpoint:** Why is the registry in Glue (owned by data governance) and not a JSON file inside the app?

---

### Milestone 3 — Evidence on before features
**Exam skills:** 3.3.1, 3.3.2  
**AWS cost:** CloudWatch Logs ingestion per GB, KMS key monthly fee, CloudTrail first management trail free. Set retention now.

#### Why this matters — a concrete scenario
A regulator asks about an answer from March. Turning logging on after the first incident means the evidence you need does not exist. This milestone turns logging on **before** `/ask` exists, then proves one question can be found in both logs by `request_id`.

#### How it works
```
POST /ask → request_id = uuid4
  converse(..., requestMetadata={"request_id": rid, "prompt_version": "3"})
        │ Bedrock writes (on its own, account-level setting)
        ▼ invocation log: full prompt, response, modelId, guardrail, requestMetadata, caller identity
  app writes decision log (JSON):
     {request_id, ts, caller, prompt_version, model_id, guardrail_id, guardrail_version,
      source_ids[], confidence, intervened, bedrock_request_id}

Logs Insights (decision):   fields @timestamp, request_id, prompt_version | filter request_id = "..."
Logs Insights (invocation): filter requestMetadata.request_id = "..."     (verify field names in your own log)
```
Note: guardrail PII masking only changes the API response; **the invocation log keeps the original text**. That is why both log groups need a KMS key, tight IAM and a retention period.

#### What changes
| File | What changes |
|---|---|
| `src/.../app.py` | New. `/ask` with guardrail, `maxTokens`, `requestMetadata` |
| `src/.../decision_log.py` | New. Structured JSON log line |
| `src/.../prompts.py`, `config.py` | New. Pinned prompt version from Prompt Management; active versions from SSM |
| AWS | KMS key, 2 log groups, invocation logging config, CloudTrail trail + bucket, guardrail (first draft), prompt + version 1, SSM parameter |

#### AWS resources
**KMS key and log groups**
- Console: **Services → KMS → Customer managed keys → Create key → Symmetric → Alias** `governed-assistant-logs` → key policy allowing `logs.ap-southeast-2.amazonaws.com` to use it (add the CloudWatch Logs service principal statement). Then **CloudWatch → Logs → Log groups → Create log group** `/governed-assistant/invocations` → **Retention setting** (e.g. 13 months) → **KMS key ARN** → Create. Repeat for `/governed-assistant/decisions`.
- CLI:
  ```bash
  KEY_ARN=$(aws kms create-key --description "governed-assistant logs" --query KeyMetadata.Arn --output text)
  aws kms create-alias --alias-name alias/governed-assistant-logs --target-key-id $KEY_ARN
  # add the logs service principal to the key policy: aws kms put-key-policy ... (verify with help)
  aws logs create-log-group --log-group-name /governed-assistant/invocations --kms-key-id $KEY_ARN
  aws logs put-retention-policy --log-group-name /governed-assistant/invocations --retention-in-days 400
  aws logs create-log-group --log-group-name /governed-assistant/decisions --kms-key-id $KEY_ARN
  aws logs put-retention-policy --log-group-name /governed-assistant/decisions --retention-in-days 400
  ```

**Model invocation logging**
- Console: **Amazon Bedrock → Settings → Model invocation logging → Enable** → destinations **CloudWatch Logs** (log group above, service role) and **S3** (bucket for long retention) → Save.
- CLI (needs a role Bedrock can assume to write to the log group):
  ```bash
  aws bedrock put-model-invocation-logging-configuration --logging-config '{
    "cloudWatchConfig":{"logGroupName":"/governed-assistant/invocations","roleArn":"<logging-role-arn>"},
    "textDataDeliveryEnabled":true}'          # verify with help for exact field names
  aws bedrock get-model-invocation-logging-configuration
  ```

**CloudTrail trail** (skip if the account already has one)
- Console: **CloudTrail → Trails → Create trail → Trail name** `governed-assistant-trail` → new S3 bucket → **Management events: Read + Write** → leave data events off → Create.
- CLI:
  ```bash
  aws cloudtrail create-trail --name governed-assistant-trail --s3-bucket-name <trail-bucket> --is-multi-region-trail
  aws cloudtrail start-logging --name governed-assistant-trail
  ```
  Bucket policy for CloudTrail is required first (the Console adds it for you; via CLI add it yourself).

**Draft guardrail (version 1 only; versions published in M5)**
- Console: **Bedrock → Guardrails → Create guardrail** → name `lending-guardrail` → add denied topic "credit decisions", content filters, contextual grounding check, PII filter → **Create version**.
- CLI: `aws bedrock create-guardrail ...` then `aws bedrock create-guardrail-version --guardrail-identifier <id>` (verify flags with `help`).

**Prompt and SSM parameter**
- Console: **Bedrock → Prompt management → Create prompt** → name `lending-answer` → write the system prompt with `{{question}}` and `{{context}}` variables → **Create version**. **Systems Manager → Parameter Store → Create parameter** → name `/governed-assistant/active` → type String → value `{"prompt_version":"1","guardrail_version":"1"}`.
- CLI:
  ```bash
  aws bedrock-agent create-prompt --name lending-answer --variants file://prompt_variant.json   # verify with help
  aws bedrock-agent create-prompt-version --prompt-identifier <prompt-id>
  aws ssm put-parameter --name /governed-assistant/active --type String \
    --value '{"prompt_version":"1","guardrail_version":"1"}'
  ```

#### Implementation checklist
1. Create KMS key, both log groups with retention, enable invocation logging, trail.
2. Create the prompt (v1), the guardrail (v1), the SSM parameter.
3. Build `/ask`: read SSM, load pinned prompt, retrieve, converse with `guardrailConfig`, `maxTokens`, `requestMetadata`; write the decision log line.
4. Save two Logs Insights queries (decision by `request_id`, invocation by `request_id`).
5. Test: ask one question; find it in both logs by `request_id`.

**Checkpoint:** What does the invocation log contain that the decision log does not, and why keep both?

---

### Milestone 4 — Evidence and confidence for the user
**Exam skills:** 3.4.1 (also 3.1.3 idea)  
**AWS cost:** pennies (custom metric)

#### Why this matters — a concrete scenario
A loan officer asks about a policy the corpus does not cover. A fluent but ungrounded answer gets repeated to an applicant. A visible "low confidence, here is a handoff" response stops that, and a `AnswerConfidence` metric lets you notice when the average slides after a prompt change.

#### How it works
```
signals:  top_retrieval_score (0–1)      from KB retrieve
          grounding_score (0–1)          from the guardrail contextual grounding check (guardrail trace)
confidence = min(top_retrieval_score, grounding_score)     ← document your own formula
label:    >= 0.75 high | 0.6–0.75 medium | < 0.6 low  (threshold from policy, M1)
low → answer text: "I am not sure. Source evidence is weak. Handing off to a credit-policy specialist." + handoff_id
response: {answer, citations:[{source_id, title, owner, classification, effective_date, version}], confidence:{score,label}}
metric:   put_metric_data(Namespace=GovernedAssistant, MetricName=AnswerConfidence, Dimensions=[PromptVersion])
```

#### What changes
| File | What changes |
|---|---|
| `src/.../confidence.py` | New. Formula + label, documented |
| `src/.../app.py` | Adds citations with catalog metadata, label, handoff path |
| `src/.../telemetry.py` | New. `AnswerConfidence` metric with `PromptVersion` dimension |
| `tests/test_confidence.py` | New. Boundary cases |

#### Implementation checklist
1. Turn on the guardrail contextual grounding check and read its score from the response trace (`trace` setting in `guardrailConfig`; verify field names).
2. Implement the formula and unit-test the boundaries.
3. Return citations with full catalog metadata, not just IDs.
4. Publish metric (Console to see it: **CloudWatch → Metrics → All metrics → GovernedAssistant → PromptVersion**).
5. Test: an out-of-corpus question returns the low-confidence path and the metric records it.

**Checkpoint:** Why combine retrieval score and grounding score instead of asking the model "how confident are you"?

---

### Milestone 5 — Enforce the guardrail
**Exam skills:** 3.3.3, 3.4.3  
**AWS cost:** guardrail text units; pennies

#### Why this matters — a concrete scenario
A teammate's new script calls `converse` and forgets `guardrailConfig`. Convention ("we always attach it") fails the first time someone is rushed. An IAM deny makes the forgotten parameter an `AccessDeniedException`, so the mistake fails loudly in dev instead of silently in production.

#### How it works
```
App role policy:
  Allow bedrock:InvokeModel, bedrock:Converse, ...         (the model)
  Deny  same actions  Condition:
        StringNotEquals { "bedrock:GuardrailIdentifier": "arn:aws:bedrock:ap-southeast-2:<acct>:guardrail/<id>:<version>" }

converse(...) no guardrailConfig  → AccessDeniedException
converse(..., guardrailConfig={id, version}) → ok
```
Limits to record in the design note: the condition works when the guardrail is in the **same account** as the role; organization-wide enforcement uses Bedrock policies in AWS Organizations or the account-level enforced guardrail setting (check current docs for both). Also decide whether the deny pins one version (strict control, but remediation needs the policy to list both versions) or the guardrail without a version. Default: allow a list of the two approved ARN:version pairs.

#### What changes
| File | What changes |
|---|---|
| IAM policy on app role | Allow + Deny with `bedrock:GuardrailIdentifier` condition |
| Guardrail | Publish **standard** and **strict** versions |
| `governance/responsible_ai_policy.md` | Fill in test column for the guardrail rows |
| `scripts/` | `enforce_check.py`: Converse with and without guardrail from the app role |

#### AWS resources
**Publish two guardrail versions**
- Console: **Bedrock → Guardrails → lending-guardrail → Create version** (standard settings) → edit the working draft to stricter filter strengths and lower grounding threshold → **Create version** again (strict). Note both version numbers.
- CLI:
  ```bash
  aws bedrock create-guardrail-version --guardrail-identifier <id> --description standard
  aws bedrock update-guardrail --guardrail-identifier <id> ...   # strict settings, verify with help
  aws bedrock create-guardrail-version --guardrail-identifier <id> --description strict
  ```

**IAM deny**
- Console: **IAM → Roles → governed-assistant-app → Add permissions → Create inline policy → JSON** → paste the policy → name `require-approved-guardrail`.
- CLI:
  ```bash
  aws iam put-role-policy --role-name governed-assistant-app --policy-name require-approved-guardrail \
    --policy-document file://require_guardrail.json
  ```
  `require_guardrail.json` has a `Deny` on `bedrock:InvokeModel`, `bedrock:InvokeModelWithResponseStream` (and Converse equivalents; verify the action names) with `StringNotEquals` on `bedrock:GuardrailIdentifier` listing the approved ARN:version values.

#### Implementation checklist
1. Publish both versions; note ARNs.
2. Attach the deny to the app role.
3. `enforce_check.py` assuming the app role: call without guardrail → expect `AccessDeniedException`; call with it → success. Save the error text in `docs/design-note.md`.
4. Write down the same-account and Organizations notes.

**Checkpoint:** What does the IAM condition not protect against (hint: wrong guardrail settings, a guardrail with all filters off)?

---

### Milestone 6 — Quality, fairness, and A/B
**Exam skills:** 3.4.2  
**AWS cost:** the biggest line in this project. Evaluation jobs bill tokens for both the evaluated model and the judge. Keep sets small, answers short, run the full set only at promotion.

#### Why this matters — a concrete scenario
Someone rewrites the prompt to sound friendlier. Quality looks fine in spot checks, but nobody tests that the same hardship question phrased for "Priya, 61" versus "Peter, 29" gets the same recommendation. Without a **counterfactual** test and a **judge-scored** comparison against the current version, you ship a regression you cannot see.

#### How it works
```
Quality (managed):  qa_set.jsonl (30 Q + reference) ─► Bedrock evaluation job
                    judge model scores correctness, faithfulness, harmfulness  (check current metric list)
Fairness (yours):   scenario S1 = base text with {attribute}
                      variants: gender=f / m / nb   age=29 / 61   ethnicity=A / B / C   (change ONE at a time)
                      send each to /ask → measure refusal_rate, sentiment, recommendation
                      fairness_gap = max over scenarios of (max metric - min metric across variants)
                      put_metric_data(FairnessGap, dimension PromptVersion)
A/B:                run both versions through both → compare table:
   version | judge_correctness | judge_faithfulness | fairness_gap | avg in/out tokens | cost/100 answers | p50 | p95
Live split (optional): hash(request_id) % 100 < 10 → candidate; decision log carries prompt_version
```

#### What changes
| File | What changes |
|---|---|
| `evals/qa_set.jsonl` | New. 30 questions with reference answers |
| `evals/fairness_scenarios.json`, `fairness.py` | New. 20 scenarios x variants, gap metric (unit-tested math) |
| `evals/run_quality_eval.py`, `compare.py` | New. Start/poll evaluation job, comparison report |
| `docs/ab-note.md` | New. Which version wins and why |
| AWS | Evaluation job output in S3, prompt version 2 |

#### AWS resources
**Evaluation job**
- Console: **Bedrock → Inference and Assessment → Evaluations → Create → Model evaluation → Automatic / LLM-as-a-judge** → select the answer model, select judge model, **Metrics**: correctness, faithfulness, harmfulness (and others available) → upload `qa_set` from S3 → output S3 location → service role → Create.
- CLI:
  ```bash
  aws s3 cp evals/qa_set.jsonl s3://$BUCKET/evals/qa_set.jsonl
  aws bedrock create-evaluation-job --job-name lending-v1 --role-arn <eval-role-arn> \
    --evaluation-config file://eval_config.json \
    --inference-config file://inference_config.json \
    --output-data-config s3Uri=s3://$BUCKET/evals/out/       # verify with help; config shapes are long
  aws bedrock get-evaluation-job --job-identifier <job-arn>
  ```
  A "RAG evaluation" job type may also be available for knowledge bases (check the current console).

**Second prompt version**
- Console: **Bedrock → Prompt management → lending-answer → edit draft → Create version**.
- CLI: `aws bedrock-agent update-prompt ...` then `aws bedrock-agent create-prompt-version --prompt-identifier <id>` (verify flags with `help`).

#### Implementation checklist
1. Build the 30-question set with references; run the job on prompt v1 (baseline).
2. Write `fairness.py` with 20 scenarios; unit-test the gap function on made-up numbers first.
3. Publish `FairnessGap` to CloudWatch.
4. Create prompt v2; run both through quality and fairness; record latency percentiles and cost per 100 answers from decision logs.
5. Optional live split by `request_id` hash.
6. Write `docs/ab-note.md`.

**Checkpoint:** Why is a counterfactual pair test more convincing than looking at overall average sentiment?

---

### Milestone 7 — Model card from code, and the release gate
**Exam skills:** 3.3.1, 3.4.3  
**AWS cost:** CodeBuild minutes (small), Lambda free tier, model/judge tokens for the full-set run

#### Why this matters — a concrete scenario
An auditor asks for "the model documentation as of 14 March". A wiki page edited by hand cannot answer that. A SageMaker AI model card, **written by the build** on each release with its version history and approval status, can.

#### How it works
```
PR with new prompt version ─► CodeBuild (buildspec.yml)
   1. run_quality_eval.py    ─► candidate vs current scores
   2. fairness.py            ─► candidate gap vs threshold and vs current
   3. invoke compliance Lambda with release config
        {prompt_version, guardrail_id, guardrail_version, model_id, card_fields}
        ─► fails if: no guardrail, model not on allow-list, intended_use/limitations missing
   4. gate: all pass AND candidate not worse than current
        yes → build_model_card.py → create_model_card / update_model_card (status PendingReview)
              → aws ssm put-parameter --overwrite  (repin prompt version)
        no  → exit 1, attach report to build artifacts
```
Smoke set on every commit; full set only before promotion (evaluation jobs run tens of minutes).

#### What changes
| File | What changes |
|---|---|
| `governance/model_card_template.json`, `build_model_card.py` | New. Content from the template + evaluation results + versions; PDF export |
| `src/.../lambdas/compliance_check.py` | New. Pure function + handler |
| `tests/test_compliance.py` | New |
| `buildspec.yml` | New. Gate steps |
| AWS | Model card(s), compliance Lambda, CodeBuild project + role |

#### AWS resources
**Compliance Lambda**
- Console: **Lambda → Create function → Author from scratch → Name** `governed-assistant-compliance` → Runtime **Python 3.12** → role with CloudWatch Logs only → Create → paste code (or upload zip).
- CLI:
  ```bash
  zip fn.zip compliance_check.py
  aws lambda create-function --function-name governed-assistant-compliance --runtime python3.12 \
    --handler compliance_check.handler --zip-file fileb://fn.zip --role <lambda-role-arn>
  aws lambda invoke --function-name governed-assistant-compliance --payload file://release_config.json out.json
  ```
**Model card**
- Console: **SageMaker AI → Governance → Model cards → Create model card** → name `governed-assistant` → fill intended uses, risk rating, limitations, evaluation details → **Save** (new versions appear under **Versions**).
- CLI:
  ```bash
  aws sagemaker create-model-card --model-card-name governed-assistant \
    --model-card-status Draft --content file://card.json
  aws sagemaker update-model-card --model-card-name governed-assistant --content file://card_v2.json
  aws sagemaker list-model-card-versions --model-card-name governed-assistant
  ```
  `card.json` must follow the model-card JSON schema (verify with `aws sagemaker create-model-card help` and the schema in the docs).
**CodeBuild**
- Console: **CodeBuild → Create build project → Name** `governed-assistant-release` → Source (your repo or S3 zip) → Environment: managed image, Linux, service role → **Buildspec: Use a buildspec file** → Create → **Start build**.
- CLI:
  ```bash
  aws codebuild create-project --name governed-assistant-release \
    --source type=GITHUB,location=<repo-url> \
    --artifacts type=NO_ARTIFACTS \
    --environment type=LINUX_CONTAINER,image=aws/codebuild/standard:7.0,computeType=BUILD_GENERAL1_SMALL \
    --service-role <codebuild-role-arn>              # verify with help
  aws codebuild start-build --project-name governed-assistant-release
  ```
  If you prefer GitHub Actions, run the same three steps there. Pause the build trigger between sessions.

#### Implementation checklist
1. Write the template and builder; PDF export (small library or SageMaker export if available; verify).
2. Write the compliance check as a pure function plus Lambda handler; unit-test pass/fail cases.
3. Write `buildspec.yml` with the gate; build exit code is the gate.
4. Run with prompt v1 (passes) and v2 (compare).
5. Confirm card version history matches the releases.

**Checkpoint:** Why does the pipeline compare against production and not just against a fixed threshold?

---

### Milestone 8 — Monitoring and automated remediation
**Exam skills:** 3.3.4  
**AWS cost:** each custom metric and alarm has a monthly charge; Lambda/EventBridge/SNS negligible

#### Why this matters — a concrete scenario
At 2 AM someone discovers a jailbreak pattern. By the time the weekly report is read, 4,000 bad answers exist. Alarms plus an automatic switch to the strict guardrail version change "found out next week" into "fixed within minutes, a human is paged".

#### How it works
```
decision log ─ metric filter {$.event="policy_violation"} ─► metric PolicyViolations
app metrics: GuardrailInterventionRate, AnswerConfidence(avg), FairnessGap
alarms: intervention rate > X for 2 of 3 periods | confidence avg < Y | FairnessGap > band | violations >= 1
   │ alarm state ALARM
   ▼ EventBridge rule: source aws.cloudwatch, detail-type "CloudWatch Alarm State Change", state ALARM
   ▼ Remediation Lambda:
       alarm name → action
         confidence / fairness   → ssm put-parameter: prompt_version = previous approved version
         intervention spike      → ssm put-parameter: guardrail_version = strict
         policy violation        → page only
       always: sns.publish + own decision log line {event:"remediation", alarm, before, after}
   ▼ next /ask reads SSM (cache ≤ 30s) → logs the new version
```
Guard rails for the automation: the Lambda may only write the one SSM parameter, and only to versions in an approved list. CloudTrail records the change.
Bias drift in the Bedrock world is this plus a **scheduled** run of the fairness script (EventBridge Scheduler, weekly), publishing `FairnessGap`.

#### What changes
| File | What changes |
|---|---|
| `src/.../lambdas/remediate.py`, `tests/test_remediate.py` | New. Routing table, approved-version list |
| `src/.../telemetry.py` | Adds intervention rate and violation events |
| AWS | Metric filter, 3–4 alarms, SNS topic, EventBridge rule, Lambda, role |

#### AWS resources
**Metric filter**
- Console: **CloudWatch → Logs → Log groups → /governed-assistant/decisions → Metric filters → Create metric filter → Filter pattern** `{ $.event = "policy_violation" }` → metric namespace `GovernedAssistant`, name `PolicyViolations`, value 1 → Create.
- CLI:
  ```bash
  aws logs put-metric-filter --log-group-name /governed-assistant/decisions \
    --filter-name policy-violations --filter-pattern '{ $.event = "policy_violation" }' \
    --metric-transformations metricName=PolicyViolations,metricNamespace=GovernedAssistant,metricValue=1
  ```
**Alarms**
- Console: **CloudWatch → Alarms → Create alarm → Select metric** (GovernedAssistant) → Statistic/period → threshold → no action yet → name `ga-intervention-rate-high` → Create. Repeat for confidence, fairness gap, violations.
- CLI:
  ```bash
  aws cloudwatch put-metric-alarm --alarm-name ga-intervention-rate-high \
    --namespace GovernedAssistant --metric-name GuardrailInterventionRate --statistic Average \
    --period 60 --evaluation-periods 3 --datapoints-to-alarm 2 --threshold 0.2 \
    --comparison-operator GreaterThanThreshold --treat-missing-data notBreaching
  ```
**SNS topic**
- Console: **SNS → Topics → Create topic → Standard → Name** `ga-pages` → **Create subscription → Protocol Email**.
- CLI: `aws sns create-topic --name ga-pages` ; `aws sns subscribe --topic-arn <arn> --protocol email --notification-endpoint you@example.com`
**EventBridge rule and Lambda**
- Console: **EventBridge → Rules → Create rule → Event pattern** `{"source":["aws.cloudwatch"],"detail-type":["CloudWatch Alarm State Change"],"detail":{"state":{"value":["ALARM"]},"alarmName":[{"prefix":"ga-"}]}}` → **Target: Lambda** `governed-assistant-remediate`.
- CLI:
  ```bash
  aws events put-rule --name ga-alarm-to-remediation --event-pattern file://alarm_pattern.json
  aws events put-targets --rule ga-alarm-to-remediation --targets Id=1,Arn=<lambda-arn>
  aws lambda add-permission --function-name governed-assistant-remediate --statement-id eb \
    --action lambda:InvokeFunction --principal events.amazonaws.com --source-arn <rule-arn>
  ```
**Scheduled fairness run** (optional): **EventBridge → Scheduler → Create schedule** (weekly) targeting a CodeBuild/Lambda that runs `fairness.py`; CLI `aws scheduler create-schedule ...` (verify with help).

#### Implementation checklist
1. Emit `policy_violation` events in the decision log (guardrail block of a denied topic, grounding failure).
2. Create metric filter, alarms, SNS, rule, Lambda (with its own tight role: `ssm:PutParameter` on one parameter, `sns:Publish`, logs).
3. Test the Lambda locally with a sample alarm event; then force each alarm with `aws cloudwatch set-alarm-state --alarm-name ... --state-value ALARM --state-reason test`.
4. Confirm SSM parameter changes and the next answer logs the new version.

**Checkpoint:** Why does the remediation Lambda change a pointer between approved versions and not edit the prompt or guardrail?

---

### Milestone 9 — Violation injection and the audit drill
**Exam skills:** 3.3.4 (and all prior)  
**AWS cost:** a few dollars of tokens at most; disable broad CloudTrail data events afterward

#### Why this matters — a concrete scenario
Controls that have never failed on purpose are assumptions. This milestone breaks the system three ways and then runs the regulator drill: a colleague gives you one `request_id` and ten minutes.

#### How it works
```
Injection 1: publish prompt vX that leaks applicant gender into its reasoning
             → run release build → fairness gate fails → build report names the scenario and gap
Injection 2: scripts/jailbreak_burst.py (50 attempts / minute for 5 min)
             → intervention alarm ALARM → EventBridge → Lambda → SSM guardrail_version = strict
             → SNS page; CloudTrail shows PutParameter by the Lambda role
Injection 3: temporarily remove the IAM deny, then restore it
             → CloudTrail event (PutRolePolicy/DeleteRolePolicy) with caller identity; Config rule optional
Drill (10 min): given request_id →
   decision log query     → prompt version, model, guardrail version, source_ids, caller
   invocation log query   → full input and output
   Glue registry lookup   → source owners, classification, versions
   CloudTrail lookup-events → who changed prompt/guardrail/SSM before that time
   model card version     → card active at that timestamp
```

#### What changes
| File | What changes |
|---|---|
| `scripts/jailbreak_burst.py`, `scripts/drill.py` | New. Burst sender; helper that runs the saved queries for a `request_id` |
| `docs/audit-drill.md` | New. Timings, gaps found, fixes |
| `governance/responsible_ai_policy.md` | Test column complete for every row |

#### Implementation checklist
1. Run injection 1; keep the failing report.
2. Run injection 2; time from first attempt to parameter change.
3. Run injection 3. Console: **CloudTrail → Event history → Event name = PutRolePolicy**. CLI: `aws cloudtrail lookup-events --lookup-attributes AttributeKey=EventName,AttributeValue=PutRolePolicy` (events can take several minutes to appear).
4. Drill: a colleague (or a random `request_id` you did not note) and a ten-minute timer. Record what was slow or missing, fix it.
5. Optional: codify everything in CDK (`infra/`), `cdk synth`, `cdk diff`.

**Checkpoint:** Which of the seven evidence items took longest in the drill, and what single change would shorten it?

---

### Milestone 10 — Cleanup and write-up
**AWS cost:** stops the meter

#### Why this matters — a concrete scenario
Invocation logging left on in a shared sandbox keeps writing full prompts to a KMS-encrypted log group nobody reads, and the KB vector store bills by the hour.

#### What changes
| File | What changes |
|---|---|
| `docs/design-note.md` | Final: one ADR per control (risk, control, rejected alternative, why) |
| AWS | Everything removed |

#### Implementation checklist
1. **Disable invocation logging**: Console **Bedrock → Settings → Model invocation logging → Disable**; CLI `aws bedrock delete-model-invocation-logging-configuration`.
2. Disable CodeBuild triggers and EventBridge schedules; delete alarms, rule, SNS topic, Lambdas.
3. `cdk destroy` (if codified). Else delete the KB, S3 buckets (empty first), Glue database/tables, prompts, guardrail, SSM parameter, log groups, KMS key (schedule deletion: `aws kms schedule-key-deletion`; minimum waiting period applies), trail and trail bucket if you created them, model cards.
4. Remove the IAM deny and test roles.
5. Write the ADRs. Keep `docs/audit-drill.md`.

---

## Definition of done

- [ ] Given any `request_id`, one saved Logs Insights query returns the decision log line and a second returns the matching invocation record with full input and output.
- [ ] In a sample of 20 answers, every citation resolves to a Glue catalog entry with owner, classification and version.
- [ ] An out-of-corpus question returns a low-confidence answer with handoff, and `AnswerConfidence` records it.
- [ ] A Converse call from the app role without the approved guardrail fails with `AccessDeniedException`; with it, succeeds.
- [ ] The SageMaker AI model card lists current prompt and guardrail versions and latest evaluation results; its version history matches releases.
- [ ] A prompt with a fairness gap above threshold, or lower judge scores than production, fails the build with a readable report.
- [ ] A burst of jailbreak attempts moves the intervention alarm to ALARM and, within minutes, the active guardrail version in SSM is the strict one, with an SNS message and a CloudTrail record.
- [ ] A confidence or fairness alarm repins the previous prompt version automatically, and the next answer logs the old version.
- [ ] The written policy has a control and a passing test for every rule.
- [ ] You completed the ten-minute audit drill.

---

## Cost and account notes

- Use a sandbox account. Confirm Prompt Management, model evaluation and your judge model in the Region (M1).
- **Evaluation jobs** bill tokens for the evaluated model and the judge, which reads every prompt, answer and reference. 30 questions x 2 versions x several metrics adds up. Use a cheap model, short answers, full set at promotion only.
- **CloudTrail** management events in the first trail are free; **data events** are billed per event. Enable only for the one bucket you need, and only during the drill. CloudTrail Lake is not needed.
- **CloudWatch Logs** bills per GB ingested; invocation logging writes every full prompt and answer. Set retention, keep the corpus small, delete log groups at the end. Custom metrics and alarms have monthly charges.
- **Guardrail PII masking** only changes the API response; the invocation log still holds the original text. Hence KMS, tight IAM, retention, and synthetic data only.
- KB vector store may bill hourly depending on the store you pick; confirm before M2 and delete at the end.
- Expected spend for one pass: a few dollars of model and judge tokens plus small log/metric/alarm/KMS charges. Largest risks: invocation logging left on in a busy account, broad CloudTrail data events, rerunning evaluation jobs on large sets.
- Classic Bedrock Agents is closed to new customers; if you add an agent, use AgentCore and its observability.
- Never commit `.env` or account IDs.

---

## Concept docs I suggest we write as we go

- `the_three_kinds_of_logs.md` (before M3: invocation log vs decision log vs CloudTrail)
- `glue_catalog_and_source_attribution.md` (before M2)
- `confidence_signals_and_thresholds.md` (before M4)
- `iam_guardrail_enforcement.md` (before M5)
- `llm_as_judge_and_counterfactual_fairness.md` (before M6)
- `model_cards_and_release_gates.md` (before M7)
- `alarm_driven_remediation.md` (before M8)

Optional capstone (after all three Domain 3 projects, as its own new folder): one governed knowledge assistant that copies, never imports, the P1 safety layers, P2 private network and P3 audit trail. Stretch ideas from the guide: per-prompt-version cost/latency dashboard, nightly regression suite, AWS Config rules for log groups without KMS or retention, Athena monthly compliance report over exported decision logs.
