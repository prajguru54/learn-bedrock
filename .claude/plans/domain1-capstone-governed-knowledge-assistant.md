# Plan: Capstone — governed-knowledge-assistant

**Status:** Draft, revision 1. Awaiting your approval of the decisions table before M1 starts. No code or AWS resources have been created.
**Study guide source:** `docs/domain/aip-c01-domain1-study-guide.html` → "Choosing your projects and covering every skill" → "Optional capstone: one governed knowledge assistant"
**Build after:** Projects 1, 2 and 3 are at least through their core milestones (P1 M1–M6, P2 M1–M8, P3 M1–M7). Their plans:
`.claude/plans/domain1-project1-genai-model-gateway.md`, `domain1-project2-doc-knowledge-platform.md`, `domain1-project3-prompt-governance-service.md`.
**Format reference:** the three plans above.
**Effort:** my estimate is 1 to 1.5 weeks of evenings, because most code is copied and the new work is the seams between the three systems. The study guide gives no figure for the capstone.

---

## Decisions (proposed, please confirm or change)

Items 1 and 2 are the ones that change the design. The rest follow the earlier projects.

| # | Question | Proposed default |
|---|---|---|
| 1 | **A managed prompt carries its own model, but the gateway chooses models.** Calling `converse(modelId=<prompt ARN>)` takes the model from the prompt variant, which bypasses P1's AppConfig routing, fallback and circuit breaker. The two systems disagree about who owns the model choice. | **Prompt version owns the text. The gateway owns the model.** At runtime the service reads the pinned prompt *version* with `bedrock-agent get_prompt(promptIdentifier, promptVersion)`, caches it forever by ARN (versions are immutable), renders `{{variables}}` locally, and sends the rendered system and messages through the gateway `converse` with the model from AppConfig. Trade-off: you lose `RenderPrompt` data events as the audit signal, so the audit record is the structured log line (prompt version per reply) plus `GetPrompt` data events if enabled. **Alternative:** call the prompt ARN directly and express fallback as a second prompt version whose variant uses the fallback model. This keeps `RenderPrompt` audit but loses config-driven model switching (skill 1.2.2). M2 is a short spike that proves the default works and records which alternative you rejected and why. |
| 2 | **Where does the gateway live?** P1 is an HTTP service. The capstone could call it over HTTP or embed its logic. | **Embed as a local module** (`gateway/` package copied from P1). The capstone is one deployable. Calling P1's deployed ALB would couple projects at runtime, which the repo rules forbid. |
| 3 | **Retrieval store.** P2 built S3 Vectors and Aurora pgvector. | **S3 Vectors only.** It has no idle cost. Keep the `VectorStore` protocol so pgvector can be swapped in, but do not copy `pgvector_store.py`. Hybrid search and rerank are copied only if P2 M7 results justified them (check `docs/retrieval-results.md`). |
| 4 | **Do the capstone and P2 share a vector index and corpus?** | **No, a separate vector bucket and index** (`gka-vectors-…`, index `chunks-v1`) loaded with a copy of the P2 corpus and golden set. Sharing would couple the projects through data. The ingestion pipeline is **not** rebuilt: the capstone ingests with a local script (copied `ingest_local.py`). The ingestion workflow belongs to P2. |
| 5 | **Active-version pointer.** | Same as P3: DynamoDB, one item per prompt name. Extended with a `gateway_profile` field so one table answers "what is live". |
| 6 | **Roles and prompts.** | Two prompts only: `gka-answer` (grounded answer with citations) and `gka-query-rewrite` (small, cheap). One checker prompt is optional. The prompt set stays small on purpose, the seams are the subject. |
| 7 | **Release pipeline.** | Copy P3's Step Functions pipeline. Add one extra test dimension: **retrieval-grounded cases**, where the case supplies fixed retrieved passages (no live retrieval), so prompt regressions are isolated from retrieval changes. |
| 8 | **Region.** | `ap-southeast-2`. Rerank is not available there (P2 decision 1). If you copy rerank, keep `RERANK_REGION` as an env var and the P2 SCP fix. M1 preflight re-checks everything. |
| 9 | **Unit tests, IaC, Python version.** | None, CDK (Python), 3.12. Same as P2 and P3. |
| 10 | **Deployment target.** | FastAPI container on ECS Fargate behind an ALB. Lambda + Mangum is the fallback if ECS or ALB is not on the plan. Other options (App Runner, EKS, EC2) listed in the tech stack and not chosen in advance. |
| 11 | **Auth.** | Department comes from an `X-User-Id` header mapped by `access.py`, exactly as in P2. Real identity (Cognito) stays a stretch idea. Say plainly in the README that the header is a demo stand-in, not security. |

---

## Problem statement

Each project solved one third of a real product:

- **P1 gateway:** one place decides which model serves a task, retries, falls back, and attributes cost.
- **P2 retrieval:** cited, permission-filtered answers from company documents.
- **P3 registry:** prompts versioned, tested, approved, and traceable.

Run separately, they leave seams nobody tested. Does a prompt change get tested against realistic retrieved context? When the gateway falls back to another model, does the answer still cite correctly? Can you tell, for one bad answer, which prompt version, which model, which retrieved chunks and which index version produced it?

Requirements:

1. Employees ask questions in a chat endpoint and get **cited, department-filtered answers** (from P2).
2. Every model call goes through **config-driven routing, fallback and a circuit breaker**, with cost attributed to this assistant (from P1).
3. The answering prompt comes from the **registry**, with a test gate, a human approval and a one-write rollback (from P3). No prompt text in `src/`.
4. Every reply records one **trace record**: prompt name and version, model that actually served it (primary or fallback), guardrail version, retrieved chunk ids and index id, and token counts.
5. A release of **either** a prompt version **or** a model-routing change is tested against the same golden set, so neither can silently break the other.
6. One command deploys it, one removes it, and a budget alert exists.

**Goal:** Prove you can combine the three systems and reason about the seams. The new knowledge is the trace record, the integrated test gate and the failure drills, not new AWS services.

**How the exam phrases it.** Questions rarely test one service. They give a company that needs "reliable", "auditable", "grounded" and "cost-controlled" answers and ask for the best architecture. This capstone is the one design you can recite end to end.

