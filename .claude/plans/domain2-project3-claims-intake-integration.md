# Plan: Domain 2 / Project 3 — claims-intake-integration

**Status:** Draft. No code or AWS resources created. Awaiting approval to start M1.  
**Study guide source:** `docs/domain/aip-c01-domain2-study-guide.html` → "Project 3: Enterprise claims intake with events, a tested pipeline and a shared gateway"  
**Build after:** Chapter 5 (Tasks 2.3 and 2.5). Do it last; it reuses the gateway idea from Chapter 3 and the logging from Chapter 5.  
**Format reference:** `.claude/plans/domain1-project1-genai-model-gateway.md`, `.claude/plans/domain1-project2-doc-knowledge-platform.md`  
**Effort (study guide):** ~2 weeks. Each milestone leaves a working piece with a test.

---

## Decisions (proposed defaults — change any before M1)

| # | Question | Default |
|---|---|---|
| 1 | Region | `ap-southeast-2`. **M1 preflight** checks Bedrock Data Automation availability and price per page there. |
| 2 | Account | Sandbox account only. Invocation logging records full prompts. **Synthetic claims only.** |
| 3 | Legacy system | Simulated by a small script/Lambda that sends signed webhooks and exposes a "partner endpoint" backed by DynamoDB. No real legacy system. |
| 4 | IaC | CDK (Python). Roles, rules, alarms and the pipeline are the lesson, so they are code from M2 onward (console first only for exploration). |
| 5 | Pipeline | CodePipeline + CodeBuild + CodeDeploy alias canary (as in the guide). GitHub Actions is out of scope. |
| 6 | Gateway | New small gateway in this project (API Gateway REST + Lambda + Converse + guardrail). Don't import from `genai-model-gateway`; reuse ideas only (AGENTS.md). |
| 7 | Python | 3.12. |
| 8 | Tests | Unit tests with stubbed Bedrock clients (M8 depends on them) and the 20-claim evaluation set. |

---

## Problem statement

An insurer registers claims in a 20-year-old system with no modern API. It can send an **HTTP webhook with a signed header** when a claim is registered, and accept updates through a small **partner endpoint**. Claimants attach PDFs. Adjusters spend the first hour retyping fields and writing a summary. Two other teams also want models, and security says **no application gets its own Bedrock permissions again**.

Requirements:
1. A registered claim triggers processing within a minute; a **replayed webhook never creates a second run**.
2. Fields are extracted from the attached document; only **low-confidence** extractions reach a person.
3. A summary and draft claimant letter come from a prompt chain with a checker that can send a draft back **once**.
4. Results are written to **AI-only fields**; the update never triggers another run.
5. Only the **gateway's role** can invoke models, and only **with the company guardrail**. Workflow and adapter are refused.
6. A change to code or prompts ships only if it passes tests and an evaluation set, and rolls back if an alarm fires.
7. For any claim you can find what was sent to the model, what came back, tokens used, and which team used them.

---

## Exam skills practiced

| Skill | Description | Where practiced |
|---|---|---|
| 2.3.1 | Adapter connecting a no-API system to an event flow | M2, M7 |
| 2.3.2 | API Gateway webhook + EventBridge, two failure paths | M2, M3 |
| 2.3.3 | Least-privilege roles; guardrail condition; simulator vs real call | M4 |
| 2.3.5 | CI/CD with evaluation gate + canary rollback; GenAI gateway with per-team attribution | M4, M8 |
| 2.5.3 | Bedrock Data Automation + Step Functions with human review | M5 |
| 2.5.5 | Prompt chain with checker loop on Step Functions | M6 |
| 2.5.6 | Invocation logs, Logs Insights, traces for one bad answer | M9 |

Paper-only (not built): 2.3.4 Outposts/Wavelength decision table (3 cases), 2.5.4 Q Developer (use an assistant to write tests, note one wrong test).

---

## Architecture

