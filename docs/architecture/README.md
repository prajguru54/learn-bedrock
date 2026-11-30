# Architecture diagrams

Editable draw.io sources (`.drawio`) with a PNG render of each, one folder per project.
Open the `.drawio` files in draw.io desktop or at https://app.diagrams.net.

## genai-model-gateway (deployed, `GenAIGatewayStack`)

| Diagram | Shows |
|---|---|
| [aws-architecture](genai-model-gateway/aws-architecture.drawio) | ALB, ECS Fargate task and its modules, AppConfig, Bedrock, DynamoDB, CloudWatch alarms, SNS, ECR |
| [request-flow](genai-model-gateway/request-flow.drawio) | `POST /v1/generate` through config lookup, breaker check, Bedrock call, fallback and the degraded 503 |
| [circuit-breaker-states](genai-model-gateway/circuit-breaker-states.drawio) | closed, open and half_open transitions stored in DynamoDB |

## doc-knowledge-platform (planned target; only M1 is implemented)

| Diagram | Shows |
|---|---|
| [ingestion-path](doc-knowledge-platform/ingestion-path.drawio) | S3, EventBridge, SQS and DLQ, Step Functions workflow, quarantine, Textract, embeddings, vector stores, manifest |
| [query-path](doc-knowledge-platform/query-path.drawio) | Identity-based department filter, rewrite, embed, search, merge, rerank, generate, citation validation |

Source for the planned design: `.claude/plans/domain1-project2-doc-knowledge-platform.md`.
Update these diagrams when milestones change the design.

## Planned projects for domains 1 to 5

These show the planned design from `.claude/plans/`. Nothing below is built yet, so update a diagram when its plan changes.

### Domain 1

**prompt-governance-service** (planned)

| Diagram | Shows |
|---|---|
| [d1-pgs-architecture](prompt-governance-service/d1-pgs-architecture.drawio) | Release path, state tables, runtime path (ALB, Fargate, Bedrock Flow, guardrail) and audit trail |
| [d1-pgs-release-flow](prompt-governance-service/d1-pgs-release-flow.drawio) | `pgs-release` state machine: Map over cases, gate, human approval, `activate`, rollback |

**domain1-capstone-governed-knowledge-assistant** (planned capstone)

| Diagram | Shows |
|---|---|
| [d1-gka-architecture](domain1-capstone-governed-knowledge-assistant/d1-gka-architecture.drawio) | Eight-step request path, modules coloured by origin project, tables, AppConfig, Bedrock, S3 Vectors |
| [d1-gka-release-and-audit](domain1-capstone-governed-knowledge-assistant/d1-gka-release-and-audit.drawio) | Single release gate for prompt and routing changes, and the six-step audit chain |

### Domain 2

**support-triage-agent** (planned)

| Diagram | Shows |
|---|---|
| [d2-support-triage-architecture](support-triage-agent/d2-support-triage-architecture.drawio) | API Gateway, Step Functions, Strands agent, AgentCore Gateway, tool Lambdas, approval queue, refund Lambda |
| [d2-support-triage-approval-flow](support-triage-agent/d2-support-triage-approval-flow.drawio) | State machine with `waitForTaskToken` approval, decline and timeout paths |

**genai-api-gateway-service** (planned)

| Diagram | Shows |
|---|---|
| [d2-gas-architecture](genai-api-gateway-service/d2-gas-architecture.drawio) | REST API with `/chat` (container Lambda, Bedrock) and `/jobs` (SQS, DLQ, worker, DynamoDB) |
| [d2-gas-router-fallback-flow](genai-api-gateway-service/d2-gas-router-fallback-flow.drawio) | Validate, classify, pick model, fallback rungs and the saved-request path |

**claims-intake-integration** (planned)

| Diagram | Shows |
|---|---|
| [d2-claims-architecture](claims-intake-integration/d2-claims-architecture.drawio) | Signed webhook, adapter, EventBridge bus, claim workflow, Data Automation callback, gateway, write-back, pipeline |
| [d2-claims-workflow-flow](claims-intake-integration/d2-claims-workflow-flow.drawio) | Claim state machine: task token, confidence choice, summarize, one rewrite loop, write-back |

**domain2-capstone-governed-support-assistant** (planned capstone)

| Diagram | Shows |
|---|---|
| [d2-capstone-runtime-architecture](domain2-capstone-governed-support-assistant/d2-capstone-runtime-architecture.drawio) | Chat path, refund approval state machine, document pipeline, model gateway |
| [d2-capstone-governance-architecture](domain2-capstone-governed-support-assistant/d2-capstone-governance-architecture.drawio) | Roles, gateway guardrail condition, denied direct Bedrock, logging, evaluation gate, canary rollback |

### Domain 3

**genai-safety-gateway** (planned)

| Diagram | Shows |
|---|---|
| [d3-safety-gateway-architecture](genai-safety-gateway/d3-safety-gateway-architecture.drawio) | Pre-filter, answer and post-validator Lambdas, review lane, metrics, CI, IAM roles |
| [d3-safety-gateway-flow](genai-safety-gateway/d3-safety-gateway-flow.drawio) | Layer-by-layer decision flow and the response each outcome returns |

**private-pii-rag** (planned)