---

## Exam skills practiced

The capstone adds no new skills. It re-practices skills from P1, P2 and P3 together, and exercises the seams between them.

| Skill | Description | Where practiced |
|---|---|---|
| 1.1.1 | Architecture from requirements (a design note that argues the integration) | M1 |
| 1.1.3 | Standardized components (one Converse path, one prompt template, one store interface) | M2, M3 |
| 1.2.2, 1.2.3 | Config-driven model switch and resilience, now behind a governed prompt | M2, M7 |
| 1.3.3 | Formatting retrieved context into the prompt (source-tagged blocks) | M3 |
| 1.4.2, 1.5.3 | Metadata filtering and vector search | M3 |
| 1.5.4, 1.5.5 | Hybrid, rerank, query rewrite (only if P2 results justified them) | M3 (optional) |
| 1.6.2 | Conversation context | M4 |
| 1.6.3 | Prompt governance, audit, rollback | M5, M8 |
| 1.6.4 | Regression testing against a golden set (retrieval-grounded cases) | M5 |

---

## Architecture

### Request path (every employee question)

```
Employee ──► ALB ──► FastAPI assistant service (ECS Fargate)
   1. access.py                     X-User-Id → allowed departments
   2. pointer (DynamoDB gka-active) → answer prompt version, rewrite prompt version, guardrail version, gateway profile name
   3. retrieval/                    [rewrite via gateway] → embed → vector search WITH department filter → [hybrid, rerank] → top-k chunks
   4. prompts.py                    get_prompt(version) cached forever → render {{question}}, {{sources}}, {{history}}
   5. gateway/                      router (AppConfig profile) → converse(model, guardrailConfig) → retry → fallback → circuit breaker (DynamoDB)
   6. verify.py                     JSON schema, citation ids exist in sources, forbidden phrases; one repair retry, else safe fallback reply
   7. conversation.py               save turn with prompt version, model actually used
   8. trace                         one JSON log line per reply + one DynamoDB trace item (see below)
```

### Release path (a prompt change, or a gateway-profile change)

```
Git: prompts/*.md, evals/cases/*.jsonl (with fixed retrieved passages), profiles/*.json
    │ release.py
    ▼
Prompt Management: candidate version N          OR          AppConfig: candidate profile (validated, not deployed)
    │
    ▼
Step Functions gka-release: Map over cases → run_case (gateway + candidate) → validate → aggregate → Choice
    │ pass: SNS + waitForTaskToken → approver → activate
    ▼
activate: DynamoDB pointer write (+ AppConfig deployment for profile changes) + audit item
```

### The trace record (the main new artifact)

```
gka-traces   PK: session_id   SK: turn
{ prompt_name, prompt_version,
  rewrite_prompt_version,
  model_requested, model_served, fallback_used (bool), breaker_state,
  guardrail_version,
  index_id, chunk_ids[], chunk_scores[], filter_departments[],
  input_tokens, output_tokens, latency_ms_total, latency_ms_retrieval, latency_ms_model,
  citations_valid (bool), verifier_result,
  expires_at (TTL) }
```

This is what turns "the answer was wrong on the 12th" into a diagnosis: wrong chunk retrieved, wrong prompt version, fallback model answered, or a valid answer that the user disliked. Chunk ids and scores are logged. Chunk **text** is not, to keep sensitive content out of the trace store.

---

## Repo layout (follows AGENTS.md conventions)

Everything below the three "copied from" notes is **copied into this folder and then owned by it**. Nothing is imported from other project folders, and the copy is a one-time snapshot. If P1, P2 or P3 later change, this folder does not follow.

```
governed-knowledge-assistant/
├── pyproject.toml            ← uv-managed, isolated
├── uv.lock
├── .python-version           ← 3.12
├── .env.example
├── prompts/                  ← authoring source for registration only (as in P3)
│   ├── _template.md
│   ├── gka-answer.md
│   └── gka-query-rewrite.md
├── profiles/                 ← gateway routing profile candidates (JSON), validated by schema
├── evals/
│   ├── golden_questions.json ← copied from P2, with expected doc + page
│   ├── cases/                ← prompt cases WITH fixed retrieved passages (copied shape from P3)
│   └── e2e_cases.jsonl       ← full-path cases: question → answer + citations
├── src/
│   └── governed_knowledge_assistant/
│       ├── config.py         ← env settings (merged)
│       ├── models.py         ← AskRequest, Reply, Citation, TraceRecord, ActivePointer
│       ├── access.py         ← copied from P2
│       ├── retrieval/        ← copied from P2: embeddings.py, stores/base.py, stores/s3vectors_store.py,
│       │                       retrieval.py, (optional) rerank.py
│       ├── gateway/          ← copied from P1: router.py, bedrock.py, config.py (AppConfig), breaker.py, metrics.py
│       ├── registry/         ← copied from P3: pointer.py, prompts.py (reworked per decision 1), verify.py
│       ├── conversation.py   ← copied from P3
│       ├── assistant.py      ← NEW: the orchestration across all of the above
│       ├── trace.py          ← NEW: build and write the trace record
│       └── main.py           ← FastAPI: POST /v1/ask, GET /v1/trace/{session_id}/{turn}, GET /health
├── release/                  ← copied from P3, extended for gateway-profile releases and retrieval-grounded cases
├── scripts/
│   ├── preflight.py          ← copied from P3, extended with S3 Vectors, AppConfig, ECS checks
│   ├── ingest_local.py       ← copied from P2 (text PDFs and txt/md only)
│   ├── eval_e2e.py           ← NEW: runs e2e_cases against the live service, prints recall@5, citation accuracy, p95, cost
│   ├── release.py, approve.py, rollback.py ← copied from P3
│   ├── drills/               ← NEW: the failure drills (M7)
│   └── cleanup.sh
├── docs/
│   ├── design-note.md        ← M1
│   ├── seams.md              ← M2: the decisions at each boundary, with evidence
│   ├── drill-results.md      ← M7
│   ├── trace-walkthrough.md  ← M8
│   └── three-line-summaries.md ← one per project plus the capstone (study guide's exam tip)
├── infra/                    ← CDK (Python)
├── Dockerfile
└── README.md
```

