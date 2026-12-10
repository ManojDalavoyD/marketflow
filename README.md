# MarketFlow — Enterprise Direct-Mail Data Processing Platform

MarketFlow brings partner data intake, hygiene, USPS CASS/NCOA postal processing, configurable deduplication & survivorship, dual-RDS compliance suppression, campaign pooling, config-driven tolerance controls, AI propensity scoring, and full audit lineage in-house for LBG.

## Architecture & Stack
- **Backend & Pipeline:** Python 3.11, FastAPI, **Polars** (multithreaded Arrow DataFrames), SQLAlchemy 2.0, Celery + Redis
- **Frontend:** React 18 + TypeScript + Vite ([`docs/design/UI_DESIGN_SYSTEM.md`](docs/design/UI_DESIGN_SYSTEM.md))
- **Databases & Storage:** Dual PostgreSQL 16 RDS (Company RDS + Acxiom Vendor RDS), Amazon S3, SQS, SES, Secrets Manager
- **Infrastructure:** Terraform IaC (`infra/terraform/`), Amazon ECS Fargate (`api`, `worker`, `beat`, `frontend`), ECR, ALB

## Key Documentation
- [`ARCHITECTURE.md`](ARCHITECTURE.md) — High-level AWS & 7-stage pipeline Mermaid diagrams
- [`docs/architecture/DATABASE_SCHEMA.md`](docs/architecture/DATABASE_SCHEMA.md) — Dual-RDS ER diagram, tables & RuleSet JSON schema
- [`docs/architecture/TOOLS_AND_TECH_STACK.md`](docs/architecture/TOOLS_AND_TECH_STACK.md) — Complete tools, libraries & AWS services inventory
- [`docs/deployment/DEPLOYMENT_GUIDE.md`](docs/deployment/DEPLOYMENT_GUIDE.md) — Terraform, ECR/ECS rollout, private RDS SSM access & local setup
- [`docs/architecture/ARCHITECTURE_AND_FLOW.md`](docs/architecture/ARCHITECTURE_AND_FLOW.md) — Detailed pipeline & RBAC flow
- [`docs/jira/RULES_SCHEMA_AND_THRESHOLDS.md`](docs/jira/RULES_SCHEMA_AND_THRESHOLDS.md) — Rules & tolerance thresholds reference
- [`docs/research/CASS_NCOA_RESEARCH_NOTE.md`](docs/research/CASS_NCOA_RESEARCH_NOTE.md) & [`docs/qa/PLANTED_ERRORS_MANIFEST.md`](docs/qa/PLANTED_ERRORS_MANIFEST.md)

## Quick Verification
```powershell
# 1. Backend tests & lint
cd backend
$env:STORAGE_BACKEND='local'
..\.venv\Scripts\pytest.exe -q
..\.venv\Scripts\ruff.exe check app tests

# 2. Frontend production build
cd ..\frontend
npm run build

# 3. Terraform validation
cd ..\infra\terraform
terraform init -backend=false
terraform validate
```
