import hashlib
from pathlib import Path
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


class LocalStorageBackend:
    """Local filesystem object storage for running without MinIO/AWS S3."""

    def __init__(self, root: str = "./local_s3") -> None:
        self._root = Path(root)

    def _path(self, bucket: str, key: str) -> Path:
        return self._root / bucket / key

    def put_bytes(
        self,
        bucket: str,
        key: str,
        data: bytes,
        content_type: str = "application/octet-stream",
    ) -> str:
        path = self._path(bucket, key)
        if key.endswith("/"):
            path.mkdir(parents=True, exist_ok=True)
            return f"local://{bucket}/{key}"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return f"local://{bucket}/{key}"

    def get_bytes(self, bucket: str, key: str) -> bytes:
        return self._path(bucket, key).read_bytes()

    def exists(self, bucket: str, key: str) -> bool:
        return self._path(bucket, key).is_file()

    def delete_object(self, bucket: str, key: str) -> None:
        path = self._path(bucket, key)
        if path.is_file():
            path.unlink()

    def list_keys(self, bucket: str, prefix: str = "") -> list[str]:
        bucket_dir = self._root / bucket
        if not bucket_dir.exists():
            return []
        keys: list[str] = []
        for p in bucket_dir.rglob("*"):
            if p.is_file():
                rel = p.relative_to(bucket_dir).as_posix()
                if rel.startswith(prefix):
                    keys.append(rel)
        return keys


def compute_sha256(data: bytes) -> str:
    """Return hex SHA-256 checksum for raw file bytes."""
    return hashlib.sha256(data).hexdigest()


def get_storage_backend() -> StorageBackend:
    """Factory returning local filesystem or configured S3/MinIO storage backend."""
    if get_settings().storage_backend.lower() == "local":
        return LocalStorageBackend()
    return S3StorageBackend()