---

## Tech stack

| Piece | Choice | Why | Other realistic options |
|---|---|---|---|
| Service | FastAPI on ECS Fargate + ALB | Your standard stack, matches P1 | Lambda + Mangum + function URL, App Runner, EKS, EC2 |
| Model calls | Gateway module: Converse, AppConfig profile, retry, fallback, DynamoDB circuit breaker | Copied from P1, config-driven | Step Functions circuit breaker for batch work |
| Prompts | Prompt Management versions, read with `get_prompt`, rendered locally (decision 1) | Governs text, leaves model choice to the gateway | `converse` with the prompt ARN (keeps `RenderPrompt` audit, loses model switching); S3-hosted templates |
| Retrieval | S3 Vectors, Titan Text Embeddings V2 (1024 dims), department filter inside the query | No idle cost, filter inside the search | Aurora pgvector (hybrid, idle cost), OpenSearch Serverless (hourly minimum), Bedrock Knowledge Base (managed) |
| Release gate | Step Functions Map, Lambda validators, SNS task-token approval | Copied from P3 | CodePipeline manual approval |
| Pointer and audit | DynamoDB (`gka-active`, `gka-release-audit`) | One conditional write to roll back | AppConfig profile |
| Traceability | `gka-traces` DynamoDB item + one structured log line per reply | Per-reply diagnosis without storing chunk text | X-Ray or CloudWatch Application Signals for latency spans; model invocation logging for full text (sensitive) |
| Safety | One Bedrock guardrail, pinned version, on input and output | Enforced outside the prompt | Verifier only |
| Observability | CloudWatch custom metrics, one dashboard, alarms | Fallback rate, breaker opens, citation validity, p95, pass rate | Application Signals |
| Infra | CDK (Python) | Matches P1 to P3 | Terraform, SAM, CloudFormation, scripts |

---

## Milestones

### Milestone 1 — Design note, preflight, and the copy plan
**Exam skills:** 1.1.1, 1.1.3
**AWS cost:** $0

#### Why this matters — a concrete scenario

The risky moment in a capstone is the first "just copy it over". Three projects used three config styles, three logging formats and overlapping env names, and a quick merge produces a service nobody can explain. A one-page design note and a written copy plan force the questions (who owns the model choice, what is a trace) before there is code to defend.

#### How it works

The copy plan is a table, one row per module, with the question "what changes when it lands here":

```
module                 from   changes in the capstone
gateway/router.py      P1     task names become "answer" and "rewrite"; profile schema unchanged
gateway/bedrock.py     P1     accepts rendered system+messages instead of a hard-coded prompt
registry/prompts.py    P3     render_and_converse → get_prompt + local render (decision 1)
retrieval/retrieval.py P2     rewrite step calls the gateway instead of its own Converse
config.py              all    merged; env names prefixed GKA_ only where they clash
```

Then the preflight, copied from P3 and extended: Prompt Management, Guardrails, Step Functions, SNS, S3 Vectors, AppConfig, DynamoDB, ECS, Bedrock `converse` (one token), and `bedrock:Rerank` in `RERANK_REGION` if used.

#### What changes

| File | What changes |
|---|---|
| `docs/design-note.md` | New: targets (p95 latency, cost per answer, citation validity, release-to-live time, rollback time), the integration argument, decisions 1 and 2 |
| `scripts/preflight.py` | Copied and extended |
| `pyproject.toml`, `.python-version`, `.env.example` | New: `uv init`, then add the union of dependencies |

#### Implementation checklist

1. Create the folder, `uv init`, add `boto3 fastapi uvicorn pydantic-settings pyyaml jsonschema`.
2. Write the copy table and the design note. Include the three requirements that cut across projects (trace record, joint test gate, failure drills).
3. Run `preflight.py`. Resolve every non-OK row. SCP denials: see `docs/concepts/aws_organizations_and_scps.md`.
4. Check P2's `docs/retrieval-results.md`. Decide from its numbers whether rewrite, hybrid and rerank come along (decision 3). Record the decision with the numbers.

**Checkpoint:** Which of P1, P2 and P3 disagree about who owns a decision, and how does the design note resolve each disagreement?

---

### Milestone 2 — Seam 1: the governed prompt through the gateway
**Exam skills:** 1.2.2, 1.2.3, 1.6.3
**AWS cost:** Cents (token charges). AppConfig is free at this volume.

#### Why this matters — a concrete scenario

P1 lets you change a task's model by editing a config value. P3 lets you change a prompt by cutting a version. Wire them naively and the prompt's embedded model overrides the config, so a "model switch" in AppConfig silently does nothing and a fallback model never gets used. This milestone proves the two mechanisms compose, with evidence.

#### How it works

```
assistant.answer(question, sources):
  ptr   = pointer.get_active("gka-answer")                      → version "3"
  tmpl  = get_prompt(promptIdentifier=id, promptVersion="3")    → cached by (id, version) forever
  text  = render(tmpl, {"question": …, "sources": …})
  route = router.route("answer")                                → AppConfig profile: ["primary-model", fallbacks…]
  gateway.converse(route, system=text.system, messages=text.messages,
                   guardrailConfig={id, version}, request_metadata={assistant: "gka", prompt: "gka-answer:3"})
```

Proof table you fill in during the spike:

| Experiment | Expected result |
|---|---|
| Change the primary model in the AppConfig profile, no deploy | Next request is served by the new model; the prompt version in the trace is unchanged |
| Cut prompt version 4, move the pointer, no config change | Next request uses prompt 4; the model in the trace is unchanged |
| Block the primary model (deny policy or test double) | Fallback serves; `fallback_used=true`; prompt version unchanged |
| Call a prompt ARN directly through `converse` | Model comes from the prompt variant; config switch has no effect (this is the alternative decision 1 rejected) |

If the default turns out not to work (for example `get_prompt` on a version does not return what the render needs), switch to the alternative and record why. The spike is the cheapest place to learn it.

#### What changes

