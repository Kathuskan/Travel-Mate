import re
from pathlib import Path
from typing import Any

import boto3
from botocore.exceptions import ClientError

from app.core.config import settings


def _slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-") or "pilot"


class StorageClient:
    """Lightweight S3/MinIO helper for archiving raw import files."""

    def __init__(
        self,
        *,
        bucket: str | None = None,
        s3_client: Any | None = None,
    ) -> None:
        self.bucket = bucket or settings.MINIO_BUCKET
        self._client = s3_client or boto3.client(
            "s3",
            endpoint_url=settings.MINIO_ENDPOINT,
            aws_access_key_id=settings.MINIO_ROOT_USER,
            aws_secret_access_key=settings.MINIO_ROOT_PASSWORD,
            use_ssl=settings.MINIO_USE_SSL,
        )

    def ensure_bucket_exists(self) -> None:
        try:
            self._client.head_bucket(Bucket=self.bucket)
        except ClientError:
            self._client.create_bucket(Bucket=self.bucket)

    def archive_raw_import(
        self,
        file_path: str | Path,
        region: str,
        job_id: str,
    ) -> str:
        """Archive a raw import JSON file to MinIO/S3 and return its object key."""
        path = Path(file_path)
        payload = path.read_bytes()
        object_key = f"raw-imports/{_slugify(region)}/{job_id}/{path.name}"

        self.ensure_bucket_exists()
        self._client.put_object(
            Bucket=self.bucket,
            Key=object_key,
            Body=payload,
            ContentType="application/json",
        )
        return object_key
