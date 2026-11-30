# Plan: Domain 5 / Project 3 — genai-evaluation-gaps-lab

**Status:** Draft. No code or AWS resources created. Awaiting approval of the Decisions table before M1.
**Study guide source:** Domain 5 study guide → project map section "What the projects leave out" (the six-row table) and "Suggested order and effort" step 3 ("Close the gaps above with short readings and one or two console tries"). **The guide has only two project workshops.** There is no Project 3 in the guide. This plan is not a guide project. It turns the guide's gap table into a small, optional, hands-on lab so the six uncovered features get a milestone each.
**Build after:** `.claude/plans/domain5-project1-eval-release-gate-harness.md` (M2 golden set, M6 judge, M8 agent scorer, M11 canary) and `.claude/plans/domain5-project2-troubleshooting-toolkit.md` (M6 retrieval diagnostics) are at least through their core milestones.
**Format reference:** `.claude/plans/domain3-project1-safety-gateway.md`, `.claude/plans/domain1-project3-prompt-governance-service.md`
**Sibling plans:** `.claude/plans/domain5-project1-eval-release-gate-harness.md`, `.claude/plans/domain5-project2-troubleshooting-toolkit.md`, `.claude/plans/domain5-capstone-quality-loop.md`
**Effort:** the guide says each gap "takes an evening or less" and gives about 1 day for the gap-closing step as a whole. Those are the guide's figures. Anything beyond that (for example the live traffic split code in M4) is this plan's estimate: about 1 to 2 extra evenings.

The capstone does **not** depend on this plan. Skip it if you are short on time: the guide ranks choosing the right method above building it.

---

## Decisions (proposed defaults — change any before M1)