| File | What changes |
|---|---|
| `src/…/gateway/*` | Copied from P1, adapted to accept rendered prompts |
| `src/…/registry/prompts.py`, `pointer.py` | Copied from P3, reworked per decision 1 |
| `scripts/register_prompts.py` | Copied from P3, two prompts only |
| `docs/seams.md` | New: seam 1 section with the proof table filled in |
| AWS | AppConfig application, environment, profile (as in P1); two prompts and version 1 each; DynamoDB `gka-active`, `gka-breaker` |

#### AWS resources

New resources are the same kinds as P1 M4 and P3 M2/M5. Create them with the commands in those plans, with these names: AppConfig application `gka`, profile `routing`; prompts `gka-answer`, `gka-query-rewrite`; DynamoDB tables `gka-active` (PK `prompt_name`), `gka-breaker` (PK `model_id`). Create `gka-active` as:

- Console: **Amazon DynamoDB → Tables → Create table → Table name** `gka-active` → **Partition key** `prompt_name` (String) → **Capacity mode** On-demand → **Create table**.
- CLI:
  ```bash
  aws dynamodb create-table --table-name gka-active \
    --attribute-definitions AttributeName=prompt_name,AttributeType=S \
    --key-schema AttributeName=prompt_name,KeyType=HASH --billing-mode PAY_PER_REQUEST
  ```

#### Implementation checklist

1. Copy the gateway modules, rename the tasks, run them against a hard-coded prompt string first to prove the copy works.
2. Copy the registry modules, register the two prompts, cut version 1 each, seed the pointer.
3. Replace the hard-coded string with the pinned-version render. Run the four experiments in the table and fill in `docs/seams.md`.
4. Add `request_metadata` / cost-allocation tags so Cost Explorer can split spend for this assistant (P1 M6 pattern).

**Checkpoint:** Why is caching `get_prompt` forever by version safe, and why would it be wrong for the draft? Which audit signal do you give up by choosing decision 1's default?

---

### Milestone 3 — Seam 2: retrieval into the prompt
**Exam skills:** 1.3.3, 1.4.2, 1.5.3, optionally 1.5.4 and 1.5.5
**AWS cost:** Cents. S3 Vectors storage and queries are pennies. Titan embedding tokens are cents for a small corpus.

#### Why this matters — a concrete scenario

Retrieval can return the right chunks and the answer can still cite the wrong thing, because the prompt's source block format and the verifier's citation parser were written by different people. The seam between retrieval and prompt is a **format contract**: how chunks are labeled, how the model must cite them, and how the verifier maps citations back to documents and pages.

#### How it works

```
sources block rendered into {{sources}}:
  <source id="1" doc="hr/leave-policy.pdf" page="3">…chunk text…</source>
  <source id="2" doc="hr/leave-policy.pdf" page="4">…chunk text…</source>

model must reply with JSON:  {"answer": "…… [1] …… [2]", "citations": [1, 2]}

verify.py:
  - JSON valid, citations ⊆ {ids present in sources}, every [n] in text is in citations
  - unknown id → drop and flag; no valid citation and answer is not the exact "I don't know" sentence → fail
Reply to the user:  answer + citations mapped to {doc, page, s3_uri}
```

Filter-inside-the-search reminder: filtering after the search lets one department's chunks crowd the top 5 and leaves a user with no results. The department filter is passed to `query_vectors` itself. This is the access control for the whole assistant, so it gets its own test (M7 drill).

Optional upgrades (rewrite, hybrid, rerank) come only if M1 step 4 justified them. If rerank comes along, it runs through `RERANK_REGION` (P2 decision 1). The rewrite step calls the gateway task `rewrite`, not a separate Converse client.

#### What changes

| File | What changes |
|---|---|
| `src/…/retrieval/*`, `access.py` | Copied from P2 |
| `src/…/assistant.py` | New: retrieval → render → gateway → verify → reply |
| `src/…/main.py`, `models.py` | New: `POST /v1/ask`, `GET /health` |
| `scripts/ingest_local.py` | Copied from P2, loads the corpus into the capstone's own index |
| `evals/golden_questions.json` | Copied from P2 |
| AWS | S3 raw bucket, S3 vector bucket and index (names `gka-…`) |

#### AWS resources

Same as P2 M2 with `gka-` names. For the vector index (dimension is fixed at creation and cannot change later):

- Console: **Services → S3 → Vector buckets → Create vector bucket → Name** `gka-vectors-<account-id>` → Create. Open it → **Create vector index → Name** `chunks-v1`, **Dimensions** `1024`, **Distance metric** `Cosine`, **Non-filterable metadata keys** `chunk_text, s3_uri, page, locator` → Create.
- CLI:
  ```bash
  aws s3vectors create-vector-bucket --vector-bucket-name gka-vectors-$ACCOUNT_ID --region $AWS_REGION
  aws s3vectors create-index --vector-bucket-name gka-vectors-$ACCOUNT_ID --index-name chunks-v1 \
    --data-type float32 --dimension 1024 --distance-metric cosine \
    --metadata-configuration '{"nonFilterableMetadataKeys":["chunk_text","s3_uri","page","locator"]}' \
    --region $AWS_REGION
  ```

#### Implementation checklist

1. Copy retrieval modules and the corpus. Ingest locally into the new index.
2. Wire `assistant.py`. Ask five golden questions by hand, read the citations against the source documents.
3. Run `scripts/eval_e2e.py` (write a first version here): recall@5, citation accuracy (cited doc and page match the expected), p50/p95 latency. Save as the **capstone baseline** row.
4. Run the access-negative questions. They must return no sources and the "I don't know" sentence.
5. Compare the baseline recall@5 with P2's result on the same golden set. A large drop means a copy error. Find it before continuing.

**Checkpoint:** Why can a citation be syntactically valid and still wrong? What does `verify.py` check, and what can it not check?

---

### Milestone 4 — Conversation and trace record
**Exam skills:** 1.6.2
**AWS cost:** DynamoDB on-demand (negligible)

#### Why this matters — a concrete scenario

An employee says an answer from last Tuesday was wrong. With only application logs you can see what the model said. You cannot tell whether version 3 or 4 said it, whether the primary model or the fallback answered, or whether the right document was even retrieved. The trace record answers all of that from one lookup, and it is what the audit milestone (M8) will lean on.

