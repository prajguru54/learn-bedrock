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