```
Legacy claims system ──signed webhook──► API Gateway
                                           │
                                  Adapter Lambda: verify signature (Secrets Manager),
                                  normalize, de-duplicate (conditional DynamoDB write: claim_id + version)
                                           │ put_events
                                           ▼
                                   EventBridge bus ── rule (target DLQ, bounded retries) ──► Step Functions: claim workflow
                                                                                              │
                         ┌────────────────────────────────────────────────────────────────────┤
                         ▼                                                                     │
        Data Automation (start Lambda, task token stored first)  ◄── EventBridge job event ── Callback Lambda
                         │ low confidence → review queue (SQS/DDB) ; failure → manual handling
                         ▼
        Prompt chain: summarize → check → (reject? rewrite ONCE) → draft letter
                         │ each step calls ▼
        GenAI gateway: API Gateway (IAM auth) + Lambda → Converse + guardrail + requestMetadata{team, claim_id, prompt_version}
                         │                                           │
                         ▼                                           ▼
                   Amazon Bedrock                      Invocation logs → CloudWatch Logs → Logs Insights
                         ▼
        Write-back Lambda → partner endpoint (AI-only fields, idempotency key)  [legacy update event ignored by rule]

CodePipeline: test → scan → evaluate (20 claims, pass mark) → deploy staging → smoke → CodeDeploy canary on gateway alias → alarm rollback
```

Two organizing ideas: (1) **the workflow never holds model permissions**; it calls the gateway as a client, so access is granted/refused/audited in one place. (2) **every change** (code, state machine, gateway, prompts) reaches production through the same pipeline.

---

## Repo layout (follows AGENTS.md)

```
claims-intake-integration/
├── pyproject.toml / uv.lock / .python-version / .venv/
├── src/
│   ├── adapter/          ← webhook verify + dedupe + publish
│   ├── gateway/          ← Converse + guardrail + requestMetadata
│   ├── extraction/       ← start_extraction, callback
│   ├── writeback/        ← AI-only field update with idempotency key
│   └── legacy_sim/       ← fake legacy system (webhook sender + partner endpoint)
├── statemachine/claim_workflow.asl.json
├── tests/                ← unit tests, stubbed Bedrock clients
├── evals/                ← claims.json (20), run_eval.py, pass mark
├── infra/                ← CDK: API, bus, rules, DLQs, roles, pipeline, alarms
├── buildspec.yml
├── docs/design-note.md, docs/incident-note.md
└── README.md
```

---

## Tech stack

| Piece | Choice | Why |
|---|---|---|
| Webhook adapter | API Gateway + Lambda | Isolates the legacy quirks in one place |
| Event bus | EventBridge, rule per consumer, **target DLQ**, Lambda **on-failure destination** | Separates delivery failures from function failures |
| Extraction | Bedrock Data Automation, start Lambda, EventBridge-triggered callback | Fields + confidence, no extraction prompts to maintain |
| Workflow | Step Functions: callback task, Choice on confidence, review task, chain with checker loop | Long waits, retries, human steps without custom code |
| Gateway | API Gateway REST (IAM auth) + Lambda calling Converse with guardrail + requestMetadata | One model entry point, per-team attribution |
| Access | Roles: adapter, workflow, gateway; guardrail condition on gateway role only | Least privilege you can test |
| Pipeline | CodePipeline, CodeBuild, CodeDeploy canary | A prompt change is a release |
| Evidence | Invocation logging, Logs Insights saved queries, X-Ray | "What happened to claim 4471" |

---

## Milestones

### Milestone 1 — Design note and evaluation set
**Exam skills:** 2.3.4 (paper), 2.5.4 (paper)  
**AWS cost:** cents

#### Why this matters — a concrete scenario
In M8 a prompt tweak "improves" summaries and nobody notices it dropped the injury date. The 20-claim evaluation set with **required summary points** and a pass mark (e.g. 18/20 contain every point) is what lets the pipeline say no.

