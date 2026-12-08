# MarketFlow — Prerequisites, GitHub Repo & Local Setup (Windows)

## 1. Prerequisites & Downloads (Run in PowerShell)
Check what you already have:
```powershell
git --version; python --version; node --version; docker --version; terraform --version; aws --version
```

Install anything missing using `winget` (Windows Package Manager):
```powershell
winget install Git.Git
winget install Python.Python.3.11
winget install OpenJS.NodeJS.LTS
winget install Docker.DockerDesktop
winget install Hashicorp.Terraform
winget install Amazon.AWSCLI
winget install GitHub.cli   # Optional, makes GitHub repo creation 1 command
```
> Restart your terminal after installing, and open **Docker Desktop** once so the Docker daemon is running.

---

## 2. GitHub Repository Setup
From `C:\Users\manoj.d\.gemini\antigravity\scratch\marketflow`:

```powershell
cd C:\Users\manoj.d\.gemini\antigravity\scratch\marketflow
git init -b main
git add .
git commit -m "chore: initial MarketFlow Jira backlog, rules spec, and setup config"
```

### Option A — Using GitHub CLI (`gh`)
```powershell
gh auth login
gh repo create marketflow --private --source=. --remote=origin --push
git checkout -b dev
git push -u origin dev
```

### Option B — Using GitHub Web UI
1. Create a new private repo named `marketflow` on github.com (do **not** add README or `.gitignore` since we already created them).
2. Link and push:
```powershell
git remote add origin https://github.com/<YOUR_USERNAME>/marketflow.git
git push -u origin main
git checkout -b dev
git push -u origin dev
```
*(Recommended branch strategy: `main` = prod, `qa` = QA/staging, `dev` = active development, feature branches `feature/MF-101-...`.)*

---

## 3. Local Python & Environment Setup
```powershell
cd C:\Users\manoj.d\.gemini\antigravity\scratch\marketflow
copy .env.example .env

# Create & activate Python 3.11+ virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install backend + Polars + Celery + pytest + Faker dependencies
pip install --upgrade pip
pip install -r backend\requirements.txt
```

Generate a real local Fernet key for `PII_ENCRYPTION_KEY` in `.env`:
```powershell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```
Paste that output into `PII_ENCRYPTION_KEY=` in `.env`.

---

## 4. Local Frontend (React) Setup (When We Scaffold `frontend/`)
```powershell
cd C:\Users\manoj.d\.gemini\antigravity\scratch\marketflow\frontend
npm install
npm run dev
```

---

## 5. Local Docker Services (Free AWS Equivalents)
Once we create `docker-compose.yml` in the next step, one command will start:
- **PostgreSQL** (`localhost:5432`)
- **Redis** (`localhost:6379`)
- **MinIO (S3)** (`localhost:9000`, console `localhost:9001`)
- **atmoz/sftp** (`localhost:2222`)
- **MailHog (SMTP)** (`localhost:1025`, web UI `localhost:8025`)
- **FastAPI + Celery Worker + Celery Beat + React**

```powershell
docker compose up -d --build
```
