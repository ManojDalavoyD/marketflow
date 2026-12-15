# MarketFlow — Tools, Libraries & Tech Stack

## 1. Backend & Pipeline Engine
| Layer | Tool / Library | Role in MarketFlow |
|---|---|---|
| **Language** | Python 3.11 | Core application & data pipeline runtime |
| **API Framework** | FastAPI + Uvicorn + Pydantic v2 | REST endpoints, OpenAPI `/docs`, schema validation |
| **Data Processing** | **Polars** (Rust-backed Arrow DataFrames) | High-speed vectorized 7-stage hygiene, CASS/NCOA joins, deduplication & Parquet checkpoints |
| **Excel / PDF** | `openpyxl` + `fpdf2` | `.xlsx` intake parsing and Direct-Mail Compliance Certificate PDF generation |
| **ORM & Migrations** | SQLAlchemy 2.0 + `psycopg2-binary` | Dual-RDS ORM (`DATABASE_URL` & `ACXIOM_DATABASE_URL`) and additive schema guards |
| **Async / Scheduler** | Celery + Redis (`api`, `worker`, `beat`) | Background SQS S3 intake polling (`beat` every 60s) and pipeline execution |
| **Security & PII** | `PyJWT`, `passlib`/`bcrypt`, `cryptography` (Fernet) | JWT auth, 4-role RBAC (`Admin`, `Data Ops`, `Analyst`, `Read-Only`), encrypted PII at rest |
| **ML & AI Engine** | `scikit-learn` (`HistGradientBoostingClassifier`, `IsolationForest`, `TfidfVectorizer`, `NearestNeighbors`, `StandardScaler`), `numpy`, `pandas`, `joblib` | US-State ML Beta (`us_state_propensity_model.joblib`, ROC-AUC `0.8315`), Beta File Anomaly Guardrail (`file_anomaly_iforest.joblib`), Beta Fuzzy CASS Repair (`fuzzy_cass_tfidf.joblib`), plus logistic propensity scoring (`marketflow-propensity-v1`) |
| **Custom Widgets** | Sandboxed Python (`Polars`) & Read-Only SQL (`SELECT`/`WITH`) | Stage-aware user-authored widgets executed inline at Stages `1–7` |

## 2. Frontend Web Application
| Layer | Tool / Library | Role in MarketFlow |
|---|---|---|
| **Framework** | React 18 + TypeScript | Type-safe SPA (`frontend/src/`) |
| **Build & Bundler** | Vite 6 + `tsc -b` | Fast dev server and production bundle (`nginx:1.27-alpine`) |
| **Routing & UI** | `react-router-dom`, custom Design System (`UI_DESIGN_SYSTEM.md`) | Role-gated navigation (`RequireRole`), Auto-Map Suggestions, Jobs & DBM portals |

## 3. AWS Cloud Infrastructure & DevOps
| Service / Tool | Role in MarketFlow |
|---|---|
| **Infrastructure as Code** | **Terraform** (`infra/terraform/`) — VPC, ALB, ECS, RDS, S3, SQS, SES, IAM, Secrets Manager |
| **Compute** | **Amazon ECS (Fargate)** (`marketflow-dev-cluster`: `api`, `worker`, `beat`, `frontend`) |
| **Container Registry** | **Amazon ECR** (`marketflow-dev-api:latest`, `marketflow-dev-frontend:latest`) |
| **Load Balancing** | **Application Load Balancer (ALB)** routing `/` → `frontend` and `/api/*`, `/docs`, `/health` → `api` |
| **Databases** | **Amazon RDS PostgreSQL 16** (Private Subnets) — Primary Company RDS + Acxiom Vendor RDS |
| **Object Storage** | **Amazon S3** (`landing`, `raw`, `outputs`, `reference` buckets with lifecycle/encryption) |
| **Eventing & Mail** | **Amazon SQS** (`s3-intake-events` + DLQ) and **Amazon SES** (rejection & DBM notifications) |
| **Secrets & Monitoring** | **AWS Secrets Manager** (`marketflow-dev/app-secrets`) & **Amazon CloudWatch Logs** (`/ecs/marketflow-dev`) |
| **DB Access (Private)** | **AWS Systems Manager (SSM)** Session Manager port-forwarding bastion for pgAdmin / `psql` |
| **Containers & CI** | Docker Desktop (multi-stage builds), GitHub PR workflow (`feat/*` → `dev` → `main`), `pytest`, `ruff` |
