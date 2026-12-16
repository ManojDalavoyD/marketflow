# MarketFlow — Deployment & Operations Guide

## 1. Deployment & AWS Runtime Diagram

```mermaid
flowchart LR
    subgraph Dev["Developer & GitHub"]
        Code["Feature Branch\npytest · ruff · npm run build"] -->|PR| DevBr["dev / main"]
        DevBr -->|Docker Build & Push| ECR["Amazon ECR\napi:latest · frontend:latest"]
        TF["Terraform IaC\ninfra/terraform/"] -->|terraform apply| AWS
    end

    subgraph AWS["AWS ap-southeast-2 (Account 814389022130)"]
        ALB["Application Load Balancer\n/ -> frontend · /api -> api"]
        subgraph ECS["ECS Fargate (marketflow-dev-cluster)"]
            FE["marketflow-dev-frontend\nNginx + React SPA"]
            API["marketflow-dev-api\nFastAPI 1024 CPU / 2048 MB\nUSE_CELERY_DISPATCH=true"]
            WRK["marketflow-dev-worker\nCelery + Polars 2048 CPU / 4096 MB"]
            BEAT["marketflow-dev-beat\nSQS Poller 256 CPU / 512 MB"]
        end
        subgraph Data["Private VPC & Managed Services"]
            SM["Secrets Manager\nmarketflow-dev/app-secrets"]
            REDIS[("ElastiCache Redis\nCelery Broker + Cache")]
            RDS1[("Company RDS (marketflow-dev-pg)\nPostgreSQL 16")]
            RDS2[("Acxiom RDS (leadflow-db)\nPostgreSQL 16")]
            S3["Amazon S3 (5 Buckets)\nlanding · raw · outputs · reference · seed-decoy"]
            SQS["Amazon SQS\ns3-intake-events"]
            SES["Amazon SES\nPartner & DBM Mail"]
            SSM["SSM Bastion\npgAdmin Port-Forward"]
        end
    end

    ECR -->|Pull Images| ECS
    ALB --> FE
    ALB --> API
    S3 -->|ObjectCreated| SQS --> BEAT --> REDIS --> WRK
    API -->|Celery Task| REDIS
    API --> RDS1
    API --> RDS2
    WRK --> RDS1
    WRK --> RDS2
    WRK --> S3
    WRK --> SES
    SM -.-> ECS
    SSM -.-> RDS1
    SSM -.-> RDS2
```

---

## 2. Live AWS Environment (`ap-southeast-2`, Account `814389022130`)
- **Web UI (ALB):** `http://marketflow-dev-alb-1217732477.ap-southeast-2.elb.amazonaws.com/`
- **Swagger / OpenAPI:** `http://marketflow-dev-alb-1217732477.ap-southeast-2.elb.amazonaws.com/docs`
- **Health Check:** `http://marketflow-dev-alb-1217732477.ap-southeast-2.elb.amazonaws.com/health`
- **ECS Cluster (`marketflow-dev-cluster`):**
  - `marketflow-dev-api` (`1024 CPU / 2048 MB`, `USE_CELERY_DISPATCH=true`)
  - `marketflow-dev-worker` (`2048 CPU / 4096 MB`, `--concurrency=4`)
  - `marketflow-dev-beat` (`256 CPU / 512 MB`)
  - `marketflow-dev-frontend` (`256 CPU / 512 MB`)
- **S3 Buckets (5):** `marketflow-dev-landing`, `marketflow-dev-raw`, `marketflow-dev-outputs`, `marketflow-dev-reference`, `marketflow-dev-seed-decoy`
- **Dual RDS Instances:** `marketflow-dev-pg` (`DATABASE_URL`) and `leadflow-db` (`ACXIOM_DATABASE_URL`)
- **SQS Queue:** `marketflow-dev-s3-intake-events`
- **Secrets Manager:** `marketflow-dev/app-secrets` (`DATABASE_URL`, `ACXIOM_DATABASE_URL`, `JWT_SECRET_KEY`, `PII_ENCRYPTION_KEY`)

---

## 3. Infrastructure Provisioning (Terraform)
All AWS resources are defined in `infra/terraform/`.

```powershell
cd C:\Users\manoj.d\Desktop\MarketFlow\infra\terraform
terraform init
terraform plan
terraform apply
```

> [!NOTE]
> While AWS SES is in sandbox mode in `ap-southeast-2`, verify both the sender email and any partner/DBM recipient emails in **Amazon SES → Identities**.

---

## 4. Build, Push & Redeploy Containers (ECR → ECS)

### 4.1 Authenticate Docker to ECR
```powershell
aws ecr get-login-password --region ap-southeast-2 | docker login --username AWS --password-stdin 814389022130.dkr.ecr.ap-southeast-2.amazonaws.com
```