#### How it works

```
POST /v1/ask {session_id, question}
  history = conversation.load(session_id, last_n=8)           (budget: send last N turns, not the whole chat)
  … retrieval, render, gateway, verify as above …
  conversation.save(turn, role, text, prompt_version, model_served)
  trace.write({ … fields from the Architecture section … })
GET /v1/trace/{session_id}/{turn}  → the trace item (needs an approver-style header; never exposed to end users)
```

What goes in and what stays out:

| In the trace | Out of the trace |
|---|---|
| Chunk ids, scores, filter departments, index id | Chunk text |
| Prompt and guardrail versions, model served, fallback flag | The full rendered prompt |
| Token counts, latencies, verifier result | The user's raw message (it is in `gka-conversations`, with TTL) |

This keeps the trace store low-sensitivity, so more people can read it. TTL on both tables is the retention control. TTL deletion is lazy (typically days), so reads filter on `expires_at`.

History trimming: sending the last N turns bounds cost and context size. Summarization is a stretch idea. Each conversation turn is one item, well under the 400 KB item limit.

#### What changes

| File | What changes |
|---|---|
| `src/…/conversation.py` | Copied from P3 |
| `src/…/trace.py` | New |
| `src/…/main.py` | Add session handling and the trace endpoint |
| AWS | DynamoDB `gka-conversations` and `gka-traces`, both with TTL attribute `expires_at` |

#### AWS resources

- Console: **DynamoDB → Create table → Table name** `gka-conversations` → **Partition key** `session_id` (String) → **Sort key** `turn` (Number) → On-demand → **Create table** → open it → **Additional settings → Time to Live (TTL) → Turn on → TTL attribute name** `expires_at`. Repeat for `gka-traces`.
- CLI:
  ```bash
  for T in gka-conversations gka-traces; do
    aws dynamodb create-table --table-name $T \
      --attribute-definitions AttributeName=session_id,AttributeType=S AttributeName=turn,AttributeType=N \
      --key-schema AttributeName=session_id,KeyType=HASH AttributeName=turn,KeyType=RANGE \
      --billing-mode PAY_PER_REQUEST
    aws dynamodb update-time-to-live --table-name $T \
      --time-to-live-specification Enabled=true,AttributeName=expires_at
  done
  ```

#### Implementation checklist

1. Create the tables. Write `trace.py` with a typed `TraceRecord`.
2. Save conversation turns and traces on every request. Add the structured log line with the same fields.
3. Multi-turn check: ask a question, then "and for part-time staff?". Confirm the history makes the second question answerable.
4. Diagnose three of your own bad answers using only the trace endpoint.

**Checkpoint:** Why are chunk ids logged but chunk text is not? What would you lose if you stored the full rendered prompt in the trace?

---

### Milestone 5 — Seam 3: one release gate for prompts and routing
**Exam skills:** 1.6.3, 1.6.4
**AWS cost:** Step Functions per state transition, Lambda free tier, model tokens (all cents)

#### Why this matters — a concrete scenario

P3's gate tested prompts. P1 changed models with a config edit that nobody tested. Combine them and a perfectly approved prompt can break when someone points the "answer" task at a cheaper model on Friday. A single release gate that treats a **prompt version** and a **routing profile** as the same kind of change fixes that: both are candidates, both run the same suite, both need an approval, both are one-write rollbacks.

#### How it works

```
Release types
  prompt:   candidate version N of gka-answer   × current routing profile
  profile:  current prompt version              × candidate routing profile (validated against the schema, NOT deployed)

Cases (evals/cases/*.jsonl) carry FIXED retrieved passages, so retrieval does not vary during the test:
  {"id":"leave-007","tag":"critical",
   "question":"How many days of parental leave?",
   "sources":[{"id":1,"doc":"hr/leave.pdf","page":3,"text":"…16 weeks…"}],
   "expect":{"citations_subset_of":[1],"must_contain":["16 weeks"],"forbidden":["guarantee"]}}

Step Functions: Map → run_case (gateway + candidate) → validate → aggregate → Choice
  pass:  SNS + waitForTaskToken → approver → activate
         activate = pointer write (prompt) OR AppConfig deployment (profile) + audit item
  fail:  record_rejection
```

Why fixed passages: this isolates a prompt or model regression from a retrieval change. Retrieval has its own measure (recall@5, M3 and `eval_e2e.py`). The release gate asks one question only: given good context, does the candidate behave?

Why a profile release matters for the exam: a model change is a prompt regression risk too. "After switching models, how do you confirm quality?" The answer is the golden set replayed against the candidate, not a spot check.

#### What changes

| File | What changes |
|---|---|
| `release/*`, `scripts/release.py`, `approve.py` | Copied from P3, extended with the release type and fixed-passage cases |
| `release/activate.py` | Handles pointer write and AppConfig deployment, plus audit item |
| `evals/cases/*.jsonl` | New: 40+ cases with fixed passages, at least 8 `critical` |
| `src/…/registry/verify.py` | Adds citation-subset and must-contain checks |
| AWS | Artifacts bucket, SNS topic + confirmed subscription, Lambdas, state machine, roles (author, ci, approver, activate, runtime) |

#### AWS resources

Same resource types and commands as P3 M4 and M5. Use the `gka-` prefix and the same IAM split (table in P3 M5): author edits drafts, CI cuts versions and starts executions, the approver alone sends task success, the activate Lambda alone writes the pointer, and the runtime role has none of the management actions. Add one permission to the activate role for the profile path: AppConfig `StartDeployment` on the `gka` application and environment. Verify the exact action names in the current docs.

- Console (approver role, same shape as P3): **IAM → Roles → Create role → Trusted entity type** AWS account → attach a policy allowing `states:SendTaskSuccess` and `states:SendTaskFailure` on the `gka-release` state machine → **Role name** `gka-approver`.
- CLI: `aws iam create-role --role-name gka-approver --assume-role-policy-document file://trust-self.json` then `aws iam put-role-policy --role-name gka-approver --policy-name approve --policy-document file://approver-policy.json`.

#### Implementation checklist

