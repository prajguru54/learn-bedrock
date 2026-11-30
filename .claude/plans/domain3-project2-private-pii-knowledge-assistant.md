# Plan: Domain 3 / Project 2 — private-pii-rag

**Status:** Draft. No code or AWS resources created. Awaiting approval to start M1.  
**Study guide source:** `docs/domain/aip-c01-domain3-study-guide.html` → "Project 2: A private, PII-safe knowledge assistant"  
**Build after:** Chapter 2 (Task 3.2)  
**Format reference:** `.claude/plans/domain2-project1-support-triage-agent.md`, `.claude/plans/domain2-project2-streaming-routed-api.md`  
**Effort (study guide):** 1–2 weeks part-time. This is the project with the most infrastructure. Build the network first and prove it has no way out before any data goes in. Stop at any milestone once it has taught you what you needed, and keep the design note.

---

## Decisions (proposed defaults — change any before M1)

| # | Question | Default |
|---|---|---|
| 1 | Region | `ap-southeast-2`. **M1 preflight** checks Managed Knowledge Bases, S3 Vectors, Comprehend PII, Macie and the chosen model in this Region. If one is missing, see decision 4. Keep every resource in one Region so the endpoints apply. |
| 2 | IaC | CDK (Python). Resources are first created by hand (Console + CLI), codified in M9. |
| 3 | Python / compute | 3.12. Lambda zip package attached to private subnets (fewest endpoints). ECS/Fargate noted as an option in the design note only (it adds `ecr.api`, `ecr.dkr`, `logs` endpoints and a load balancer). |
| 4 | Vector store | Managed Knowledge Base if the Region supports it. Otherwise customer-managed KB on **S3 Vectors**. **Not** OpenSearch Serverless (always-on OCU charge). |
| 5 | Pseudonym key | KMS HMAC key (`GenerateMac`, key never leaves KMS). Uses the `kms` interface endpoint that is already in the default build. Secrets Manager is the alternative (needs the `secretsmanager` endpoint). |
| 6 | Interface | A plain script calling `lambda.invoke` from the laptop. Private API Gateway + `execute-api` endpoint is a note in the design note, not built. |
| 7 | Endpoints | 4 interface (`bedrock-runtime`, `bedrock-agent-runtime`, `comprehend`, `kms`) + 2 gateway (S3, DynamoDB). Two AZs by default; **one AZ is allowed for the lab** to halve the hourly cost. |
| 8 | Data | Synthetic HR documents only (fake names, `EMP-######` IDs, fake phones/emails/addresses). Never real employee data. |
| 9 | Tests | Unit tests for the pseudonymizer (determinism, normalisation, chunking under the Comprehend size limit) with a fake Comprehend client. The 30-question set and the four negative tests are scripted and their output saved under `tests/`. No tests for infra. |
| 10 | Independence | If you built `doc-knowledge-platform`, **copy** the chunking and retrieval modules you need into this folder. Do not import across projects. |
| 11 | Optional Lake Formation | Left as a stretch in M9, not required for done. |

---

## Problem statement

A 4,000-person hospital group wants an internal assistant for HR policy and case questions: "What is the parental leave policy for night-shift nurses?" or "Summarise the open accommodation requests for the radiology team." The source is about 20,000 documents in S3: policy PDFs, exported HR case notes, scanned forms. The case notes hold names, employee IDs, phone numbers, home addresses and occasional health details. Security has signed off on Bedrock on one condition: the design must survive the next privacy audit.

Requirements:

1. The app runs in private subnets with **no internet gateway and no NAT gateway**. Every AWS call goes through a VPC endpoint.
2. The S3 buckets accept requests only from the project's VPC endpoint and named service roles. Everything else is denied, even for account administrators.
3. All data at rest (raw bucket, clean bucket, knowledge base, token vault, logs) uses **one customer managed KMS key** that security can disable.
4. Macie scans the raw bucket and reports which objects hold PII **before** anything is indexed.
5. Names, employee IDs, phone numbers, emails and addresses are replaced with **stable pseudonyms** before ingestion. Only an approved re-identification role can turn a pseudonym back into a person.
6. Responses pass through a Bedrock guardrail that masks or blocks PII that survived earlier steps.
7. Raw uploads expire 30 days after cleaning. Model invocation logs are kept 90 days, then deleted. (Example values; the organisation's policy sets the real ones.)
8. Every read of the raw bucket, the token vault and the knowledge base is recorded and alarmed if the caller is unexpected.

**Goal:** a small RAG assistant where the model never sees a real name, no request leaves the AWS network, every key and log is yours to control, and data expires when policy says.

**How the exam phrases it:** "traffic must not traverse the public internet and PII must not reach the foundation model, with the LEAST operational overhead." Right answer: interface VPC endpoint (PrivateLink) + Comprehend redaction or a guardrail sensitive-information filter. Distractors: NAT gateway (still internet), VPN to Bedrock (not how you reach a regional API), client-side encryption of prompts (model cannot read ciphertext), "opt out of Bedrock training on your data" (it does not train on it).

---

## Exam skills practiced

| Skill | Description | Where practiced |
|---|---|---|
| 3.2.1 | Isolated network: VPC endpoints, endpoint policies, bucket policies (`aws:SourceVpce`, `aws:PrincipalArn`), least-privilege IAM, CloudWatch and CloudTrail monitoring of data access. Optional Lake Formation. | M2, M3, M7, M8, M9 (stretch) |
| 3.2.2 | Macie discovery, Comprehend PII detection, Bedrock privacy features (no training on your data, invocation-log caveats), guardrail output filters, S3 Lifecycle retention | M1, M4, M5, M6, M7 |
| 3.2.3 | Pseudonymization with a token vault vs masking vs anonymization, keeping the assistant useful | M5, M8 |

Not built here (paper only): SCP forcing `aws:SourceVpce` for `bedrock:InvokeModel`, AWS Config rules, EventBridge quarantine (all listed as stretch ideas in the design note).

---

## Architecture

```
                  ┌────────────────── VPC: 2 private subnets, NO IGW, NO NAT ─────────────────┐
                  │                                                                            │
 S3 event ───────►│  Redaction Lambda ──► [iface] comprehend   (DetectPiiEntities)             │
 (raw bucket)     │        │         ──► [iface] kms           (GenerateMac → HMAC pseudonym)  │
                  │        ├─────────► [gw] DynamoDB ─► Token vault (CMK, conditional put)     │
                  │        └─────────► [gw] S3 ───────► Clean bucket (SSE-KMS)                 │
                  │                                                                            │
 laptop           │  Query Lambda ───► [iface] comprehend  (pseudonymize the question)         │
 lambda.invoke ──►│        │      ───► [iface] kms         (HMAC)                              │
                  │        │      ───► [iface] bedrock-agent-runtime ─► Knowledge base (CMK)   │
                  │        │      ───► [iface] bedrock-runtime ─► Converse + guardrailConfig   │
                  │        └─(re-id role only)─► [gw] DynamoDB ─► vault GetItem                │
                  └────────────────────────────────────────────────────────────────────────────┘

 Raw bucket ──scheduled──► Macie job ──► findings → Security Hub / EventBridge
 Clean bucket ──ingestion job (service network, exempted in bucket policy)──► Knowledge base
 Bedrock invocation logging ──► CloudWatch Logs (CMK, 30d) + S3 log bucket (CMK, 90d expiry)
 CloudTrail data events (raw bucket, vault table, KB) ──► metric filter ──► alarm on unexpected caller
```

Two paths, one VPC, one KMS key, one set of logs. Ingestion turns raw HR documents into pseudonymized text the KB can index. Query answers without ever sending a real identifier to the model and re-identifies only for allowed callers.

Key ideas:
- **Redact before indexing and also guard the output.** A guardrail alone is too late: the model already saw the PII, and invocation logging records unmasked input and output because guardrail masking changes only the API response.
- **Three independent fences:** IAM roles per function, endpoint policies, bucket policies. Any one stops a leak if another is misconfigured.
- **Deterministic pseudonyms** (HMAC) keep relationships ("how many requests has this employee filed?"); random tokens or `[NAME]` masking would destroy them. That is the utility-vs-privacy trade-off.

---

## Repo layout (follows AGENTS.md)

```
private-pii-rag/
├── pyproject.toml / uv.lock / .python-version / .venv/
├── src/private_pii_rag/
│   ├── redaction_handler.py   ← S3 event → Comprehend → HMAC → vault + clean bucket
│   ├── query_handler.py       ← pseudonymize question → Retrieve → Converse+guardrail → optional re-id
│   ├── pseudonymize.py        ← normalize, chunk under Comprehend limit, kms:GenerateMac, replace spans
│   ├── vault.py               ← DynamoDB conditional put / get
│   ├── guardrail.py           ← guardrail config constants (PII types, regex)
│   └── chunking.py            ← copied/adapted from doc-knowledge-platform if needed (copy, not import)
├── tests/                     ← test_pseudonymize.py, negative_tests/ (saved outputs)
├── scripts/                   ← make_synthetic_docs.py, invoke_query.py, run_question_set.py, search_logs.py
├── eval/questions.json        ← 30 questions with expected answers
├── infra/                     ← CDK (Python): kms, vpc, endpoints, buckets, lambdas, kb, logging, alarms
├── docs/design-note.md
├── docs/results.md            ← measurement table + recommendation
└── README.md
```

---

## Tech stack

| Piece | Choice | Why |
|---|---|---|
| Network | VPC, 2 private subnets / 2 AZs, no IGW/NAT, SG: 443 from Lambda SG only | No route out means no accidental exfiltration |
| Private access | Interface endpoints (`bedrock-runtime`, `bedrock-agent-runtime`, `comprehend`, `kms`) with private DNS; gateway endpoints S3, DynamoDB | Private DNS keeps Boto3 code unchanged; gateway endpoints are free |
| Access control | Role per function, endpoint policies, bucket policies, separate re-id role | Three independent layers |
| Encryption | One CMK for both buckets (Bucket Keys on), KB, vault, log group, log bucket | You own key policy and can disable everything at once |
| PII discovery | Macie job + custom identifier `EMP-\d{6}` | Inventory and audit proof; does not redact |
| PII transformation | Comprehend `DetectPiiEntities` + HMAC pseudonyms + DynamoDB vault | Real-time per object; async job is the backfill alternative (masking only, no vault) |
| Retrieval | Managed KB (or S3 Vectors KB) over the clean bucket | No vector store to run |
| Output safety | Guardrail: ANONYMIZE email/phone/name, BLOCK national IDs, regex for employee ID | Catches PII that survived redaction |
| Retention | S3 Lifecycle (raw 30d, noncurrent 7d, log bucket 90d), CloudWatch retention 30d | Platform-enforced, not a cron you forget |
| Monitoring | Invocation logging, CloudTrail data events, metric filter + alarm | Data-plane reads are not logged by default |
| Compute | Lambda zip in private subnets | Nothing to patch, fewest endpoints |

---

## Milestones

Numbering note: the study guide's build path has 10 steps. This plan folds the guide's "design + key + buckets" start into M1 and moves the optional Lake Formation step into M9. Where the guide's definition of done says "milestone 9" for the egress test, that is **M8** here.

### Milestone 1 — Design note, budget guard, KMS key and encrypted buckets
**Exam skills:** 3.2.2, 3.2.1  
**AWS cost:** KMS key monthly fee (cents); S3 negligible

#### Why this matters — a concrete scenario
Six weeks in, security asks "who can decrypt the raw HR exports, and can you turn it all off right now?" If each bucket used a different key, or an AWS-owned key, the answer is "it depends" and "no". One customer managed key with a key policy you wrote gives a single switch. And one afternoon you leave four interface endpoints running over a long weekend; a Budgets alert created **before** you build anything is what tells you.

#### How it works
```
Key policy statements
  ├─ account admin role        : manage key (no use)
  ├─ redaction / query roles   : Decrypt, GenerateDataKey, GenerateMac (added when roles exist)
  ├─ Macie service-linked role : Decrypt (so it can inspect SSE-KMS objects)
  └─ Bedrock KB role           : Decrypt, GenerateDataKey, CreateGrant (added in M6)

raw bucket   : SSE-KMS (CMK) + Bucket Keys + versioning + Block Public Access
clean bucket : same
Bucket Keys  : S3 asks KMS once per bucket-key window, not once per object → far fewer billed KMS calls
Disable key  : every object/table/log encrypted with it becomes unreadable (fail closed) until re-enabled
```

#### What changes
| File | What changes |
|---|---|
| `docs/design-note.md` | New. Requirements restated, retention values, Region preflight result, endpoint list, compute options table (Lambda / Lambda container / Fargate / EC2 / EKS), pseudonymization vs masking vs anonymization |
| `scripts/make_synthetic_docs.py` | New. 10 synthetic HR docs: names, `EMP-######`, phones, emails, addresses, a few health-detail lines, one with an unusual name format and one with an unusual ID (kept for the M8 guardrail test) |
| `pyproject.toml` | `uv init`, `uv add boto3`; dev: `pytest` |
| AWS | AWS Budgets alert, CMK + alias, raw and clean buckets |

#### AWS resources
**Budget alert (do this first)**
- Console: **Services → Billing and Cost Management → Budgets → Create budget → Cost budget → Monthly** → amount (e.g. $25) → **Alert threshold** 80% actual, 100% forecast → your email.
- CLI:
  ```bash
  aws budgets create-budget --account-id $ACCOUNT_ID \
    --budget file://budget.json \
    --notifications-with-subscribers file://notifications.json
  # budget.json / notifications.json shapes: verify with `aws budgets create-budget help`
  ```

**KMS key**
- Console: **Services → KMS → Customer managed keys → Create key → Symmetric → Encrypt and decrypt → Alias** `alias/private-pii-rag` → **Key administrators**: your admin role → **Key users**: leave empty for now → edit key policy to add the Macie service-linked role (check the Macie docs on analyzing SSE-KMS objects for the exact statement) → Finish. Optionally **Key rotation → Enable**.
- CLI:
  ```bash
  KEY_ID=$(aws kms create-key --description "private-pii-rag CMK" \
    --query KeyMetadata.KeyId --output text)
  aws kms create-alias --alias-name alias/private-pii-rag --target-key-id $KEY_ID
  aws kms enable-key-rotation --key-id $KEY_ID
  aws kms put-key-policy --key-id $KEY_ID --policy-name default --policy file://key-policy.json
  ```

**Buckets (repeat for raw and clean)**
- Console: **Services → S3 → Create bucket → Bucket name** `pii-rag-raw-<account>-<region>` → **Region** ap-southeast-2 → **Block all public access** (on) → **Bucket Versioning: Enable** → **Default encryption: SSE-KMS → Choose from your AWS KMS keys** → pick the CMK → **Bucket Key: Enable** → Create.
- CLI:
  ```bash
  aws s3api create-bucket --bucket $RAW --region ap-southeast-2 \
    --create-bucket-configuration LocationConstraint=ap-southeast-2
  aws s3api put-public-access-block --bucket $RAW --public-access-block-configuration \
    BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
  aws s3api put-bucket-versioning --bucket $RAW --versioning-configuration Status=Enabled
  aws s3api put-bucket-encryption --bucket $RAW --server-side-encryption-configuration \
   '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"aws:kms","KMSMasterKeyID":"'$KEY_ID'"},"BucketKeyEnabled":true}]}'
  ```

#### Implementation checklist
1. Create project, pin Python 3.12.
2. Create the Budgets alert **before** any other AWS resource.
3. Preflight: Bedrock model access, Managed KB / S3 Vectors, Comprehend PII, Macie availability in ap-southeast-2; record in the design note. Note Comprehend PII language support (English only for this lab).
4. Write the design note with retention values (30 / 90 / 30 days) and the compute options table.
5. Create CMK and both buckets; generate and upload the 10 synthetic docs to the raw bucket.
6. `aws s3api head-object` on one object: confirm `ServerSideEncryption: aws:kms` and the CMK ARN.

**Checkpoint:** Why do S3 Bucket Keys matter for cost, and what happens to objects when the CMK is disabled?

---

### Milestone 2 — A VPC with no way out
**Exam skill:** 3.2.1  
**AWS cost:** Interface endpoints bill **per AZ per hour** plus per GB; gateway endpoints free. Four endpoints x two AZs = 8 endpoint-hours every hour.

> **Warning: hourly charges.** Delete the four interface endpoints at the end of every session (or build in one AZ). Re-create them next session. Do not leave them over a weekend. Never add a NAT gateway "just to debug": it breaks requirement 1 and bills per hour.

#### Why this matters — a concrete scenario
A teammate says "the Lambda is in a private subnet, so it is private". Then someone adds a NAT gateway to fix a timeout, and the function can now post HR text to any website. A NAT gateway still uses the internet. The only way to **prove** isolation is to build a VPC where the route tables contain no internet route and show Bedrock still answers.

#### How it works
```
Lambda (private subnet)
  │ DNS: bedrock-runtime.ap-southeast-2.amazonaws.com
  │      private DNS on  →  resolves to ENI private IPs in YOUR subnets
  ▼
Interface endpoint ENI (SG: 443 from Lambda SG only) ──PrivateLink──► Bedrock
S3 / DynamoDB: gateway endpoint = route-table entry (prefix list → endpoint), no ENI, free
Anything else (example.com): no route → connection times out
```
Same Boto3 code as on your laptop; only the network path changed.

#### What changes
| File | What changes |
|---|---|
| `src/private_pii_rag/hello_handler.py` | New, throw-away. Calls `bedrock-runtime.converse` with `maxTokens` set |
| `scripts/endpoints_up.sh`, `scripts/endpoints_down.sh` | New. Create/delete the four interface endpoints so session teardown is one command |
| AWS | VPC, 2 private subnets, route tables, 2 gateway + 4 interface endpoints, 2 security groups, hello Lambda |

#### AWS resources
- Console: **Services → VPC → Create VPC → VPC and more** → name `pii-rag` → IPv4 `10.0.0.0/16` → **AZs: 2** → **Public subnets: 0** → **Private subnets: 2** → **NAT gateways: None** → **VPC endpoints: S3 Gateway** → Create. Then **VPC → Endpoints → Create endpoint**: service `com.amazonaws.ap-southeast-2.bedrock-runtime` (type Interface) → VPC `pii-rag` → both private subnets → **Enable DNS name** (private DNS) → security group `endpoint-sg` (inbound 443 from `lambda-sg`) → Create. Repeat for `bedrock-agent-runtime`, `comprehend`, `kms`. Add a **Gateway** endpoint for `dynamodb` and select the private route tables.
- CLI:
  ```bash
  aws ec2 create-vpc --cidr-block 10.0.0.0/16
  aws ec2 create-subnet --vpc-id $VPC --cidr-block 10.0.1.0/24 --availability-zone ap-southeast-2a
  aws ec2 create-subnet --vpc-id $VPC --cidr-block 10.0.2.0/24 --availability-zone ap-southeast-2b
  # no create-internet-gateway, no create-nat-gateway, on purpose
  aws ec2 create-vpc-endpoint --vpc-id $VPC --vpc-endpoint-type Gateway \
    --service-name com.amazonaws.ap-southeast-2.s3 --route-table-ids $RT
  aws ec2 create-vpc-endpoint --vpc-id $VPC --vpc-endpoint-type Gateway \
    --service-name com.amazonaws.ap-southeast-2.dynamodb --route-table-ids $RT
  for svc in bedrock-runtime bedrock-agent-runtime comprehend kms; do
    aws ec2 create-vpc-endpoint --vpc-id $VPC --vpc-endpoint-type Interface \
      --service-name com.amazonaws.ap-southeast-2.$svc \
      --subnet-ids $SUBNET_A $SUBNET_B --security-group-ids $ENDPOINT_SG \
      --private-dns-enabled
  done
  aws ec2 describe-route-tables --filters Name=vpc-id,Values=$VPC   # prove: no igw-/nat- target
  ```
- Hello Lambda — Console: **Services → Lambda → Create function → Author from scratch** → Python 3.12 → **Advanced settings → Enable VPC** → pick the VPC, both private subnets, `lambda-sg` → role with `bedrock:InvokeModel` and `AWSLambdaVPCAccessExecutionRole`. CLI: `aws lambda create-function ... --vpc-config SubnetIds=...,SecurityGroupIds=...` (verify with help).

#### Implementation checklist
1. Create VPC, private subnets, no IGW/NAT. Create the two gateway and four interface endpoints, private DNS on.
2. SG rules: `endpoint-sg` allows 443 from `lambda-sg` only; `lambda-sg` egress 443 to `endpoint-sg`.
3. Deploy hello Lambda; invoke it; it answers with no internet route. This shows PrivateLink is carrying the call.
4. Save `describe-route-tables` output to `docs/results.md` (definition-of-done evidence).
5. Run `scripts/endpoints_down.sh` at the end of the session.

**Checkpoint:** Why does a NAT gateway not satisfy "traffic must not traverse the public internet"? Which endpoints would a Fargate version add?

---

### Milestone 3 — Lock the buckets to the endpoint
**Exam skill:** 3.2.1  
**AWS cost:** $0

#### Why this matters — a concrete scenario
An admin with `s3:*` copies the whole raw bucket to a laptop "for analysis". IAM allowed it, so nothing complained. A bucket policy that denies anything not arriving through your endpoint blocks even administrators from outside the VPC. But a blanket deny also blocks Bedrock's knowledge base ingestion (Bedrock reads from the AWS service network, not your VPC), so ingestion would fail later with a confusing error.

#### How it works
```
Deny s3:* on bucket and objects
  when  aws:SourceVpce  != <S3 gateway endpoint id>
  AND   aws:PrincipalArn NOT IN [ KB role, Macie service-linked role, break-glass role ]

laptop `aws s3 cp` ──► AccessDenied
Lambda via gateway endpoint ──► allowed (IAM + policy)
KB ingestion role ──► exempt by PrincipalArn ──► allowed
```
Use `StringNotEquals` on `aws:SourceVpce` and `ArnNotLike` on `aws:PrincipalArn` inside one Deny statement so both conditions must hold for the deny to fire. A break-glass role exemption stops you locking yourself out.

#### What changes
| File | What changes |
|---|---|
| `infra/policies/raw-bucket-policy.json`, `clean-bucket-policy.json` | New |
| `docs/results.md` | Evidence: laptop `AccessDenied`; Lambda read through the endpoint succeeds |
| AWS | 2 bucket policies; optional S3 gateway endpoint policy |

#### AWS resources
- Console: **Services → S3 → (raw bucket) → Permissions → Bucket policy → Edit** → paste the policy → Save. Repeat on the clean bucket.
- CLI:
  ```bash
  aws s3api put-bucket-policy --bucket $RAW --policy file://raw-bucket-policy.json
  aws s3 cp s3://$RAW/doc01.txt .          # from laptop: expect AccessDenied
  ```
  The KB role does not exist until M6, so add its ARN to the exemption then and **re-test ingestion**. Add the Macie service-linked role (`arn:aws:iam::<acct>:role/aws-service-role/macie.amazonaws.com/AWSServiceRoleForAmazonMacie`) in M4.

#### Implementation checklist
1. Write the deny policy with a break-glass role exemption.
2. Apply to the raw bucket; confirm laptop `aws s3 cp` returns `AccessDenied`.
3. Confirm the hello Lambda (or a throw-away reader) can still `GetObject` through the gateway endpoint.
4. Apply a similar policy to the clean bucket after M5 creates the writer role.
5. Expect to edit the policy in M4 (Macie) and M6 (KB role). Note both in the design note.

**Checkpoint:** Why does the knowledge base role need an exemption, and how would you notice if you forgot it?

---

### Milestone 4 — Discover PII with Macie
**Exam skill:** 3.2.2  
**AWS cost:** Macie bills per bucket monitored and per byte inspected in discovery jobs. The free trial does **not** cover jobs you create. Scope to one bucket and ~10 small objects; suspend Macie when done.

#### Why this matters — a concrete scenario
Redaction without a baseline is a guess: "we redacted everything" cannot be proved. Macie gives the auditor an inventory of which raw objects hold which PII types, and later a second scan of the clean bucket shows the same findings are gone. The inventory also becomes your test set for the redaction Lambda.

#### How it works
```
Macie classification job (one-time) ──► raw bucket
   managed identifiers: NAME, ADDRESS, PHONE_NUMBER, EMAIL ... + custom identifier EMP-\d{6}
   needs: kms:Decrypt for the Macie service-linked role (key policy) + bucket policy exemption (M3)
   ──► findings → Macie console, Security Hub, EventBridge
Macie finds and reports; it never changes the objects.
```

#### What changes
| File | What changes |
|---|---|
| `docs/results.md` | Table: object → finding types (raw bucket job). Later a column for clean bucket (expect zero) |
| `infra/policies/` | Raw bucket policy gains the Macie SLR exemption |
| AWS | Macie enabled, custom data identifier, one classification job |

#### AWS resources
- Console: **Services → Amazon Macie → Get started → Enable Macie**. **Custom data identifiers → Create** → name `employee-id`, regex `EMP-\d{6}` → Submit. **Jobs → Create job** → select the raw bucket → **One-time job** → **Managed data identifiers: Recommended** → add custom identifier `employee-id` → Submit.
- CLI:
  ```bash
  aws macie2 enable-macie
  aws macie2 create-custom-data-identifier --name employee-id --regex 'EMP-\d{6}'
  aws macie2 create-classification-job --job-type ONE_TIME --name raw-scan-1 \
    --s3-job-definition '{"bucketDefinitions":[{"accountId":"'$ACCOUNT_ID'","buckets":["'$RAW'"]}]}' \
    --custom-data-identifier-ids <id>      # verify flags with `aws macie2 create-classification-job help`
  aws macie2 list-findings                  # then get-findings for details
  ```

#### Implementation checklist
1. Add the Macie SLR to the CMK key policy and the raw bucket policy exemption (M3).
2. Enable Macie; **turn off automated discovery** so only your job bills.
3. Create the custom identifier and run one job on the raw bucket.
4. Record per-object finding types in `docs/results.md`.
5. When finished with Macie for the session, suspend it (`aws macie2 disable-macie` or `update-macie-session --status PAUSED`; verify with help).

**Checkpoint:** Macie found PII in 8 of 10 objects. Does that mean 8 objects are now protected? What does Macie not do?

---

### Milestone 5 — Pseudonymize on upload
**Exam skills:** 3.2.2, 3.2.3  
**AWS cost:** Comprehend per unit of text (minimum charge per request), KMS requests, DynamoDB on-demand pennies

#### Why this matters — a concrete scenario
A nurse asks "how many accommodation requests has Priya Sharma filed?" If you mask every name as `[NAME]`, the index cannot tell Priya from anyone else, and the answer is wrong. If you use random tokens each time, every mention of Priya looks like a different person. A deterministic keyed pseudonym (`PERSON_7f3a91`) is stable across documents and across questions, so counting and joining still work, while the model never sees the real name.

#### How it works
```
S3 event (raw bucket) ──► Redaction Lambda (private subnets)
  1. GetObject via S3 gateway endpoint (KMS decrypt done by S3 on your behalf)
  2. Split text into pieces under the Comprehend DetectPiiEntities size limit
  3. comprehend.detect_pii_entities(text, "en") via interface endpoint
  4. for each entity of type NAME / ADDRESS / PHONE / EMAIL / employee-ID pattern:
        norm = normalise(value)                     # lower-case, collapse spaces, strip punctuation
        mac  = kms.generate_mac(KeyId=HMAC_KEY, Message=type+":"+norm, MacAlgorithm="HMAC_SHA_256")
        pseud = f"{TYPE}_{mac[:6 hex]}"             # e.g. PERSON_7f3a91
        vault.put_item(pk=pseud, value=KMS-encrypted original, ConditionExpression="attribute_not_exists(pk)")
  5. replace spans (from the end backwards so offsets stay valid)
  6. PutObject cleaned text to clean bucket (SSE-KMS)
Why HMAC + KMS: nobody can rebuild the mapping by hashing a list of staff names without the key.
```
Masking vs pseudonymization: masking is safer and loses relationships; pseudonymization keeps them but creates a vault you must protect (M7 alarms, re-id role).

#### What changes
| File | What changes |
|---|---|
| `pseudonymize.py`, `vault.py`, `redaction_handler.py` | New |
| `tests/test_pseudonymize.py` | New. Same input twice gives same pseudonym; case/spacing variants normalise; overlapping spans; long text chunking |
| AWS | KMS HMAC key (separate from the CMK: HMAC keys are a different key spec; verify), DynamoDB table `pii-vault` (CMK), redaction Lambda + role, S3 event notification |

#### AWS resources
- **HMAC key** — Console: **KMS → Customer managed keys → Create key → Symmetric is not available: choose Key type: HMAC → Key spec HMAC_256** → alias `alias/private-pii-rag-hmac`. CLI: `aws kms create-key --key-spec HMAC_256 --key-usage GENERATE_VERIFY_MAC`. (Check whether your one-CMK rule allows a separate HMAC key; HMAC keys cannot encrypt, so the design note records this as the one exception, or use Secrets Manager instead.)
- **Vault table** — Console: **DynamoDB → Create table → Table name** `pii-vault` → **Partition key** `pseudonym` (String) → **Table settings: Customize → Capacity mode: On-demand → Encryption: Stored in your account, owned by you → choose the CMK** → Create. CLI:
  ```bash
  aws dynamodb create-table --table-name pii-vault \
    --attribute-definitions AttributeName=pseudonym,AttributeType=S \
    --key-schema AttributeName=pseudonym,KeyType=HASH --billing-mode PAY_PER_REQUEST \
    --sse-specification Enabled=true,SSEType=KMS,KMSMasterKeyId=$KEY_ID
  ```
- **Redaction Lambda + role** — Console: **IAM → Roles → Create role** (Lambda) with: `s3:GetObject` on raw, `s3:PutObject` on clean, `comprehend:DetectPiiEntities`, `kms:GenerateMac` on the HMAC key, `kms:Decrypt/GenerateDataKey` on the CMK, `dynamodb:PutItem` on the vault only, VPC access. **Lambda → Create function** (VPC private subnets). **S3 → raw bucket → Properties → Event notifications → Create** (All object create events → Lambda). CLI: `aws iam create-role` + `put-role-policy`, `aws lambda create-function`, `aws s3api put-bucket-notification-configuration`.

#### Implementation checklist
1. Write `pseudonymize.py` and unit tests with a fake Comprehend and fake KMS client.
2. Create HMAC key, vault table, role, Lambda; add the clean-bucket policy and S3 trigger.
3. Re-run endpoints up (`scripts/endpoints_up.sh`) if you tore them down.
4. Upload/re-upload the 10 synthetic docs; confirm each lands in the clean bucket and the vault has entries.
5. Run a second Macie job on the clean bucket: expect zero findings for identifiers the raw job found.
6. Inspect misses (names Comprehend skipped); record them for the M8 guardrail test.

**Checkpoint:** Why a conditional put into the vault, and why must the HMAC key live in KMS or Secrets Manager rather than the Lambda environment?

---

### Milestone 6 — Index and answer
**Exam skills:** 3.2.2, 3.2.1  
**AWS cost:** Managed KB or S3 Vectors: low at this scale. Model tokens: cents. Comprehend minimum charge on very short questions.

#### Why this matters — a concrete scenario
An HR user asks "Leave balance for Priya Sharma?" If you send that to the model as-is, her name is in the prompt, in the model invocation log in plain text, and possibly echoed in the answer. The query Lambda treats the question exactly like a document: Comprehend finds the name, HMAC turns it into the same `PERSON_7f3a91` that sits in the indexed chunks, so retrieval still matches without any real name leaving your code.

#### How it works
```
Question ──► Query Lambda
  1. comprehend.detect_pii_entities(question) → NAME at offset 22
  2. HMAC → PERSON_7f3a91 (same function as ingestion; same normalisation)
  3. bedrock-agent-runtime.retrieve(question', KB) → chunks that mention PERSON_7f3a91
  4. bedrock-runtime.converse(modelId, messages, guardrailConfig={id, version, trace}, inferenceConfig.maxTokens)
       guardrail sensitive information: ANONYMIZE email/phone/name, BLOCK national ID, regex EMP-\d{6}
  5. if caller role may read the vault: swap pseudonyms → names via DynamoDB GetItem
  6. return answer (pseudonyms by default)
Endpoint policy on bedrock-runtime: allow InvokeModel/ApplyGuardrail only for approved model/profile/guardrail ARNs.
(There is no bedrock:Converse action: Converse is authorized by bedrock:InvokeModel.)
```
Bucket policy trap (M3): the KB role must be in the exemption list or ingestion fails.

#### What changes
| File | What changes |
|---|---|
| `query_handler.py`, `guardrail.py` | New |
| `scripts/invoke_query.py` | New. `lambda.invoke` with `{"question": ..., "reidentify": false}` |
| `infra/policies/` | `bedrock-runtime` endpoint policy; bucket policies gain the KB role |
| AWS | Knowledge base + data source, guardrail (+ version), query Lambda + two roles (query role, re-id role), endpoint policy |

#### AWS resources
- **Knowledge base** — Console: **Services → Amazon Bedrock → Knowledge Bases → Create knowledge base** → choose Managed (or a vector store) → **Data source: S3** → clean bucket → **Encryption: customer managed key → select the CMK** → create. Then **Sync** the data source. CLI: `aws bedrock-agent create-knowledge-base ...`, `create-data-source`, `start-ingestion-job` (verify the Managed KB `managedKnowledgeBaseConfiguration.serverSideEncryptionConfiguration.kmsKeyArn` field and flags with `aws bedrock-agent create-knowledge-base help`). The creating identity needs `kms:CreateGrant`.
- **Guardrail** — Console: **Bedrock → Guardrails → Create guardrail** → **Sensitive information filters**: EMAIL, PHONE, NAME = Anonymize (mask); US_SOCIAL_SECURITY_NUMBER (and other national IDs) = Block → **Regex patterns**: `employee-id`, `EMP-\d{6}`, action Anonymize → Create → **Create version**. CLI:
  ```bash
  aws bedrock create-guardrail --name pii-rag-guardrail \
    --blocked-input-messaging "Blocked." --blocked-outputs-messaging "Blocked." \
    --sensitive-information-policy-config file://sip.json   # verify shape with help
  aws bedrock create-guardrail-version --guardrail-identifier $GR_ID
  ```
- **Endpoint policy** — Console: **VPC → Endpoints → (bedrock-runtime) → Policy → Edit policy → Custom** → allow `bedrock:InvokeModel`, `bedrock:ApplyGuardrail` on the approved inference-profile/model/guardrail ARNs only. CLI: `aws ec2 modify-vpc-endpoint --vpc-endpoint-id $EP --policy-document file://ep-policy.json`.
- **Re-id role** — Console: **IAM → Roles → Create role** with `dynamodb:GetItem` on `pii-vault` + `kms:Decrypt` on the CMK; the query Lambda role cannot read the vault. CLI: `aws iam create-role` + `put-role-policy`. The query Lambda assumes the re-id role (`sts:AssumeRole`) only when the caller is authorised.

#### Implementation checklist
1. Create KB over the clean bucket with the CMK; add KB role to the clean-bucket policy exemption; run an ingestion job; confirm it **completes**.
2. Create guardrail and a numbered version; test with the console guardrail test panel.
3. Write the query Lambda; set `maxTokens`; log nothing containing the raw question.
4. Query: "leave balance for <synthetic name>" returns an answer about the right pseudonym.
5. Set the `bedrock-runtime` endpoint policy; re-test.
6. Add the re-id path: with the re-id role the real (synthetic) name appears; without it, it does not.

**Checkpoint:** Why does pseudonymizing the question make retrieval still work, and why is the guardrail still needed?

---

### Milestone 7 — Logs, retention and alarms
**Exam skills:** 3.2.1, 3.2.2  
**AWS cost:** CloudTrail data events and log storage: small. Log groups and KMS requests: cents.

#### Why this matters — a concrete scenario
An auditor asks "who read the token vault last Tuesday?" Management events (create table, change policy) are logged by default. Data-plane reads (`GetObject`, `GetItem`, `Retrieve`) are **not**, and those are exactly the reads an auditor cares about. Also: model invocation logs hold unmasked text, so they must be encrypted, restricted and short-lived, which is why we redacted before the model call in the first place.

#### How it works
```
Bedrock model invocation logging ─► CloudWatch Logs group (CMK, retention 30d) + S3 log bucket (CMK, Lifecycle expire 90d)
Raw bucket Lifecycle: expire current objects 30d after cleaning; expire noncurrent versions 7d
CloudTrail trail + data event selectors:
    AWS::S3::Object (raw bucket), AWS::DynamoDB::Table (vault), AWS::Bedrock::KnowledgeBase
        ─► CloudWatch Logs ─► metric filter: eventName=GetItem AND table=pii-vault
                                            AND userIdentity.arn NOT IN (redaction role, re-id role)
                           ─► alarm (>= 1 in 5 min) ─► SNS email
A GetItem by an unexpected role appears as a data event within a few minutes and fires the alarm.
```

#### What changes
| File | What changes |
|---|---|
| `infra/` snippets | Lifecycle JSON, logging config, event selectors, metric filter pattern |
| `scripts/search_logs.py` | New. Regex-searches the invocation log group for synthetic names and employee IDs |
| AWS | Log group + bucket, invocation logging, Lifecycle rules, CloudTrail trail + selectors, metric filter, alarm, SNS topic |

#### AWS resources
- **Invocation logging** — Console: **Bedrock → Settings → Model invocation logging → Enable** → destinations: **CloudWatch Logs** (log group `/pii-rag/invocations`, service role) and **S3** (log bucket) → Save. CLI: `aws bedrock put-model-invocation-logging-configuration --logging-config file://logging.json` (verify shape with help). Log group: **CloudWatch → Log groups → Create → Retention 30 days → AWS KMS key ARN**; CLI: `aws logs create-log-group --log-group-name /pii-rag/invocations --kms-key-id $KEY_ARN` then `aws logs put-retention-policy --log-group-name /pii-rag/invocations --retention-in-days 30`. (The key policy needs a statement for the CloudWatch Logs service.)
- **Lifecycle** — Console: **S3 → bucket → Management → Create lifecycle rule** → expire current versions after 30 days, noncurrent after 7 days (raw); log bucket expire after 90 days. CLI: `aws s3api put-bucket-lifecycle-configuration --bucket $RAW --lifecycle-configuration file://raw-lifecycle.json`.
- **CloudTrail data events** — Console: **CloudTrail → Trails → Create trail → Data events** → add S3 (raw bucket), DynamoDB (vault table), and Bedrock knowledge base resource types → send to CloudWatch Logs. CLI: `aws cloudtrail create-trail ...`, `aws cloudtrail put-event-selectors --advanced-event-selectors file://selectors.json` (verify `AWS::Bedrock::KnowledgeBase` field selectors with help).
- **Alarm** — Console: **CloudWatch → Log groups → (trail group) → Metric filters → Create** → pattern with `eventName = GetItem` and a `NOT` on the allowed role ARNs → **Create alarm** → SNS. CLI: `aws logs put-metric-filter ...`, `aws cloudwatch put-metric-alarm ...`, `aws sns create-topic`.

#### Implementation checklist
1. Create log group (CMK, 30d), log bucket (CMK, 90d expiry), turn on invocation logging.
2. Add raw bucket Lifecycle (30d, noncurrent 7d). Confirm with `aws s3api get-bucket-lifecycle-configuration`.
3. Enable CloudTrail data events for raw bucket, vault, KB. Confirm a `GetItem` from your admin role appears.
4. Create metric filter + alarm; trigger it with a deliberate `GetItem` as an unexpected role; save the alarm screenshot/state.
5. Run 30 queries; run `scripts/search_logs.py`: expect no synthetic names or `EMP-` IDs.

**Checkpoint:** Why is "turn on the guardrail" not enough to keep PII out of the invocation logs?

---

### Milestone 8 — Measure privacy and utility, and prove the failure modes
**Exam skills:** 3.2.3, 3.2.1, 3.2.2  
**AWS cost:** ~100 test queries on a small model plus Comprehend per query

#### Why this matters — a concrete scenario
Leadership asks "is pseudonymization worth the extra Comprehend bill and vault?" Without numbers you can only argue. A three-variant table (no redaction, `[NAME]` masking, HMAC pseudonyms) with accuracy, identifiers found in logs, added latency and cost per 1,000 queries turns the utility-vs-privacy trade-off into evidence. The negative tests prove each control actually denies when it should.

#### How it works
```
30 questions + expected answers ─► run 3 variants
                                     A: no redaction   B: masking [NAME]   C: HMAC pseudonyms
 per variant record:
   accuracy (LLM judge or manual) | real identifiers in invocation logs (regex) |
   p50/p95 latency added by Comprehend | Comprehend cost / 1,000 queries

Negative tests (save output of each under tests/negative_tests/):
 (a) urllib.request.urlopen("https://example.com", timeout=5) inside the query Lambda ─► timeout
 (b) Converse to a model not in the endpoint policy ─► AccessDeniedException
 (c) disable the CMK ─► retrieval and vault fail closed (can take a few minutes); re-enable ─► restored
 (d) doc with PII Comprehend misses (unusual name/ID) ─► guardrail regex catches it,
     or the test shows the gap and you add an identifier
```

#### What changes
| File | What changes |
|---|---|
| `eval/questions.json` | New. 30 questions with expected answers |
| `scripts/run_question_set.py` | New. Runs a variant, records latency/tokens |
| `tests/negative_tests/` | New. Scripts + saved outputs (a)–(d) |
| `README.md`, `docs/results.md` | Measurement table + one-paragraph recommendation |

#### AWS resources
No new resources. For test (c):
- Console: **KMS → Customer managed keys → (key) → Key actions → Disable** … **Enable**.
- CLI: `aws kms disable-key --key-id $KEY_ID` / `aws kms enable-key --key-id $KEY_ID`. **Re-enable before leaving the session.**
For test (b): call Converse from the Lambda with a model ID outside the endpoint policy (CLI: `aws lambda invoke --function-name query-lambda --payload ...`).

#### Implementation checklist
1. Write 30 questions with expected answers, including per-person ones (where masking should lose accuracy).
2. Run variants A, B, C; collect accuracy, log-search hits, latency p50/p95, Comprehend cost per 1,000 queries.
3. Write the table and recommendation in `README.md`.
4. Run negative tests (a)–(d); save outputs under `tests/negative_tests/`.
5. Confirm key re-enabled and service restored.
6. Check every definition-of-done item below.

**Checkpoint:** Which variant leaks identifiers into the invocation logs, and why does a guardrail not change that?

---

### Milestone 9 — Codify, optional stretch, and teardown
**Exam skills:** 3.2.1 (optional Lake Formation)  
**AWS cost:** stops here

#### Why this matters — a concrete scenario
A lab you cannot rebuild is a lab you will not tear down, and a forgotten set of interface endpoints plus a Macie session costs real money every hour. CDK lets you destroy everything and recreate it for the next study session, and gives the infrastructure review that an audit would ask for.

#### How it works
```
CDK stack = KMS key + VPC + endpoints + buckets + policies + Lambdas + KB + guardrail + logging + alarms
cdk deploy  → whole environment
cdk destroy → removes it (order matters: empty buckets, then delete; key last)
```
Key deletion has a 7 to 30 day waiting period. Deleting a key makes everything it encrypted unrecoverable, so delete data first.

#### What changes
| File | What changes |
|---|---|
| `infra/` | CDK Python stack(s), parameterised so interface endpoints can be created or removed independently |
| `docs/design-note.md` | Finalised: what you learned, gaps, production changes (key per data class, private API Gateway, SCP on `aws:SourceVpce`) |
| `README.md` | Quick start, teardown steps |

#### Implementation checklist
1. Codify resources in CDK; `cdk deploy` to a clean state; re-run the query test.
2. Optional stretch: Glue table of HR records + Lake Formation column grants excluding `salary` and `diagnosis`, plus an Athena tool; show the model cannot get an excluded column even when asked.
3. Optional: SCP denying `bedrock:InvokeModel` unless `aws:SourceVpce` matches; EventBridge quarantine of Macie-flagged objects; AWS Config rules for SSE-KMS and log retention; source attribution metadata on chunks.
4. **Teardown** (also at the end of **every** session for the interface endpoints):
   - Delete the four interface endpoints (`aws ec2 delete-vpc-endpoints --vpc-endpoint-ids ...`). Remove any NAT gateway if one slipped in.
   - Suspend/disable Macie (`aws macie2 disable-macie`).
   - Delete the knowledge base and any S3 Vectors index / OpenSearch collection (same day).
   - Empty and delete buckets (include versions), delete vault table, log groups, trail.
   - Schedule CMK deletion (`aws kms schedule-key-deletion --key-id $KEY_ID --pending-window-in-days 7`) **after** data is gone.
   - `cdk destroy`; check Billing for stragglers the next day.

---

## Definition of done

- [ ] `aws ec2 describe-route-tables` for the project VPC shows no route to an internet or NAT gateway, and the query Lambda still returns an answer.
- [ ] The egress test (M8) times out and its result is saved in `tests/`.
- [ ] `aws s3 cp s3://<raw-bucket>/any.txt .` from outside the VPC with your normal role returns `AccessDenied`. A KB ingestion job on the clean bucket still completes.
- [ ] A Macie job on the clean bucket reports zero findings for the managed and custom identifiers that the raw bucket job reported.
- [ ] A regex search for the synthetic names and employee IDs in the model invocation log group returns no matches after a 30-question run.
- [ ] A question about a named person returns an answer about the right pseudonym. With the re-identification role the same call returns the real (synthetic) name; without it, it does not.
- [ ] A Converse call through the endpoint to a non-approved model ID fails with `AccessDeniedException`.
- [ ] `aws s3api get-bucket-lifecycle-configuration` and `aws logs describe-log-groups` show the 30-day and 90-day rules and the 30-day log retention.
- [ ] Every bucket, the vault table, the knowledge base and the log group report the project CMK as their encryption key.
- [ ] A `GetItem` on the vault by an unexpected role appears as a CloudTrail data event within a few minutes and triggers the alarm.
- [ ] The measurement table from M8 is in `README.md` with a one-paragraph recommendation.
- [ ] You can explain, without notes, why each of the four interface endpoints is needed and which others a Fargate version would add.

---

## Cost and account notes

- **Interface endpoints bill per AZ per hour, even idle**, plus per GB. Four endpoints x two AZs = 8 endpoint-hours per hour; tens of dollars a month in many Regions. Check the PrivateLink pricing page for your Region. Delete them between sessions (`scripts/endpoints_down.sh`), or use one AZ for the lab. Gateway endpoints (S3, DynamoDB) are free.
- **No NAT gateway.** If you add one to debug, it bills per hour plus per GB and breaks requirement 1. Remove it.
- **Macie** bills per bucket monitored and per byte inspected in discovery jobs. The free trial does not cover jobs you create. One bucket, a small object set, automated discovery off, suspend when done.
- **KMS:** monthly fee per CMK plus billed requests; Bucket Keys cut request volume. Key deletion has a 7 to 30 day waiting period and is irreversible for data it encrypted.
- **Vector store:** avoid OpenSearch Serverless (minimum OCU charge every hour it exists, can exceed the rest of the project). Managed KB or S3 Vectors for the lab. Aurora Serverless v2 bills for minimum capacity unless set to scale to 0.
- **Comprehend** PII is billed per unit of text with a per-request minimum, so short questions still pay the minimum. Language support is limited; check if documents are not English.
- **Invocation logs hold unmasked text.** Guardrail masking changes the response only. Keep the log group encrypted, restricted and short-lived.
- **Region:** Managed KBs, S3 Vectors, specific models and Comprehend PII are not in every Region. Check in M1; keep all resources in one Region.
- **Expected spend:** a few days of lab with endpoints deleted overnight, Managed KB or S3 Vectors, one small Macie job, ~100 test queries: low tens of dollars, mostly endpoint hours. Set the Budgets alert in M1, before building.
- Use synthetic data only. Never commit `.env`, account ids or real data.

---

## Concept docs I suggest we write as we go

- `vpc_endpoints_and_privatelink.md` (before M2): interface vs gateway endpoints, private DNS, endpoint policies, and why a NAT gateway is not private access
- `s3_bucket_policy_vpce_and_principal_conditions.md` (before M3): `aws:SourceVpce`, `aws:PrincipalArn`, the knowledge-base exemption trap
- `pii_detection_and_pseudonymization.md` (before M5): Macie vs Comprehend vs guardrail; masking vs pseudonymization vs anonymization; HMAC and the token vault
- `bedrock_logging_and_cloudtrail_data_events.md` (before M7): the three kinds of logs, what is a data event, why invocation logs contain unmasked text
- `kms_key_policies_and_grants.md` (before M1): key policy vs IAM, service-linked role statements, disabling a key