#### How it works
```
evals/claims.json
  { "id":"c07", "claim_text":"…", "required_points":["injury date 2025-03-02","policy HX-9921","reported by third party"] }
pass condition: all required_points present in the summary   (string/LLM-judge check)
pass mark: ≥ 18 of 20
```

#### What changes
| File | What changes |
|---|---|
| `docs/design-note.md` | New. Event names + owners, 3 roles and permissions, gateway model aliases, failure path per stage |
| `evals/claims.json` | New. 20 synthetic claims |
| `docs/paper-exercises.md` | New. Outposts/Wavelength table for 3 cases |

#### Implementation checklist
1. `uv init`, pin 3.12.
2. Preflight: Data Automation available + price/page; guardrail creation allowed; invocation logging allowed by SCP.
3. Write claims and required points; define pass mark.
4. Design note with event names (`claim.registered`, `claim.extracted`, …).

**Checkpoint:** Why is an evaluation set a release gate rather than a nice-to-have?

---

### Milestone 2 — Webhook adapter with replay protection
**Exam skills:** 2.3.1, 2.3.2  
**AWS cost:** pennies

#### Why this matters — a concrete scenario
The legacy system times out waiting for your 200 and **resends the same webhook** three times. Without de-duplication you extract, summarize and bill four times for one claim.

#### How it works
```
POST /webhook  header X-Signature = HMAC-SHA256(secret, body)
  1. secret from Secrets Manager ─ signature mismatch ─► 401 (nothing published)
  2. normalize payload → {claim_id, version, attachments[]}
  3. DynamoDB PutItem(claim_id#version) ConditionExpression attribute_not_exists  ─ exists ─► 200 "duplicate" (no event)
  4. events.put_events(DetailType="claim.registered", detail={claim_id, version, s3_key})
```
Test: send the same webhook twice → exactly **one** event.

#### What changes
| File | What changes |
|---|---|
| `src/adapter/handler.py` | New |
| `src/legacy_sim/send_webhook.py` | New. Signs and sends |
| AWS | API Gateway, Lambda, Secrets Manager secret, DynamoDB `claims-dedupe`, EventBridge bus |

#### AWS resources
- Console: **Secrets Manager → Store a new secret → Other type** `webhook_secret`. **EventBridge → Event buses → Create event bus** `claims-bus`. **DynamoDB → Create table** `claims-dedupe` (PK `dedupe_key`).
- CLI:
  ```bash
  aws secretsmanager create-secret --name claims/webhook-secret --secret-string "$(openssl rand -hex 32)"
  aws events create-event-bus --name claims-bus
  aws dynamodb create-table --table-name claims-dedupe \
    --attribute-definitions AttributeName=dedupe_key,AttributeType=S \
    --key-schema AttributeName=dedupe_key,KeyType=HASH --billing-mode PAY_PER_REQUEST
  ```

#### Implementation checklist
1. Constant-time signature compare (`hmac.compare_digest`).
2. Conditional write; treat `ConditionalCheckFailedException` as duplicate.
3. Upload attachments to S3 (synthetic PDFs); event carries the S3 pointer, not the PDF.
4. Test bad signature (401), valid (event), replay (no second event).

**Checkpoint:** Why dedupe on `claim_id + version` and not claim_id alone?

---

### Milestone 3 — Event delivery and the two failure paths
**Exam skill:** 2.3.2  
**AWS cost:** negligible

#### Why this matters — a concrete scenario
An event is lost and nobody can say why: was it never **delivered** to the target (permissions, throttling), or did the target **run and throw**? These are different failures with different queues, and the exam tests the difference.

#### How it works
```
EventBridge rule ─► target (Step Functions / Lambda)
   delivery failed after bounded retries ─► rule's target DLQ (SQS)      ← "EventBridge couldn't hand it over"
Lambda async invoke ─ function error after retries ─► on-failure destination (SQS)   ← "it ran and failed"
```
Drill: remove target permission → event in target DLQ. Make Lambda throw → record in on-failure queue.

