import hashlib
from typing import Protocol

import boto3
from botocore.exceptions import ClientError

from app.core.config import get_settings


class StorageBackend(Protocol):
    """Abstract object storage interface (MinIO locally, AWS S3 in production)."""

    def put_bytes(self, bucket: str, key: str, data: bytes, content_type: str = "application/octet-stream") -> str: ...
    def get_bytes(self, bucket: str, key: str) -> bytes: ...
    def exists(self, bucket: str, key: str) -> bool: ...
    def delete_object(self, bucket: str, key: str) -> None: ...
    def list_keys(self, bucket: str, prefix: str = "") -> list[str]: ...


class S3StorageBackend:
    """Boto3 S3-compatible storage backend (supports both MinIO and AWS S3)."""

    def __init__(self) -> None:
        settings = get_settings()
        client_kwargs: dict[str, str] = {"region_name": settings.s3_region}
        if settings.s3_endpoint_url and settings.s3_endpoint_url.strip():
            client_kwargs["endpoint_url"] = settings.s3_endpoint_url.strip()
            client_kwargs["aws_access_key_id"] = settings.s3_access_key
            client_kwargs["aws_secret_access_key"] = settings.s3_secret_key
        self._client = boto3.client("s3", **client_kwargs)

    def put_bytes(
        self,
        bucket: str,
        key: str,
        data: bytes,
        content_type: str = "application/octet-stream",
    ) -> str:
        self._client.put_object(Bucket=bucket, Key=key, Body=data, ContentType=content_type)
        return f"s3://{bucket}/{key}"

    def get_bytes(self, bucket: str, key: str) -> bytes:
        resp = self._client.get_object(Bucket=bucket, Key=key)
        return resp["Body"].read()

    def exists(self, bucket: str, key: str) -> bool:
        try:
            self._client.head_object(Bucket=bucket, Key=key)
            return True
        except ClientError:
            return False

    def delete_object(self, bucket: str, key: str) -> None:
        self._client.delete_object(Bucket=bucket, Key=key)

    def list_keys(self, bucket: str, prefix: str = "") -> list[str]:
        paginator = self._client.get_paginator("list_objects_v2")
        keys: list[str] = []
        for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
            for obj in page.get("Contents", []):
                keys.append(obj["Key"])
        return keys


def compute_sha256(data: bytes) -> str:
    """Return hex SHA-256 checksum for raw file bytes."""
    return hashlib.sha256(data).hexdigest()


def get_storage_backend() -> S3StorageBackend:
    """Factory returning the configured S3/MinIO storage backend."""
    return S3StorageBackend()
