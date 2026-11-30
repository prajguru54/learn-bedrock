# Amazon Bedrock Learning Repository

A hands-on learning repository for building production-oriented generative AI applications with Amazon Bedrock using Python, Boto3, FastAPI, Docker, CDK, and AWS-managed services.

The repository also tracks preparation for the **AWS Certified Generative AI Developer - Professional (AIP-C01)** certification.

## Repository Goals

- Learn Bedrock APIs and AWS service integration through small, runnable applications.
- Progress from first model calls to RAG, agents, Guardrails, resilience, observability, and deployment.
- Practice architecture and operational patterns covered by the AIP-C01 exam.
- Keep deployable projects independent with their own Python environments and infrastructure.

## Projects

| Project | Purpose | Main AWS and application technologies |
|---|---|---|
| [GenAI Model Gateway](./genai-model-gateway/) | FastAPI gateway for Bedrock tasks with dynamic routing, fallback, a DynamoDB-backed circuit breaker, and CloudWatch metrics | Bedrock, AppConfig, DynamoDB, ECS Fargate, ALB, ECR, CloudWatch, CDK |

Additional directories:

- [`docs/`](./docs/) contains certification study material and domain documentation.
- [`prompts/`](./prompts/) contains reusable study-plan and documentation prompts.
- [AIP-C01 Exam Guide](./aip_01_exam_guide.md) provides the certification domain and task reference.
- [Developer Background](./my_background.md) describes the learning approach and prior experience.

## Study Plans

Planning is complete for all five AIP-C01 domains. Each domain has three project plans and a capstone plan in [`.claude/plans/`](./.claude/plans/). The plans are markdown only and describe the milestones, decisions, and checklists for each project. Build status shows how much code exists.

Domain 5 has only two project workshops in its study guide. Its third plan is an extra lab for the gaps the guide leaves out.

| Domain | Project 1 | Project 2 | Project 3 | Capstone |
|---|---|---|---|---|
| 1. Foundation Model Integration, Data Management, and Compliance | [genai-model-gateway](./.claude/plans/domain1-project1-genai-model-gateway.md) | [doc-knowledge-platform](./.claude/plans/domain1-project2-doc-knowledge-platform.md) | [prompt-governance-service](./.claude/plans/domain1-project3-prompt-governance-service.md) | [governed-knowledge-assistant](./.claude/plans/domain1-capstone-governed-knowledge-assistant.md) |
| 2. Implementation and Integration | [support-triage-agent](./.claude/plans/domain2-project1-support-triage-agent.md) | [genai-api-gateway-service](./.claude/plans/domain2-project2-streaming-routed-api.md) | [claims-intake-integration](./.claude/plans/domain2-project3-claims-intake-integration.md) | [governed-support-assistant](./.claude/plans/domain2-capstone-governed-support-assistant.md) |
| 3. AI Safety, Security, and Governance | [genai-safety-gateway](./.claude/plans/domain3-project1-safety-gateway.md) | [private-pii-rag](./.claude/plans/domain3-project2-private-pii-knowledge-assistant.md) | [governed-assistant](./.claude/plans/domain3-project3-auditable-governed-assistant.md) | [governed-knowledge-assistant](./.claude/plans/domain3-capstone-governed-knowledge-assistant.md) |
| 4. Operational Efficiency and Optimization | [cost-aware-gateway](./.claude/plans/domain4-project1-cost-aware-gateway.md) | [streaming-rag-service](./.claude/plans/domain4-project2-streaming-rag-service.md) | [genai-observability](./.claude/plans/domain4-project3-genai-observability.md) | [tuned-observed-service](./.claude/plans/domain4-capstone-tuned-observed-service.md) |
| 5. Testing, Validation, and Troubleshooting | [genai-eval-harness](./.claude/plans/domain5-project1-eval-release-gate-harness.md) | [genai-troubleshooting-toolkit](./.claude/plans/domain5-project2-troubleshooting-toolkit.md) | [genai-evaluation-gaps-lab](./.claude/plans/domain5-project3-evaluation-gaps-lab.md) | [genai-quality-loop](./.claude/plans/domain5-capstone-quality-loop.md) |

**Build status**

- Built: Domain 1 Project 1 (`genai-model-gateway`), through its container and infrastructure milestone.
- Partly built: Domain 1 Project 2 (`doc-knowledge-platform`), with the corpus, golden set, design note, and scripts in place but no pipeline code yet.
- Not started: every other project and every capstone.

The plans flag API fields, IAM actions, Region availability, and quotas they could not confirm as "unverified". Check those against current AWS documentation before building.

## Recommended Learning Path

1. Review the **AIP-C01 exam guide** and the topic-specific material in [`docs/`](./docs/).
2. Build and study the **GenAI Model Gateway**:
   - Route tasks by configuration.
   - Add fallback and circuit-breaker behavior.
   - Package the service in Docker.
   - Deploy it with AWS CDK to ECS Fargate.
   - Evaluate latency and publish operational metrics.
3. Add new deployable projects incrementally so each project remains independently runnable and deployable.

Each project should be developed and run independently. This repository does not use a root-level Python workspace.

## Prerequisites

Common prerequisites for AWS-backed examples:

- Python 3.12 or later
- [uv](https://docs.astral.sh/uv/) package manager
- AWS CLI v2
- AWS account credentials configured locally
- Bedrock model access enabled in the AWS region used by the project
- Node.js and AWS CDK for CDK projects

Verify the local setup:

```bash
python --version
uv --version
aws --version
aws sts get-caller-identity
```

For the model gateway:

```bash
cd genai-model-gateway
uv sync
cp .env.example .env
```

Follow the project README for required environment variables, AWS resources, deployment steps, and cleanup instructions.

## AWS Security and Cost

- Use IAM roles and least-privilege policies for AWS workloads.
- Prefer temporary AWS credentials or AWS IAM Identity Center over long-lived access keys.
- Do not commit `.env` files, AWS credentials, secrets, or private resource identifiers.
- Bedrock usage, ECS tasks, load balancers, databases, vector storage, and supporting resources may incur AWS charges.
- Run teardown steps after demonstrations to avoid unnecessary recurring costs.

For detailed setup or operational instructions, always use the README inside the relevant project because resource names and deployment configurations are project-specific.