#### What changes
| File | What changes |
|---|---|
| `infra/` | Rule with `RetryPolicy` + `DeadLetterConfig`; Lambda on-failure destination |
| `docs/failure-paths.md` | New. One sentence on how the two differ + evidence |

#### Implementation checklist
1. Console: **EventBridge → Rules → Create rule** (bus `claims-bus`, pattern `detail-type: claim.registered`) → target → **Additional settings → Retry policy / Dead-letter queue**. CLI: `aws events put-rule`, `put-targets --targets '[{"Id":"1","Arn":"…","DeadLetterConfig":{"Arn":"<sqs-arn>"},"RetryPolicy":{"MaximumRetryAttempts":2}}]'`.
2. Both drills.
3. Confirm rule excludes the legacy update event (used in M7).

**Checkpoint:** Which failure does a target DLQ capture that an on-failure destination never will?

---

### Milestone 4 — Gateway and access check
**Exam skills:** 2.3.3, 2.3.5  
**AWS cost:** cents

#### Why this matters — a concrete scenario
Security says "no app gets its own Bedrock permission". If the workflow role can call `bedrock:InvokeModel`, a new developer will eventually call it directly, skip the guardrail and make cost untraceable. Make that **impossible**, then prove it.

#### How it works
```
Workflow role : states:*, execute-api:Invoke on gateway ONLY  (no bedrock:*)
Gateway role  : bedrock:InvokeModel* with Condition  bedrock:GuardrailIdentifier == <guardrail-arn>
Gateway Lambda: Converse(modelId=alias→model, guardrailConfig, requestMetadata={team, claim_id, prompt_version})

policy simulator: gateway(allowed with guardrail, denied without) ; workflow(denied)
real calls      : via gateway (ok) ; direct from workflow role (AccessDenied)
write down any simulator-vs-real difference
```
Model alias catalog (e.g. `summarize` → small, `letter` → large) lives in config, not code.

#### What changes
| File | What changes |
|---|---|
| `src/gateway/handler.py` | New. Alias catalog, guardrail, requestMetadata |
| `infra/` | 3 roles, gateway API (IAM auth), guardrail |
| `docs/access-check.md` | New. Simulator vs real results |

#### AWS resources
- Console: **Bedrock → Guardrails → Create guardrail** (name `claims-guardrail`, content filters + PII anonymize) → Create version. **IAM → Roles → Create role** ×3. **IAM → Policy simulator**.
- CLI:
  ```bash
  aws bedrock create-guardrail --name claims-guardrail --blocked-input-messaging "Blocked" \
    --blocked-outputs-messaging "Blocked" --content-policy-config file://guardrail-content.json
  aws bedrock create-guardrail-version --guardrail-identifier <id>
  aws iam simulate-principal-policy --policy-source-arn <gateway-role-arn> \
    --action-names bedrock:InvokeModel --resource-arns <model-arn> \
    --context-entries ContextKeyName=bedrock:GuardrailIdentifier,ContextKeyValues=<arn>,ContextKeyType=string
  ```

#### Implementation checklist
1. Guardrail + version.
2. Gateway Lambda + API (IAM auth).
3. Policy with guardrail condition on gateway role only.
4. Simulate, then call for real both ways; document differences.

**Checkpoint:** What does the guardrail condition key stop that a plain allow-list of model ARNs does not?

---

### Milestone 5 — Extraction with Data Automation
**Exam skill:** 2.5.3  
**AWS cost:** per-page price; keep to a handful of one-page files

#### Why this matters — a concrete scenario
Extraction takes 40 seconds and can fail. A Lambda that polls wastes money; a Step Functions callback task waits for free. And the callback needs the **task token stored before the job starts**, otherwise a fast job finishes before the token exists and the workflow hangs forever.