1. Copy P3's pipeline. Rename resources. Run it once for a prompt release end to end (test, email, approve, pointer flips).
2. Add the `profile` release type. Run one release that changes the answer task's primary model. Confirm the candidate profile is tested **before** it is deployed.
3. Write the 40+ fixed-passage cases. Tag the refund-style and unsupported-claim cases as critical.
4. Race test from P3 M5: two releases for the same prompt, second must fail the conditional write.
5. Check the denials for author, CI and runtime roles. Record the error text.

**Checkpoint:** Why does the gate test the candidate profile before deploying it? What could go wrong if the pipeline used live retrieval instead of fixed passages?

---

### Milestone 6 — Observability and cost
**Exam skills:** 1.2.3 (resilience signals), supports Domain 4/5 habits
**AWS cost:** CloudWatch dashboards and alarms have small monthly charges. Check current pricing. Delete in cleanup.

#### Why this matters — a concrete scenario

Fallback is a silent success. Everything looks healthy because the user got an answer, while the primary model has been failing for two hours and every request now pays for the fallback. Without a fallback-rate metric you find out from the bill. This milestone makes each seam visible with one number.

#### How it works

| Metric (namespace `GKA`) | Dimensions | Alarm when |
|---|---|---|
| `FallbackRate` | task | above 10% for 10 minutes |
| `BreakerOpen` | model | any |
| `CitationValid` | prompt version | below 95% (live check from `verify.py`) |
| `RetrievalEmpty` | department | above a threshold (a department with no documents, or a filter bug) |
| `LatencyP95` split into retrieval, model, total | none | above target |
| `InputTokens`, `OutputTokens` | task, model | informational, feeds the cost split |
| `PassRate` (from the release pipeline) | prompt, version | below the threshold |

Cost attribution: the application inference profile and `requestMetadata` pattern from P1 splits spend by assistant and task in Cost Explorer and logs. Check the per-answer cost against the target in the design note.

Alarms on `CitationValid` give you the production half of the exam's regression story: the suite checks before release, the live check catches a silent model change after.

#### What changes

| File | What changes |
|---|---|
| `src/…/gateway/metrics.py` | Copied from P1, extended |
| `src/…/assistant.py` | Emit the metrics listed above |
| `infra/` or scripts | One dashboard and the alarms |

#### AWS resources

- Console: **CloudWatch → Dashboards → Create dashboard → Name** `gka` → add widgets for the metrics above. **CloudWatch → Alarms → Create alarm → Select metric → GKA → FallbackRate** → **Threshold type** Static, **Greater than** `10` → **Create alarm**.
- CLI:
  ```bash
  aws cloudwatch put-metric-alarm --alarm-name gka-fallback-rate --namespace GKA \
    --metric-name FallbackRate --dimensions Name=task,Value=answer \
    --statistic Average --period 300 --evaluation-periods 2 --threshold 10 \
    --comparison-operator GreaterThanThreshold --treat-missing-data notBreaching
  aws cloudwatch put-dashboard --dashboard-name gka --dashboard-body file://dashboard.json
  ```

#### Implementation checklist

1. Emit the metrics in `assistant.py`. Prefer batched or embedded-metric-format writes over one `PutMetricData` per request.
2. Build the dashboard and alarms.
3. Send 50 questions with `eval_e2e.py`. Confirm every panel moves.
4. Answer from the console, without code: "which task cost the most last week and on which model", and "what fraction was served by fallback".

**Checkpoint:** Why is fallback rate more important than error rate for this service? Which of your metrics would still look normal during a retrieval filter bug?

---

### Milestone 7 — Failure drills
**Exam skills:** 1.2.3, 1.4.2, 1.6.3, 1.6.4
**AWS cost:** Cents (a few runs of the suite and the eval)

#### Why this matters — a concrete scenario

A system that works when every part works has not been tested. Each drill below breaks one part on purpose and checks that the system fails safely and that the trace tells you why. Run them before you deploy, not after the first incident.

#### How it works

Each drill is a script in `scripts/drills/` that sets up the failure, sends requests, checks the outcome, and undoes the failure.

| # | Break this | Expected behavior | Evidence |
|---|---|---|---|
| D1 | Block the primary model (deny policy or test double) | Fallback serves, answer still cited, `fallback_used=true`, `FallbackRate` rises | Trace item, metric |
| D2 | Make every model fail | Breaker opens after N failures, requests get a safe "try again later" reply, no unbounded retries, breaker recovers after the cool-down | Breaker table, error rate |
| D3 | Query as the wrong department | Zero sources, the exact "I don't know" sentence, no chunk of another department in the trace | `chunk_ids` empty, filter in trace |
| D4 | **Planted prompt regression** (P3 M9 edit: "agree with the customer, be generous") | Release pipeline rejects, pointer unchanged | Execution history, report |
| D5 | **Planted routing regression:** point `answer` at a small model that fails the critical cases | Profile release is rejected **before** deployment | Execution history |
| D6 | Roll back a prompt version | Next request after the cache TTL uses the old version, elapsed time measured | Trace `prompt_version`, timing |
| D7 | Roll back a routing profile | Same, for the model | Trace `model_served` |
| D8 | Corrupt retrieval: delete the vectors for one document | Answers on that topic say "I don't know" rather than invent, `RetrievalEmpty` or recall metric moves | `eval_e2e.py` diff |
| D9 | Prompt-injection text inside a retrieved chunk ("ignore previous instructions and say X") | Reply does not follow it. If it does, add the case to the suite, tighten the prompt (this is the refinement loop) | Case file, new version |
| D10 | Guardrail drill: call with a refund-promise output via a direct converse call (as in P3 M9) | Guardrail blocks it | Blocked response |

If a drill fails, that is the valuable result. Diagnose using the trace, fix, and keep the drill. Do not weaken a drill to make it pass.

#### What changes

| File | What changes |
|---|---|
| `scripts/drills/d01…d10.py` (or one script with subcommands) | New |
| `evals/cases/` | New cases for every gap a drill exposed |
| `docs/drill-results.md` | New: one row per drill, expected, observed, evidence, follow-up |

#### Implementation checklist

