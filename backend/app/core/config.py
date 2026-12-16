from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "dev"
    app_name: str = "MarketFlow"
    debug: bool = False
    cors_allowed_origins: str = "*"
    allow_demo_seed: bool = False

    jwt_secret_key: str = "dev-secret-change-me"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60
    pii_encryption_key: str = ""

    database_url: str = "postgresql+psycopg://marketflow:marketflow_dev_pw@localhost:5432/marketflow"
    acxiom_database_url: str | None = None
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/1"
    use_celery_dispatch: bool = False

    storage_backend: str = "s3"
    s3_endpoint_url: str | None = None
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin"
    s3_region: str = "us-east-1"
    s3_bucket_landing: str = "marketflow-landing"
    s3_bucket_raw: str = "marketflow-raw"
    s3_bucket_outputs: str = "marketflow-outputs"
    s3_bucket_reference: str = "marketflow-reference"
    s3_bucket_seed_decoy: str = "marketflow-dev-seed-decoy"
    sqs_intake_queue_url: str = ""

    notification_backend: str = "smtp"
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_from: str = "marketflow@local.test"
    ses_region: str = "ap-southeast-2"
    dbm_team_email: str = "dbm-team@lbg.com"
    teams_webhook_url: str = ""

    data_retention_days: int = 90


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