#### How it works
```
Step Functions task (waitForTaskToken)
   → start Lambda: PutItem {job → token} ; start_data_automation job
   ← EventBridge "job completed/failed" event → Callback Lambda: read token → SendTaskSuccess/Failure
Choice on field confidence:
   all ≥ threshold ─► continue
   any  < threshold ─► review queue (fields + doc link) ─► human task
   job failed/canceled ─► manual handling (not a stuck execution)
```
Test paths: clean PDF (success), blurry scan (review), missing file (failure).

#### What changes
| File | What changes |
|---|---|
| `src/extraction/start.py`, `callback.py` | New |
| `statemachine/claim_workflow.asl.json` | Extraction states, Choice, review path |
| AWS | Data Automation project (standard output, then blueprint if a close match exists), review queue, token table |

#### Implementation checklist
1. Create DA project (Console: **Bedrock → Data Automation → Projects**; CLI: `aws bedrock-data-automation create-data-automation-project` — verify flags with `help`).
2. Store token before starting the job.
3. Wire EventBridge rule for job-status events to callback Lambda.
4. Run the three test files.

**Checkpoint:** What happens if the job completes before the token is stored?

---

### Milestone 6 — Assessment chain with checker loop
**Exam skill:** 2.5.5  
**AWS cost:** cents

#### Why this matters — a concrete scenario
A single big prompt writes a letter that states a wrong claim amount. Splitting into **summarize → check against fields → draft letter** lets a cheap check catch it, and a bounded loop avoids infinite rewrites.

#### How it works
```
Summarize ─► Check(summary vs extracted fields) ─ok─► DraftLetter
                  │ rejected, loop_count < 1
                  └─► Summarize(with checker comments, loop_count++) 
                  │ rejected again
                  └─► ManualHandling
Every gateway task has Catch → ManualHandling ; loop_count lives in state data
```
Test: a claim that makes the checker fail twice → ends in manual handling.

#### What changes
| File | What changes |
|---|---|
| `statemachine/claim_workflow.asl.json` | Chain, loop counter, Catches |
| `src/gateway/` | Prompt templates with version ids |

#### Implementation checklist
1. Three gateway calls from the state machine (API Gateway task integration with IAM).
2. Max loop count in state, not in the prompt.
3. Run claims; check `prompt_version` appears in requestMetadata.

**Checkpoint:** Why is the loop bound in state data?

---

### Milestone 7 — Write-back and loop prevention
**Exam skills:** 2.3.1, 2.3.2  
**AWS cost:** negligible

#### Why this matters — a concrete scenario
You write the AI summary back; the legacy system sees an update and sends a webhook ("claim updated"); the adapter publishes an event; the workflow runs again; it writes back… an infinite, billable loop.

#### How it works
```
Write-back Lambda → PUT partner endpoint {ai_summary, ai_letter, ai_fields}  Header Idempotency-Key = claim_id#version
legacy update event carries source="ai-writeback" (or updated_by field)
EventBridge rule excludes it (event pattern: anything-but updated_by "ai-service")
test: process one claim → exactly 1 execution ; replay the update event → 0 executions
```

#### What changes
| File | What changes |
|---|---|
| `src/writeback/handler.py`, `src/legacy_sim/partner_endpoint.py` | New |
| `infra/` | Rule pattern with exclusion |

#### Implementation checklist
1. Idempotency key header; partner endpoint dedupes.
2. Write only AI-only fields.
3. Test both assertions above.

**Checkpoint:** Name two independent loop-prevention mechanisms and why both help.

---

### Milestone 8 — Pipeline with evaluation gate and canary
**Exam skill:** 2.3.5  
**AWS cost:** CodePipeline/CodeBuild minutes; disable between sessions

#### Why this matters — a concrete scenario
A "small prompt improvement" ships on Friday and drops injury dates from summaries. Tests pass (they only check the JSON shape). A **evaluation gate** runs the 20 claims against staging and refuses the release; a **canary with alarm rollback** catches the other class of failure (gateway returning errors).