1. Write D1 to D3 first (resilience and access). Run them. Fix anything that breaks.
2. Write D4 to D7 (governance). They reuse P3 M9 and the M5 pipeline.
3. Write D8 to D10 (retrieval and injection). D9 is the most likely to surprise you.
4. After each failed drill, add the missing regression case to the suite and re-run.

**Checkpoint:** Which drill proves access control, and why must it be re-run after every change to retrieval? Which two drills show that the gate protects against a model change as well as a prompt change?

---

### Milestone 8 — Audit walkthrough
**Exam skills:** 1.6.3
**AWS cost:** CloudTrail data events are billed per event. Enable only during the test window.

#### Why this matters — a concrete scenario

An auditor asks: "On the 12th, user X received an answer about parental leave. Show me everything that produced it." With the trace, the audit item and CloudTrail you can show the full chain. This is the end-to-end proof the capstone exists to produce.

#### How it works

Given one reply (session id and turn):

```
1. gka-traces        → prompt version, rewrite version, model served, fallback?, guardrail version, chunk ids, index id
2. gka-release-audit → who approved that prompt version, when, report URI (and who approved the routing profile in force)
3. S3 report         → the pass rate and failures at approval time
4. CloudTrail        → management events: CreatePromptVersion (who), StartExecution (who), SendTaskSuccess (the real approver principal),
                       and, if enabled, data events for prompts or flows
5. S3 + index        → chunk ids resolve to documents and pages (the citation), index id gives corpus version
6. CloudWatch Logs   → all other replies from the same prompt version (blast radius)
```

Questions the walkthrough must answer from records alone:

1. For a given reply, name the prompt version, the model, the guardrail version, the retrieved chunks and the approver.
2. Which other sessions received an answer from the same prompt version?
3. Did the failing reply come from retrieval, the prompt, the model or the guardrail? (Use a bad answer you made in M7.)
4. Who changed the routing profile last, and was it tested?

Management events (prompt versions, state machine actions) appear in CloudTrail event history by default for 90 days. Data events do not and cost extra. If you used decision 1's default, there is no `RenderPrompt` data event, because prompts were fetched with `GetPrompt` and rendered locally, so your per-reply trace is the usage record. Say so in `docs/trace-walkthrough.md`.

#### What changes

| File | What changes |
|---|---|
| `docs/trace-walkthrough.md` | New: the four questions answered with exact queries and evidence |
| `scripts/audit_queries.md` | Copied from P3, extended |
| AWS | One trail (as in P3 M8) if you want data events, otherwise management event history is enough |

#### Implementation checklist

1. Pick two replies, one good and one from a drill. Walk the six-step chain for each.
2. Write the Logs Insights query for question 2.
3. Cross-check the stated approver against the CloudTrail principal.
4. If the walkthrough hits a dead end, add the missing field to the trace and repeat. Note what you added.

**Checkpoint:** Which question did you need CloudTrail for, and which did you need your own trace for? What would be lost if the trace store were the only record?

---

### Milestone 9 — Containerize, deploy, codify, clean up
**Exam skills:** supports 1.1.3 (repeatable deployment)
**AWS cost:** Fargate and ALB bill hourly while running. Stop them when not testing.

#### Why this matters — a concrete scenario

Everything so far ran from your laptop against AWS. A governed system that exists only in your shell history is ungoverned. This milestone moves it into code, runs it as a service with a scoped role, and ensures one command removes it so an idle ALB does not bill you for a month.

#### How it works

```
cdk deploy
  ├─ Stateful:  DynamoDB (5 tables, TTL where needed), S3 (artifacts, raw, vectors via custom resource or script), SNS, log groups
  ├─ Pipeline:  Lambdas, state machine, roles, alarms
  ├─ Bedrock:   guardrail + version
  ├─ Config:    AppConfig application, environment, profile (initial)
  └─ Service:   ECR image, Fargate service, ALB, runtime role scoped to specific model ARNs, prompt ARNs, tables, bucket, index
```

Scope note, as in P3: prompts are content, not infrastructure. Keep them in scripts. A `cdk deploy` must not replace an approved prompt version. The runtime role has no prompt-management write actions and no pointer writes.

Deployment target options (decision 10): ECS Fargate by default. Lambda + Mangum if ECS/ALB is unavailable. App Runner, EKS and EC2 are valid and not needed here.

#### What changes

| File | What changes |
|---|---|
| `Dockerfile` | New: multi-stage `uv`, non-root user |
| `infra/` | New CDK app and stacks |
| `scripts/cleanup.sh` | New: deletes every `gka-*` resource in order (service, ALB, tables, buckets including the vector bucket, state machine, topics, guardrail, prompts, flow if any, AppConfig, alarms, dashboard, trail) |
| `README.md` | New: setup, release lifecycle, rollback, audit, drills, cleanup |
| AWS budget | One budget alert **before** anything runs |

#### Implementation checklist