| # | Question | Default |
|---|---|---|
| 1 | Region | `ap-southeast-2`. **M1 preflight** checks each of the six gap features there. Several are likely to be missing or limited (human evaluation jobs, managed agent evaluation, Ground Truth, Augmented AI, QuickSight Region support are all unverified for `ap-southeast-2`; check current docs before implementing). A feature missing in your Region becomes a **reading-and-table milestone only**, not a build. That is a valid outcome. |
| 2 | Nature of the folder | A new folder `genai-evaluation-gaps-lab` with its own `pyproject.toml`, `uv.lock` and `infra/`. It holds small scripts, notes and comparison tables. It does not import Project 1 or Project 2. Copy only a few golden cases (JSONL) and, for M3, a few agent traces. |
| 3 | IaC | Console and CLI first. Almost nothing here is worth codifying. `infra/` holds one small CDK (Python) stack for the M4 traffic split only, if you build it. |
| 4 | Python | 3.12. |
| 5 | Order of effort | Gap-by-gap, the cheapest first. Each milestone is independent so any can be skipped. |
| 6 | Cost posture | Each milestone has a hard cap in its text. **No QuickSight subscription unless you accept the per-user monthly charge and cancel it the same day.** No labelling jobs with real workforces. |
| 7 | Reviewer for human evaluation | **You are the only reviewer** (guide's suggestion). Do not invite other people or a vendor workforce. |
| 8 | Data | Synthetic only. Copy at most 10 golden cases. Never put real customer text in any labelling or evaluation tool. |
| 9 | Tests | None for the scripts except M4's split logic (a tiny unit test). The output of this lab is notes and tables. |
| 10 | Account | Sandbox account. AWS Budgets alert already exists from Project 1 M1; if not, create it first. |

---

## Problem statement

The guide names six features that appear in the exam guide or in exam scenarios but that no build step in Projects 1 or 2 exercises in full:

1. Human-based Bedrock evaluation jobs (skills 5.1.3, 5.1.5)
2. Amazon SageMaker Ground Truth and Augmented AI (5.1.3)
3. Managed agent evaluation (5.1.7)
4. Canary and A/B testing on live traffic (5.1.2, 5.1.9)
5. Amazon QuickSight dashboards (5.1.8)
6. Embedding drift monitoring over weeks (5.2.4)

The guide's reason for leaving each out: workforce setup, per-user pricing, Region and runtime support, or the need for real users and real elapsed time. The risk of leaving them as pure reading is that exam questions describe them as workflows ("the team needs reviewers to rate answers", "roll out to 10% of traffic and watch quality"). This lab gives each one a small hands-on try or, where a try is not sensible, a written comparison you can recall under pressure.

**Goal:** after this lab you can say, for each gap feature, what it is for, who does the work, what it costs, and when it is the best exam answer over the alternatives you already built. A decision table at the end (M7) is the deliverable.

---

## Exam skills practiced

| Skill | Description | Where practiced |
|---|---|---|
| 5.1.2 | Systematic model evaluation: A/B and canary testing | M4 |
| 5.1.3 | User-centered evaluation: annotation workflows | M1, M2 |
| 5.1.5 | Multi-perspective assessment: human feedback | M1, M2 |
| 5.1.7 | Agent performance: managed agent evaluation | M3 |
| 5.1.8 | Reporting systems: visualization | M5 |
| 5.1.9 | Deployment validation: canary on live traffic | M4 |
| 5.2.4 | Retrieval problems: embedding drift | M6 |

The remaining Domain 5 skills are practiced in `.claude/plans/domain5-project1-eval-release-gate-harness.md` and `.claude/plans/domain5-project2-troubleshooting-toolkit.md`.

---

## Architecture

There is no single system. Six small, independent experiments feed one document.

```
 M1 human evaluation job  ──┐
 M2 labelling comparison  ──┤
 M3 managed agent eval    ──┤
 M4 90/10 split           ──┼──►  docs/decision-table.md  (when is each method the BEST exam answer?)
 M5 QuickSight (optional) ──┤
 M6 embedding-swap drift  ──┘

 inputs (all copied, none imported):  10 golden cases, a few agent traces, 30 questions + 12 documents
```

---

## Repo layout (follows AGENTS.md)

```
genai-evaluation-gaps-lab/
├── pyproject.toml / uv.lock / .python-version / .venv/
├── src/gapslab/
│   ├── split.py              ← deterministic 90/10 traffic splitter (M4)
│   ├── ab_log.py             ← logs both versions' outputs per request (M4)
│   ├── drift_sim.py          ← re-embed with a second model, top-3 overlap (M6)
│   └── bedrock_client.py     ← small Converse wrapper (written here)
├── data/
│   ├── cases_10.jsonl        ← copied from Project 1 golden set
│   ├── agent_traces/         ← a few traces from your own agent logs (M3)
│   └── docs/                 ← ~12 synthetic documents + 30 questions (M6)
├── notes/                    ← one note per milestone: what I did, what the console showed, what it cost
├── tests/test_split.py
├── infra/                    ← optional CDK stack for M4 only
├── docs/decision-table.md    ← the deliverable
└── README.md
```

---

## Tech stack

| Piece | Choice | Why |
|---|---|---|
| Human evaluation | Bedrock evaluation job, human-based, console, one reviewer (you) | The cheapest way to see the work team and result report concepts |
| Managed labelling | Reading plus a comparison table (SageMaker Ground Truth, Augmented AI). A hands-on try only if both are available to you and cheap | The guide says to check current availability before planning around them |
| Agent evaluation | Managed agent evaluation, if available to you, on a few traces | Compare its scores against Project 1's own agent scorer |
| Traffic split | Application-level deterministic split in your own app; a Lambda alias weighted routing as the managed alternative | Hands-on without needing real users |
| Dashboards | QuickSight, one chart, then cancel | The per-user subscription is the cost trap |
| Drift | Two embedding models, same questions, top-3 overlap | Simulates what weeks of real drift would show |

---

## Milestones

### Milestone 1 — Human-based Bedrock evaluation job (console, one reviewer)
**Exam skills:** 5.1.3, 5.1.5
**AWS cost:** cents to low dollars (a handful of prompts and one model; confirm the human evaluation job pricing, unverified)

#### Why this matters — a concrete scenario
The exam describes "subjective quality that automated metrics cannot judge", such as tone for a customer-facing assistant, and asks which evaluation fits. An LLM judge is cheap but biased toward certain styles. A human evaluation job puts a person's rating next to the model's answers using a work team and a rating method. You do not need a workforce to learn the concept; you need to see the setup effort once.

#### How it works
```
Bedrock evaluation job (human)
   dataset (JSONL in S3): prompts (and optionally reference responses)
   models: 1 or 2 to compare
   work team: a private team of reviewers (you), identities managed through Cognito/SageMaker workforce (details unverified)
   rating method: e.g. thumbs up/down, Likert scale, ranking, or choice buttons  (options unverified, read the console)
   output: results in S3 + a report in the console
setup effort ≈ dataset + IAM role + work team + task instructions + wait for reviewers (you)
```
Compare that effort with the automated job from Project 1 M5 (one config, no reviewers) and with a judge from Project 1 M6.

#### What changes
| File | What changes |
|---|---|
| `notes/m1_human_eval.md` | New. Steps taken, screenshots described in words, time taken, cost, what was confusing |
| `data/cases_10.jsonl` | Copied, 10 prompts |
| `docs/decision-table.md` | First rows: human evaluation vs automated vs judge |

#### AWS resources
**Work team and job**
- **Console:** **Bedrock → Evaluations → Create → Human: Bring your own work team** (or the managed work team option, if shown; managed options may involve AWS staff and have different pricing, confirm before choosing) → choose the model(s) → select the metrics and the rating method → **Dataset** S3 location → **Results** S3 location → IAM service role → create the job. Then open the worker portal link as the reviewer and rate the 10 prompts. Read the result report.
- **CLI:** the same job exists through `aws bedrock create-evaluation-job` with a human evaluation configuration. The JSON for human evaluation (work team ARN, custom metrics, rating method) is unverified, run `aws bedrock create-evaluation-job help` and read the current API reference before attempting; do the first one in the console.
  ```bash
  aws bedrock get-evaluation-job --job-identifier <job-arn> --region ap-southeast-2
  aws bedrock list-evaluation-jobs --region ap-southeast-2
  ```
  Work team creation may use the SageMaker private workforce (`aws sagemaker create-workteam`); verify the flow in current docs before implementing.

#### Implementation checklist
1. Run the preflight for human evaluation in `ap-southeast-2`. If absent, write that down and stop M1 as "reading only" (this is a valid outcome).
2. Prepare 10 prompts, upload to S3.
3. Create the job in the console with yourself as the only reviewer; rate the answers.
4. Read the report. Write down: what you configured, how long setup took, what you would need for 5 real reviewers.
5. Fill in the first rows of the decision table.

**Checkpoint:** What does a human evaluation job add that Project 1's calibrated judge does not? Why is it a poor fit for a per-commit gate?

---

### Milestone 2 — Ground Truth and Augmented AI, compared (reading, optional try)
**Exam skills:** 5.1.3
**AWS cost:** $0 for reading; any try is bounded by a cap you set (and by availability, unverified)

#### Why this matters — a concrete scenario
Exam scenarios say "the team needs a managed labelling workflow with private reviewers and a review of low-confidence predictions". That points to Ground Truth (labelling jobs) or Augmented AI (human review loops), not to a DynamoDB table. But the guide warns the availability of both needs to be checked in current AWS documentation before planning around them. Do not build on a service that may be closed to new customers or limited in your Region.

#### How it works
```
three ways to collect a human judgement (comparison table, all from what you built or read):
 option                         who labels          setup                 cost shape               fits
 DynamoDB feedback + review file (Project 1 M9)  your team    FastAPI + table       pennies                 small teams, answer-level thumbs
 Bedrock human evaluation job (M1)               work team    job + team + role     per job + reviewer time  comparing models/prompts by people
 SageMaker Ground Truth / A2I                    private/vendor/public workforce   labelling job or flow definition + task UI   per labelled object + workforce   large annotation, custom task UI, review of low-confidence outputs
```
The table's columns for Ground Truth and A2I must be filled from the **current** documentation, not memory.

#### What changes
| File | What changes |
|---|---|
| `notes/m2_labelling.md` | New. The filled comparison table with doc links and the date read |
| `docs/decision-table.md` | Add the three-way comparison |

#### AWS resources
Reading milestone. Optional check of availability.
- **Console:** **Services → Amazon SageMaker AI** and look for **Ground Truth** and **Augmented AI** in the left navigation in your Region. If absent or marked as unavailable to new customers, record it.
- **CLI:** `aws sagemaker help | grep -i -E 'labeling|flow-definition|human'` to see whether the commands exist (existence of the commands does not mean the service accepts new customers; unverified).

#### Implementation checklist
1. Read the current docs pages for both services; note availability, supported task types and pricing shape.
2. Fill the comparison table with at least five columns: who labels, setup effort, cost shape, latency, exam phrase it matches.
3. Decide: no hands-on try unless both services are available and a labelling job costs under your cap.

**Checkpoint:** When is the DynamoDB review file the better answer than a managed labelling service, and when is it not?

---

### Milestone 3 — Managed agent evaluation (if available)
**Exam skills:** 5.1.7
**AWS cost:** low (a few traces; exact billing for managed agent evaluation is unverified)

#### Why this matters — a concrete scenario
An exam scenario asks how to evaluate an agent's tool use and reasoning "with minimal custom code". Project 1 scored trajectories with your own logs. A managed feature, where it exists, would score the same traces with built-in evaluators. Support differs by agent runtime and Region (guide). The lesson is whether the managed scores agree with yours and what each can see that the other cannot.

#### How it works
```
agent with traces (Domain 2 agent on AgentCore, or Bedrock Agents trace, or Project 1's own trajectory log)
   managed evaluation: select evaluators (e.g. task success, tool selection accuracy, tool parameter accuracy, helpfulness)
                       (evaluator names are unverified, read the console)
   run on N traces (use 5) ─► scores + explanations
compare, per trace:  managed score  vs  Project 1 agent_score.py result  vs  your own reading
```
Agent trace formats differ between managed agents and your own code. If your Domain 2 agent runs on a runtime this feature supports, use it; if not, this milestone is reading-only.

#### What changes
| File | What changes |
|---|---|
| `notes/m3_agent_eval.md` | New. Which runtime, which evaluators, scores side by side, disagreements and why |
| `data/agent_traces/` | New. 5 traces copied from your agent logs |
| `docs/decision-table.md` | Add managed vs own trajectory scoring |

#### AWS resources
- **Console:** the entry point depends on your agent runtime. For Bedrock AgentCore look under **Amazon Bedrock AgentCore** in the console for evaluation and observability pages (location and names unverified, the console changes often). For Bedrock Agents, open the agent's **Test** pane and inspect the trace instead. Configure evaluators, select traces, run.
- **CLI:** the evaluation API surface for agents is unverified. Run `aws bedrock-agentcore-control help` and `aws bedrock-agentcore help` (names unverified) and read the current documentation. Do not guess command names. If the CLI has no evaluation commands for your runtime, stay in the console.

#### Implementation checklist
1. Preflight: is managed agent evaluation available for your runtime and `ap-southeast-2`? If not, record and stop as reading-only.
2. If yes, run it on 5 traces.
3. Compare scores with your own scorer. Note any case where one saw something the other could not (for example reasoning text versus tool arguments).
4. Update the decision table.

**Checkpoint:** What can a managed evaluator not know that your golden `expected_tools` field does?

---

### Milestone 4 — Canary and A/B on live traffic (a 90/10 split you can read)
**Exam skills:** 5.1.2, 5.1.9
**AWS cost:** cents (a small request loop on a small model)

#### Why this matters — a concrete scenario
A new prompt passes the golden-set gate. A full cutover watching only HTTP errors would miss a quality regression that appears only on real phrasing. A 50% A/B test would expose half your users to the risk. The sensible rollout sends a small share to the new version, watches error rate, latency, guardrail rate and a quality metric, and rolls back on an alarm. The guide notes a lab cannot produce meaningful statistics, so the point is the **mechanism and the stop rule**, not a significance test.

#### How it works
```
request ─► split(request_key, weight=0.10)   deterministic hash of user/session id → "control" or "candidate"
              ├─ control   → version A  ─┐
              └─ candidate → version B  ─┴─► response + log {request_id, arm, latency, tokens, schema_ok, judge_sample?}
metrics per arm: error rate, p95 latency, schema failure rate, cost per answer, judge score on a 10% sample
stop rule (written first): candidate error rate > control + 2 pts, or schema failures > 3%, or judge score < control - 0.3
                           for 2 consecutive windows → route 100% back to control
managed alternatives to compare (design only, no build):
   Lambda alias weighted routing (e.g. 90/10 between two versions, with CodeDeploy canary configurations)
   API Gateway canary release on a stage
   AWS AppConfig gradual deployment with CloudWatch alarm rollback
   shadow copy: send a copy of live traffic to B, discard B's response, compare offline
```
Deterministic hashing matters: a user should see one arm for the session, otherwise their experience flips mid-conversation.

#### What changes
| File | What changes |
|---|---|
| `src/gapslab/split.py`, `ab_log.py` | New |
| `tests/test_split.py` | New. Ratio close to 10% over 10,000 ids; same id gets same arm |
| `notes/m4_canary.md` | New. The stop rule, the metrics, the four managed alternatives compared |
| `docs/decision-table.md` | Add canary vs A/B vs shadow vs gate |

#### AWS resources
Optional managed comparison: a Lambda alias with weighted routing.
- **Console:** **Lambda → Functions → (your function) → Versions → Publish new version**, then **Aliases → Create alias** `live` → pointing to version 1, **Weighted alias → Additional version** 2 at 10% → **Save**.
- **CLI:**
  ```bash
  aws lambda publish-version --function-name <fn> --region ap-southeast-2
  aws lambda create-alias --function-name <fn> --name live --function-version 1 \
    --routing-config 'AdditionalVersionWeights={"2"=0.1}' --region ap-southeast-2
  ```
  For an automatic rollback on an alarm, combine with CodeDeploy for Lambda (canary deployment configurations and alarm-based rollback); setup details are unverified here, check current docs before implementing.

#### Implementation checklist
1. Write the stop rule **before** any run.
2. Implement the deterministic splitter and test the ratio.
3. Send 200 requests from the golden-question set; log both arms; compute the per-arm table.
4. Write down why 200 requests cannot show statistical significance, and what sample size or time you would need in production.
5. (Optional) create the weighted alias in the console and read what it does and does not give you (no quality metric by itself).
6. Delete the alias and any extra Lambda versions after.

**Checkpoint:** Why does a weighted alias alone not tell you whether quality dropped?

---

### Milestone 5 — One QuickSight chart, then cancel (optional)
**Exam skills:** 5.1.8
**AWS cost:** **a per-user monthly subscription**, unverified amount, check the QuickSight pricing page. Skip this milestone if you do not accept a charge. The default is reading only.

#### Why this matters — a concrete scenario
Leadership asks for a weekly view they can slice by topic and candidate. CloudWatch dashboards and a static HTML report (Project 1 M11) handle fixed views. QuickSight handles interactive slicing but costs per user. The exam asks which reporting option fits an audience that "needs to explore the data" versus one that "needs an automated weekly summary".

#### How it works
```
scorecard CSV (from Project 1: case_id, candidate, topic, faithfulness, citation_ok, cost) ─► S3
QuickSight: data source (S3 manifest) ─► dataset ─► analysis: bar chart of faithfulness by topic and candidate
then: delete analysis and dataset, UNSUBSCRIBE (Manage QuickSight → Account settings → Unsubscribe) the same day
```
Do not leave the account subscribed.

#### What changes
| File | What changes |
|---|---|
| `notes/m5_quicksight.md` | New. Setup time, what the subscription asked for, the chart, the unsubscribe confirmation |
| `docs/decision-table.md` | Add CloudWatch dashboard vs HTML report vs QuickSight |

#### AWS resources
- **Console:** **Services → Amazon QuickSight → Sign up** (choose the edition and the Region; confirm price shown) → **Datasets → New dataset → Amazon S3** (manifest file) → **Create analysis → Visual types: Vertical bar chart** → drag `topic` to X, `faithfulness` to value, `candidate` to group → publish nothing. Then **Manage QuickSight → Account settings → Delete account / Unsubscribe** (exact menu names unverified).
- **CLI:** `aws quicksight help` lists the commands (`create-data-source`, `create-data-set`, and so on); account deletion is a console action in the guide's experience (unverified for the CLI). The S3 manifest and the IAM permission for QuickSight to read the bucket are the usual stumbling blocks.

#### Implementation checklist
1. Decide yes or no on the subscription charge. If no, write the comparison from the pricing page and docs and mark the milestone reading-only.
2. If yes: export the CSV, build one chart, take notes, unsubscribe the same day.
3. Confirm in **Billing** the next day that no recurring charge remains.

**Checkpoint:** What would change your answer from "CloudWatch dashboard plus S3 HTML" to "QuickSight"?

---

### Milestone 6 — Embedding drift simulation
**Exam skills:** 5.2.4
**AWS cost:** cents (embedding 30 questions and 12 documents twice)

#### Why this matters — a concrete scenario
Six months after launch, answers about one carrier get worse. Nothing was deployed. The embedding model behind the index was updated, or new documents were embedded with a different model than old ones, so queries and passages no longer line up. Real drift needs elapsed time and changing data, so you simulate it: embed with model A, re-embed with model B, and see how much the top results change. Then write down which production signals would reveal it.

#### How it works
```
questions Q (30), documents D chunked (≈ 120 chunks)
index_A = embed(D, model A)        top3_A(q) = top-3 chunk ids for each q using embed(q, A)
index_B = embed(D, model B)        top3_B(q) = same with model B
mixed   = documents embedded with A, queries embedded with B  (the "silent mismatch" case)
overlap@3 = |top3_A ∩ top3_B| / 3  averaged over Q
report:  overlap(A,B), overlap(A, mixed), recall@3 against expected passage for each setup
signals in production: falling top-1 score distribution, rising "no answer" rate, falling user thumbs, canary similarity drift
                       (Project 1 M11), retrieval diagnostics verdict "embedding_mismatch" (Project 2 M6)
```
Two embedding models, for example Titan Text Embeddings V2 and another embedding model available in your Region. Model availability in `ap-southeast-2` is unverified, check preflight. Dimensions may differ; the "mixed" case then fails outright, which is also a result.

#### What changes
| File | What changes |
|---|---|
| `src/gapslab/drift_sim.py` | New |
| `data/docs/` | New. 12 synthetic documents and 30 questions with expected passage ids |
| `notes/m6_drift.md` | New. The three numbers and the production signal list |

#### AWS resources
No new resources. Bedrock Runtime only.
- **Console:** **Bedrock → Playgrounds** does not offer embeddings in all layouts; use the code path.
- **CLI:**
  ```bash
  aws bedrock-runtime invoke-model --model-id <embedding-model-id> --region ap-southeast-2 \
    --body '{"inputText":"customs hold"}' --cli-binary-format raw-in-base64-out out.json
  ```
  Request body shape differs per embedding model, read the model's current docs.

#### Implementation checklist
1. Embed documents and questions with model A and B; compute overlap and recall.
2. Run the "mixed" case; record what breaks.
3. List five production signals that would reveal each case.
4. Add a line to the decision table: "what detects embedding drift" with the cheapest first.

**Checkpoint:** Why can drift occur when nothing was deployed? Which cheap check would catch the mixed case before users do?

---

### Milestone 7 — The decision table and cleanup
**Exam skills:** 5.1.2, 5.1.3, 5.1.5, 5.1.7, 5.1.8, 5.1.9, 5.2.4
**AWS cost:** stops the meter

#### Why this matters — a concrete scenario
Exam questions in this domain give a symptom and several plausible fixes and ask for the best one under cost and effort limits. People who do well can say what evidence would rule each option in or out. The decision table is that skill written down once.

#### How it works
```
docs/decision-table.md  (one row per need)
 need                                   best fit                         why not the alternatives                 cost / effort
 compare models, repeatable             Bedrock automated evaluation job  human job: slow; judge: custom code      low
 rubric the built-ins lack              custom LLM judge + calibration    built-in: no such metric                 per-call
 subjective tone / brand voice          human evaluation job              judge biased toward length/confidence    reviewer time
 large annotation with custom UI        Ground Truth (if available)       DynamoDB file: no workforce mgmt         per object
 block regressions per commit           pipeline gate with golden set     human job too slow                       low
 validate after deploy                  scheduled canary + drift          gate ran before the change               very low
 limit blast radius of a new version    weighted alias / canary release   A/B 50%: exposes too many users          low
 interactive slicing for managers       QuickSight                        CloudWatch: fixed views                  per user
 detect embedding drift                 retrieval canary + diagnostics    waiting for complaints                   low
```
(Rows are starting points; fill in your own findings from M1 to M6.)

#### What changes
| File | What changes |
|---|---|
| `docs/decision-table.md` | Final |
| `notes/` | Kept |
| AWS | Everything removed |

#### AWS resources
- Delete evaluation jobs and their S3 prefixes. **Console:** **Bedrock → Evaluations → select → Delete**. **CLI:** `aws bedrock stop-evaluation-job --job-identifier <arn>` for running jobs; deletion command is unverified, check `aws bedrock help`.
- Delete the work team if you created one (**SageMaker AI → Ground Truth → Labeling workforces → Private → delete team**; CLI `aws sagemaker delete-workteam --workteam-name <name>`, verify with help) and the Cognito user pool it created.
- Unsubscribe from QuickSight (M5) and verify in **Billing**.
- Delete Lambda aliases and extra versions from M4: `aws lambda delete-alias --function-name <fn> --name live`.
- Delete S3 prefixes: `aws s3 rm s3://<bucket>/gapslab/ --recursive`.

#### Implementation checklist
1. Complete the decision table from your own notes.
2. Run the deletions above.
3. Check **Billing → Bills** the next day for any stray charge (QuickSight, SageMaker, Cognito).
4. Never commit `.env`, API keys, or account IDs.

---

## Definition of done

The guide gives no definition of done for the gap features. These criteria are this plan's own.
- [ ] For each of the six gaps there is a note stating: what I did or read, the date, what is available in `ap-southeast-2`, what it cost.
- [ ] Every "unverified" item you relied on is now marked verified or still unverified in the note, with the doc page you used.
- [ ] M4: the splitter keeps the same user on the same arm and the observed share is within 2 points of 10% over 10,000 ids; the stop rule is written before the run.
- [ ] M6: overlap and recall numbers exist for A, B and the mixed case.
- [ ] `docs/decision-table.md` has at least eight rows and names the alternative rejected in each.
- [ ] No QuickSight subscription, evaluation job, work team, alias or log group remains.

---

## Cost, Region, and account notes

- The guide says to check current documentation for availability, supported models and pricing in your Region before each of these features. Treat every availability claim here as unverified.
- **QuickSight** is the largest recurring risk: a per-user subscription. Unsubscribe the same day.
- **Human evaluation jobs and labelling jobs** bill for model calls, S3 and, in some options, the managed workforce. Use your own work team of one.
- **Canary and A/B** costs are only model calls in this lab. A weighted Lambda alias is free beyond the Lambda usage.
- The guide's general warning applies: evaluation work leaks money quietly through repeated full-set judge runs, evaluation jobs started on a large dataset, and schedules left running.
- Never commit `.env`, API keys, or account IDs.

---

## Stretch ideas

Build a shadow deployment for M4 (copy of traffic to B, response discarded, offline comparison). Wire the M4 stop rule to a CloudWatch alarm and an AWS AppConfig rollback. Add a pairwise judge to the M1 comparison and compare it to your human ratings. Extend M6 to run on a schedule against a small fixed question set and publish the overlap as a metric (this is the same shape as the Project 1 canary).

---

## Concept docs I suggest we write as we go

- `human_vs_llm_vs_automated_evaluation.md` (before M1): who judges, what it costs, where each wins
- `managed_labelling_services_overview.md` (before M2): what the services are and the availability caveats
- `safe_rollout_patterns.md` (before M4): canary, A/B, shadow, weighted alias, and the stop rule
- `embedding_drift_signals.md` (before M6): what drifts, what you can observe cheaply
