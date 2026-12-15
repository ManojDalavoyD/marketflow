# MarketFlow — Enterprise Direct-Mail Data Processing Platform

**Author & Maintainer:** **Manoj Dalavoy** ([`ManojDalavoyD`](https://github.com/ManojDalavoyD/marketflow))  
**Stack:** Python 3.11 · FastAPI · **Polars** · React 18 (TypeScript) · Dual PostgreSQL 16 RDS · scikit-learn · Terraform · AWS ECS Fargate / ALB / S3 / SQS / SES

---

## Overview
**MarketFlow** is an enterprise direct-mail data quality, postal hygiene, compliance suppression, campaign pooling, tolerance control, and AI propensity platform built for LBG. It brings partner file intake, USPS CASS/DPV standardization, NCOALink move updates, configurable deduplication & survivorship, Dual-RDS compliance suppression, maker-checker approvals, and audit lineage completely in-house.

### Key Highlights
- **1,050,000+ Records in 19.44s:** Vectorized Rust-backed **Polars** pipeline with Parquet stage checkpoints ([1M POC Benchmark](docs/qa/POC_1M_BENCHMARK.md)).
- **Dual-RDS Data Governance:** Physically isolates LBG/CRM data (`DATABASE_URL`) from third-party Acxiom & USPS CASS/NCOA reference data (`ACXIOM_DATABASE_URL`) inside private VPC subnets.
- **Configurable Rules & Deduplication:** Match Key Presets (`strict`, `standard`, `relaxed`), Household Survivorship (`most_recent_then_most_complete`, `most_complete`, `highest_propensity`), NCOA Lookback Windows (`18–48m`), and `reject_missing_unit`.
- **Full Transparency & Auditability:** Non-overwriting **Auto-Map CSV Suggestions**, **Before → After CASS Standardization Diff**, **Row # & CSV Line** tracking (even on `NEEDS_REVIEW` pauses), **Mid-Layer Hygiene Report CSV**, **PDF Compliance Certificates**, and **HTML SES Emails**.
- **AI Propensity & Beta ML Suite:** Logistic propensity scoring (`marketflow-propensity-v1`), `HistGradientBoostingClassifier` US-State ML (`ROC-AUC 0.8315`), `[BETA]` `IsolationForest` File Anomaly Guardrail, and `[BETA]` `TF-IDF` Fuzzy CASS Address Repair ([ML Models & AI Engine](docs/architecture/ML_MODELS_AND_AI_ENGINE.md)).
- **20 Canonical & Beta Widgets + Custom Python/SQL:** Modular 7-stage Pipeline Designer with Bank Active Default Pipelines, Versioned Archive, and stage-aware custom `PYTHON`/`SQL` widgets ([Widgets & Pipeline Reference](docs/architecture/WIDGETS_AND_PIPELINE_REFERENCE.md)).
- **Hands-Free AWS S3 Auto-Intake:** Onboarding a partner auto-creates `partners/<code>/inbox/` in S3; CSV drops flow via S3 → SQS → `beat` → `worker` → SES automatically.

---

## Complete Documentation Index

| Document | Description |
|---|---|
| **[User Manual](docs/USER_MANUAL.md)** | Complete role-by-role guide (Admin, Data Ops, Analyst, Read-Only), demo logins & bank matrix, job creation, Before→After CASS diff, and Maker-Checker approvals |
| **[Architecture & Data Flow](ARCHITECTURE.md)** | High-level AWS VPC, ALB, ECS Fargate, Dual RDS, and 7-stage Polars pipeline Mermaid diagrams |
| **[Database Schema (Dual RDS)](docs/architecture/DATABASE_SCHEMA.md)** | Mermaid ER diagram, all 22 tables across Company RDS & Acxiom RDS, and `rule_sets.config` JSON schema |
| **[Widgets & 7-Stage Pipeline Reference](docs/architecture/WIDGETS_AND_PIPELINE_REFERENCE.md)** | All 20 canonical & Beta AI widgets, custom Python/SQL modes, inputs/outputs, and Bank Active Pipelines |
| **[ML Models & AI Engine](docs/architecture/ML_MODELS_AND_AI_ENGINE.md)** | Architecture, inputs, outputs, scoring math, and training scripts for all 4 AI/ML models |
| **[Tools & Tech Stack](docs/architecture/TOOLS_AND_TECH_STACK.md)** | Full inventory of backend, frontend, ML, security, and AWS services & why each was chosen |
| **[Synthesised Data Snapshots](docs/architecture/SYNTHETIC_DATA_SNAPSHOTS.md)** | Snapshots & counts of all 10 US banks, 14 RBAC users, 850+ CRM rows, 970+ Acxiom rows, CASS & NCOA datasets |
| **[1M+ Records POC Benchmark](docs/qa/POC_1M_BENCHMARK.md)** | Verified `19.44s` benchmark on 1,050,000+ synthetic records with planted defect verification |
| **[Deployment Strategies & Guide](docs/deployment/DEPLOYMENT_GUIDE.md)** | Terraform IaC, ECR/ECS rolling deployment, SSM Bastion for private RDS, post-demo `terraform destroy` cleanup, and local fallback |
| **[UI Design System](docs/design/UI_DESIGN_SYSTEM.md)** | Design tokens, layout rules, and component standards |
| **[Rules Schema & Thresholds](docs/jira/RULES_SCHEMA_AND_THRESHOLDS.md)** | Detailed tolerance rules and validation schemas |
| **[CASS / NCOA Research & Planted Errors](docs/research/CASS_NCOA_RESEARCH_NOTE.md)** | Postal research notes and [Planted Errors Manifest](docs/qa/PLANTED_ERRORS_MANIFEST.md) |

---

## Quick Verification (Local / Offline)
```powershell
# 1. Backend tests (40+ tests including 1,050,000-row benchmark) & lint
cd backend
$env:STORAGE_BACKEND='local'
..\.venv\Scripts\pytest.exe -q
..\.venv\Scripts\ruff.exe check app tests

# 2. Frontend typecheck & production build
cd ..\frontend
npm run build

# 3. Terraform validation
cd ..\infra\terraform
terraform init -backend=false
terraform validate
```