#### How it works
```
Source ─► CodeBuild: unit tests (stubbed Bedrock) ─► scan (cfn/IaC + secrets) ─► evaluate (20 claims via staging gateway, < pass mark = FAIL)
       ─► Deploy staging ─► smoke test ─► CodeDeploy canary on gateway Lambda alias (10% → 100%) 
              alarm (5xx / error rate) fires ─► automatic rollback
```
Prove both gates: commit a worse prompt → eval stops it. Ship a gateway returning errors → alarm rolls it back.

#### What changes
| File | What changes |
|---|---|
| `buildspec.yml`, `evals/run_eval.py` | New |
| `infra/` | Pipeline, CodeDeploy app + deployment group, alarm |
| `docs/pipeline-proof.md` | New. Screenshots/log excerpts of both gates |

#### Implementation checklist
1. Console: **CodePipeline → Create pipeline**; **CodeBuild → Create project**; **CodeDeploy → Applications → Lambda**. CLI: via CDK (`cdk deploy`) — the pipeline is easier to codify than click.
2. Stubbed-client unit tests (use an assistant for tests; note one it got wrong — 2.5.4).
3. Worse-prompt drill and broken-gateway drill.

**Checkpoint:** Which failure does the evaluation gate catch that the canary cannot, and vice versa?

---

### Milestone 9 — Evidence and incident drill
**Exam skill:** 2.5.6  
**AWS cost:** logs; delete the log group at the end

#### Why this matters — a concrete scenario
An adjuster says "the letter for claim 4471 mentions the wrong date". You need to find the exact prompt, the exact answer, the tokens, and the team — in minutes, not hours.

#### How it works
```
Invocation logging → CloudWatch Logs (full prompt + response; requestMetadata)
Saved Logs Insights queries 1–6: by team, claim_id, prompt_version; tokens per team; errors; slowest calls
X-Ray on adapter, state machine, gateway → slowest segment
Drill: pick a claim → find its calls by tag → read prompt/answer → name slowest trace segment → half-page handoff note
```

#### What changes
| File | What changes |
|---|---|
| `infra/` | Invocation logging config, log group retention, saved queries |
| `docs/incident-note.md` | New. Half-page handoff |

#### Implementation checklist
1. Console: **Bedrock → Settings → Model invocation logging → CloudWatch Logs**. CLI: `aws bedrock put-model-invocation-logging-configuration --logging-config file://logging.json`.
2. Create saved queries.
3. Enable X-Ray (state machine, Lambdas, API).
4. Run the drill; write the note.
5. Cleanup: `cdk destroy`, delete log group, disable pipeline.

---

## Definition of done

- [ ] Registered claim reaches the state machine within a minute; replayed webhook → no second execution.
- [ ] DLQ shows an undeliverable event; on-failure queue shows a failed function; you can explain which is which.
- [ ] Workflow role is refused direct Bedrock calls; the gateway succeeds; simulator agreed, or differences documented.
- [ ] Clear document completes without a person; blurry one lands in review with its fields; failed job ends in manual handling.
- [ ] Rejected draft is rewritten once; second rejection → manual handling.
- [ ] Write-back triggers no further executions.
- [ ] A worse prompt fails the evaluation gate; a broken gateway version is rolled back by alarm.
- [ ] For one claim: prompt, answer, token counts, team tag, slowest trace segment.

---

## Cost and account notes

- Sandbox account only. Invocation logs hold full prompts: **synthetic data only**; delete the log group at the end.
- Confirm Data Automation Region and per-page price; keep docs to a handful of one-page files.
- CodePipeline/CodeBuild bill for active pipelines and minutes; disable between sessions.
- Never commit secrets or account ids.

---

## Stretch ideas

mTLS or authorizer on the webhook; EventBridge Scheduler re-check for stuck reviews; cached answers in the gateway; second-Region failover; run the claim through a Bedrock Flow instead of Step Functions.

---

## Concept docs I suggest we write as we go

- `eventbridge_dlq_vs_lambda_on_failure.md` (before M3)
- `step_functions_callback_with_data_automation.md` (before M5)
- `canary_deployments_and_eval_gates.md` (before M8)