### 4.2 Build & Push Images
```powershell
cd C:\Users\manoj.d\Desktop\MarketFlow

# Backend (shared by api, worker, and beat)
docker build -t 814389022130.dkr.ecr.ap-southeast-2.amazonaws.com/marketflow-dev-api:latest ./backend
docker push 814389022130.dkr.ecr.ap-southeast-2.amazonaws.com/marketflow-dev-api:latest

# Frontend (Nginx + Vite production build)
docker build -t 814389022130.dkr.ecr.ap-southeast-2.amazonaws.com/marketflow-dev-frontend:latest -f ./frontend/Dockerfile.prod ./frontend
docker push 814389022130.dkr.ecr.ap-southeast-2.amazonaws.com/marketflow-dev-frontend:latest
```

### 4.3 Trigger ECS Rolling Deployments
```powershell
aws ecs update-service --cluster marketflow-dev-cluster --service marketflow-dev-api --force-new-deployment --region ap-southeast-2 --no-cli-pager
aws ecs update-service --cluster marketflow-dev-cluster --service marketflow-dev-worker --force-new-deployment --region ap-southeast-2 --no-cli-pager
aws ecs update-service --cluster marketflow-dev-cluster --service marketflow-dev-beat --force-new-deployment --region ap-southeast-2 --no-cli-pager
aws ecs update-service --cluster marketflow-dev-cluster --service marketflow-dev-frontend --force-new-deployment --region ap-southeast-2 --no-cli-pager
```

---

## 5. Database Operations & Private RDS Access

### 5.1 One-Off Seeding Inside the Private VPC
To append 500 bank customers (Company CRM RDS) and 500 compliance records (Acxiom RDS) without exposing RDS publicly, run an ECS Fargate task using the `api` task definition:
```powershell
aws ecs run-task `
  --cluster marketflow-dev-cluster `
  --task-definition marketflow-dev-api:4 `
  --launch-type FARGATE `
  --network-configuration "awsvpcConfiguration={subnets=[subnet-0ccb633ae8d20c309,subnet-0f0e6d601b6dfaa59],securityGroups=[sg-00b91a7775e866583],assignPublicIp=ENABLED}" `
  --overrides '{"containerOverrides":[{"name":"api","command":["python","scripts/seed_more_bank_customers_and_acxiom.py"]}]}' `
  --region ap-southeast-2
```

### 5.2 Inspecting Private RDS with pgAdmin (via SSM Bastion)
Both RDS instances sit in private subnets (`publicly_accessible = false`). Connect locally via AWS SSM Session Manager port-forwarding (`localhost:15432` → Primary RDS, `localhost:15433` → Acxiom RDS) using credentials from `marketflow-dev/app-secrets`.

---

## 6. Deployment Strategies
1. **Rolling Container Deployment (Current `dev` Strategy):**
   - `aws ecs update-service --force-new-deployment` starts new Fargate tasks from `latest` ECR tags, waits for ALB `/health` (`200 OK`) and `/` (`200 OK`) target-group checks to pass, and drains old tasks with zero downtime.
2. **Environment Promotion (`dev` -> `qa` -> `prod`):**
   - `infra/terraform/envs/` separates environment sizing and secrets per stage. All changes flow through GitHub feature branches (`feat/*`) -> `dev` -> `main` release PRs.
3. **Blue/Green & Canary Ready:**
   - Because ECS services use `target_type = "ip"` behind ALB Listener Rules, AWS CodeDeploy Blue/Green target groups can be attached without changing application code.

---

## 7. Stopping AWS Hosting After Demo (Cost Cleanup)
To avoid ongoing AWS charges (RDS, ALB, Fargate, NAT/VPC) after the demo, tear down the entire stack cleanly with Terraform:

```powershell
# 1. Empty S3 buckets first if force_destroy is not enabled
aws s3 rm s3://marketflow-dev-landing --recursive --region ap-southeast-2
aws s3 rm s3://marketflow-dev-raw --recursive --region ap-southeast-2
aws s3 rm s3://marketflow-dev-outputs --recursive --region ap-southeast-2
aws s3 rm s3://marketflow-dev-reference --recursive --region ap-southeast-2
aws s3 rm s3://marketflow-dev-seed-decoy --recursive --region ap-southeast-2

# 2. Destroy Terraform-managed AWS infrastructure
cd C:\Users\manoj.d\Desktop\MarketFlow\infra\terraform
terraform destroy -var-file="envs/dev.tfvars.example"
```

---

## 8. Local Development & Offline Verification (Post-AWS Fallback)
Even after AWS hosting is stopped, the full platform runs locally using SQLite/LocalStorage or Docker Compose:

```powershell
# Backend tests (40+ tests including 1,050,000-row benchmark) & lint
cd C:\Users\manoj.d\Desktop\MarketFlow\backend
$env:STORAGE_BACKEND='local'
..\.venv\Scripts\pytest.exe -q
..\.venv\Scripts\ruff.exe check app tests

# Run Backend locally on http://localhost:8000
..\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000

# Run Frontend locally on http://localhost:5173
cd ..\frontend
npm run build
npm run dev
```
