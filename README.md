# MarketFlow — Enterprise Direct-Mail Data Processing Platform

MarketFlow brings partner data intake, hygiene, simulated USPS CASS/NCOA postal processing, deduplication, suppression, config-driven error-rate tolerance controls, propensity scoring, and full audit lineage in-house for LBG.

## Architecture & Stack
- **Backend & Pipeline:** Python 3.11+, FastAPI, **Polars** (multithreaded Arrow DataFrames), SQLAlchemy 2.0, Celery + Redis
- **Frontend:** React 18 + TypeScript + Vite (strictly following [`docs/design/UI_DESIGN_SYSTEM.md`](docs/design/UI_DESIGN_SYSTEM.md))
- **Storage & Services:** PostgreSQL 16, S3 / MinIO, `atmoz/sftp`, MailHog / AWS SES
- **Infrastructure:** Docker Compose (local) & AWS Terraform IaC (`infra/terraform/` for `dev`, `qa`, `prod`)

## Key Documentation
- [`docs/architecture/ARCHITECTURE_AND_FLOW.md`](docs/architecture/ARCHITECTURE_AND_FLOW.md)
- [`docs/design/UI_DESIGN_SYSTEM.md`](docs/design/UI_DESIGN_SYSTEM.md)
- [`docs/jira/RULES_SCHEMA_AND_THRESHOLDS.md`](docs/jira/RULES_SCHEMA_AND_THRESHOLDS.md)
- [`docs/research/CASS_NCOA_RESEARCH_NOTE.md`](docs/research/CASS_NCOA_RESEARCH_NOTE.md)
- [`docs/qa/PLANTED_ERRORS_MANIFEST.md`](docs/qa/PLANTED_ERRORS_MANIFEST.md)

## Quick Verification
```powershell
# 1. Backend tests (includes 1,050,000-row Polars benchmark)
cd backend
..\.venv\Scripts\python.exe -m pytest -v
..\.venv\Scripts\python.exe -m ruff check app tests

# 2. Frontend production build
cd ..\frontend
npm run build

# 3. Terraform validation
cd ..\infra\terraform
terraform init -backend=false
terraform validate
```
