# MarketFlow — AWS Terraform Deployment Guide (`dev` / `qa` / `prod`)

## 1. Provisioned AWS Resources
- **Networking:** VPC, 2 public + 2 private subnets, Internet Gateway, Security Groups (`alb`, `ecs`, `data`)
- **Storage & Events:** 4 KMS-encrypted S3 buckets (`landing`, `raw`, `outputs`, `reference`) + S3 → SQS event notification on `landing`
- **Data & Cache:** Encrypted RDS PostgreSQL 16 + ElastiCache Redis 7
- **Security:** KMS Key (auto-rotation), Secrets Manager (`JWT_SECRET_KEY`, `DATABASE_URL`)
- **Compute & Routing:** ECR repositories, ECS Fargate Cluster (`api`, `worker`), Application Load Balancer

## 2. Deploy Commands
```powershell
cd infra/terraform
terraform init
terraform validate

# Deploy dev (or qa / prod)
terraform plan  -var-file="envs/dev.tfvars.example"
terraform apply -var-file="envs/dev.tfvars.example"
```

## 3. Build & Push Docker Images to ECR
After `terraform apply`, push `backend` and `frontend` images to `ecr_api_repository` and `ecr_frontend_repository` outputs, then force a new ECS deployment.