| Diagram | Shows |
|---|---|
| [d3-private-pii-rag-architecture](private-pii-rag/d3-private-pii-rag-architecture.drawio) | Private VPC with endpoints, redaction, buckets, KMS, Knowledge Base, Macie, CloudTrail |
| [d3-private-pii-rag-pseudonymization-flow](private-pii-rag/d3-private-pii-rag-pseudonymization-flow.drawio) | Ingest and query lanes sharing one pseudonymization, with re-identification decision |

**governed-assistant** (planned)

| Diagram | Shows |
|---|---|
| [d3-governed-assistant-architecture](governed-assistant/d3-governed-assistant-architecture.drawio) | FastAPI steps, evidence plane joined by `request_id`, IAM deny |
| [d3-governed-assistant-release-and-remediation](governed-assistant/d3-governed-assistant-release-and-remediation.drawio) | CodeBuild gate, model card, SSM repin, alarm-driven remediation, weekly fairness run |

**domain3-capstone-governed-knowledge-assistant** (planned capstone)

| Diagram | Shows |
|---|---|
| [d3-capstone-runtime-architecture](domain3-capstone-governed-knowledge-assistant/d3-capstone-runtime-architecture.drawio) | P1, P2 and P3 joined behind one API, 8 VPC endpoints, ingestion, evidence plane |
| [d3-capstone-governance-architecture](domain3-capstone-governed-knowledge-assistant/d3-capstone-governance-architecture.drawio) | Release gate with adversarial suite, remediation, fairness schedule, audit drill |

### Domain 4

**cost-aware-gateway** (planned)

| Diagram | Shows |
|---|---|
| [d4-cag-architecture](cost-aware-gateway/d4-cag-architecture.drawio) | Fargate gateway, caches, tier profiles, metrics, alarms, cost tooling, batch lane |
| [d4-cag-request-flow](cost-aware-gateway/d4-cag-request-flow.drawio) | Budget, exact and semantic cache, classify, tier, escalate once, throttle fallback |

**streaming-rag-service** (planned)

| Diagram | Shows |
|---|---|
| [d4-srs-architecture](streaming-rag-service/d4-srs-architecture.drawio) | SSE service, parallel retrieval stage, concurrency limit, ConverseStream, auto scaling, batch lane |
| [d4-srs-request-flow](streaming-rag-service/d4-srs-request-flow.drawio) | `/ask` flow with pre-computed hit, semaphore and 429 degrade path |

**genai-observability** (planned)

| Diagram | Shows |
|---|---|
| [d4-gobs-architecture](genai-observability/d4-gobs-architecture.drawio) | FastAPI with ADOT sidecar, invocation logs, metrics, dashboard, alarms, canary and golden runner |
| [d4-gobs-detection-map](genai-observability/d4-gobs-detection-map.drawio) | Seven failure modes mapped to signal and detector |

**domain4-capstone-tuned-observed-service** (planned capstone)

| Diagram | Shows |
|---|---|
| [d4-cap-architecture](domain4-capstone-tuned-observed-service/d4-cap-architecture.drawio) | Joined service with caches, tier profiles, Knowledge Base, observability and scaling |
| [d4-cap-pipeline-and-tuning-loop](domain4-capstone-tuned-observed-service/d4-cap-pipeline-and-tuning-loop.drawio) | Seven-step pipeline, feature flags, M5 tuning loop and failure drills |

### Domain 5

**genai-eval-harness** (planned)

| Diagram | Shows |
|---|---|
| [d5-evalharness-architecture](genai-eval-harness/d5-evalharness-architecture.drawio) | `evalharness` CLI, scorers, gate, CodeBuild, Bedrock, hourly canary, feedback and reporting |
| [d5-evalharness-gate-flow](genai-eval-harness/d5-evalharness-gate-flow.drawio) | Gate flowchart with exit codes 0, 1 and 2 (fail closed) |

**genai-troubleshooting-toolkit** (planned)

| Diagram | Shows |
|---|---|
| [d5-tkit-architecture](genai-troubleshooting-toolkit/d5-tkit-architecture.drawio) | Five-stage pipeline, `tkit` CLI, logs and traces |
| [d5-tkit-triage-flow](genai-troubleshooting-toolkit/d5-tkit-triage-flow.drawio) | `toolkit diagnose` decision tree, Q1 to Q6 |

**genai-evaluation-gaps-lab** (planned)

| Diagram | Shows |
|---|---|
| [d5-gapslab-architecture](genai-evaluation-gaps-lab/d5-gapslab-architecture.drawio) | Six independent experiments feeding the decision table |
| [d5-gapslab-canary-split-flow](genai-evaluation-gaps-lab/d5-gapslab-canary-split-flow.drawio) | Deterministic 90/10 split, per-arm metrics and stop rule |

**domain5-capstone-quality-loop** (planned capstone)

| Diagram | Shows |
|---|---|
| [d5-qloop-architecture](domain5-capstone-quality-loop/d5-qloop-architecture.drawio) | Gate, canary, rollback, feedback and sampler in three milestone slices |
| [d5-qloop-loop-flow](domain5-capstone-quality-loop/d5-qloop-loop-flow.drawio) | Closed quality loop from gate to deploy, canary, diagnosis, review and golden set |