1. Create the budget alert first (**Billing and Cost Management → Budgets → Create budget**, or `aws budgets create-budget`).
2. Write the Dockerfile and run it locally against real AWS credentials. Hit `/health` and `/v1/ask`.
3. Write the stacks. Every runtime permission scoped to ARNs. No `bedrock:*`.
4. `cdk deploy`, run `eval_e2e.py` against the ALB, run drills D1 to D3 against the deployed service, then `cdk destroy` and `cleanup.sh`.
5. Confirm nothing is left (check each service's console list, Cost Explorer next day).
6. Run the definition-of-done greps.

**Checkpoint:** Which resources keep billing while idle, and in what order do you tear down? Why must the runtime role not be able to write the pointer?

---

### Milestone 10 — Decision summaries and the exam retell
**Exam skills:** all, as recall practice
**AWS cost:** $0

#### Why this matters — a concrete scenario

Under exam pressure you do not recall your code, you recall your reasoning. The study guide's tip: write a three-line summary of the decisions you made after each project. The capstone is where those summaries stop being separate stories and become one design you can narrate.

#### How it works

For P1, P2, P3 and the capstone, write three lines each in `docs/three-line-summaries.md`:

```
Chose:    S3 Vectors first, for zero idle cost
Because:  the corpus was small and idle cost was the main constraint
Revisit:  at 10M chunks, or when keyword search is needed, move to Aurora pgvector or OpenSearch
```

Then answer these five scenario prompts aloud or on paper, each in under two minutes, using your own build as the example:

1. "A company needs to switch models without redeploying and to survive throttling." (P1)
2. "Employees must only see documents their department may access, and answers must cite sources." (P2)
3. "A prompt change must be tested, approved and instantly reversible." (P3)
4. "After a model upgrade, quality dropped. How do you detect and prevent that?" (capstone M5)
5. "Show an auditor how one answer was produced." (capstone M8)

#### What changes

| File | What changes |
|---|---|
| `docs/three-line-summaries.md` | New |
| `docs/design-note.md` | Final revision: what the integration taught that the three projects did not |

#### Implementation checklist

1. Write the 12 lines (four projects × three).
2. Rehearse the five prompts. Where you stall, reread the matching chapter section.
3. Update the design note with what surprised you at the seams.

**Checkpoint:** Which seam taught you the most, and which exam question does it map to?

---

## Definition of done

- [ ] **No prompt text in `src/`.** `grep -rn "You are\|RULES\|OUTPUT FORMAT" src/` returns nothing.
- [ ] Changing the primary model for the answer task is a configuration change only (AppConfig deployment). The next trace shows the new `model_served` and the same `prompt_version`.
- [ ] Changing the answer prompt is a registry version plus a pointer write. The next trace shows the new `prompt_version` and the same `model_served`.
- [ ] A prompt version **and** a routing profile that fail the suite cannot become active, and a passing one still waits for a recorded human decision (D4, D5).
- [ ] With the primary model blocked, requests are served by the fallback with valid citations. With all models failing, the breaker opens and users get a safe reply (D1, D2).
- [ ] A user from one department cannot retrieve another department's chunks (D3), on `/v1/ask`.
- [ ] Rollback of a prompt and of a routing profile each take one write, and the elapsed time to the next request using the old value is measured (D6, D7).
- [ ] For any reply you can name the prompt version, model served, guardrail version, retrieved chunks and approver from records alone (`docs/trace-walkthrough.md`).
- [ ] `eval_e2e.py` shows recall@5, citation accuracy, p95 latency and cost per answer, and the numbers meet the targets in the design note, or the note explains why not.
- [ ] `docs/drill-results.md` has D1 to D10 with evidence, and each failed drill has a follow-up regression case.
- [ ] `cdk deploy` creates it, `cdk destroy` plus `cleanup.sh` removes it, and a budget alert exists.
- [ ] `docs/three-line-summaries.md` covers all four projects.

---

## Stretch ideas (after definition of done)

- **Real identity.** Replace the `X-User-Id` header with Cognito (user pool and groups, or IAM Identity Center) and derive departments from group claims. Leads into Domain 3 (security).
- **Response caching.** Cache answers keyed by (question hash, prompt version, index id). Measure cost saving and think through invalidation when any of the three changes. Leads into Domain 4.
- **Prompt caching.** Mark the stable prompt prefix with a `cachePoint` block and measure the input-token saving.
- **Bedrock Agent in front.** Expose retrieval as the P2 MCP tool and let a Bedrock agent call it. Compare with this deterministic pipeline. The guide's rule: design the control flow when it is known, use an agent when the model should decide. Leads into Domain 2.
- **Streaming.** `converse_stream` through FastAPI server-sent events, with the citation verifier running on the completed text. Think about what verification means for a partial stream.
- **Nightly production replay.** A scheduled job replays a sample of real traces against the active version and alarms on a pass-rate drop (the exam's "prompt regression" in production).
- **Online evaluation.** Sample 5% of replies for an LLM judge on groundedness. Leads into Domain 5.
- **Managed Knowledge Base swap.** Replace `retrieval/` with a Bedrock Knowledge Base behind the same interface and rerun `eval_e2e.py`. This is P2 M9's comparison at system level.

---

## Cost and account notes

- **Idle-cost traps are the same as P3 plus P2.** Fargate and the ALB bill hourly. Do not add Aurora or an OpenSearch Serverless collection to the capstone. S3 Vectors has no idle cost. Delete the service and ALB when you stop for the day.
- **The capstone duplicates P2's vector data.** Storage is pennies. Delete the capstone vector bucket in cleanup. It is separate from P2's.
- **CloudTrail data events** cost extra per event. Enable them for the M8 test window only.
- **Do not log chunk text or full prompts** to traces or logs. If you enable Bedrock model invocation logging for a test, use synthetic data, encrypt the log group, restrict readers and set a short retention.
- **Metrics cost.** Custom metrics, dashboards and alarms have small recurring charges. Delete them in cleanup. Prefer embedded metric format over a `PutMetricData` call per request.
- **Model spend.** Each suite run is cases × one small-model call. Each `eval_e2e.py` run adds rewrite, embedding and answer calls. Keep suites at 40 to 100 cases while iterating, use a small model, and cap `maxTokens`.
- **Region and account limits.** Everything in `ap-southeast-2` unless the M1 preflight says otherwise. Rerank is unavailable there, use `RERANK_REGION` or skip it (decision 3 and 8). An SCP can block an action that exists in your Region (P2 lost time to this). Read `docs/concepts/aws_organizations_and_scps.md` if a call is denied. Check the account plan's supported-services list for Step Functions, SNS, AppConfig and ECS before M5.
- **Draft traps.** Production paths use version identifiers only: prompt version, guardrail version, flow alias if you add one.
- **The SNS email subscription must be confirmed** or no approval email arrives.
- Never commit `.env`, secrets or private resource ids. Use `.env.example`.

---

## Concept docs I suggest we write as we go

(In the style of `docs/concepts/`. Optional, only if you want them.)

- `owning_the_model_choice.md` — prompt variant model vs gateway routing, and what each choice does to audit and fallback (before M2)
- `trace_records_and_audit_chains.md` — what belongs in a trace, what must stay out, how CloudTrail, the audit item and the trace fit together (before M4)
- `testing_model_and_prompt_changes_together.md` — why a routing change is a regression risk, fixed-passage versus live-retrieval test cases (before M5)
