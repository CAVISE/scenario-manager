import boto3

from app.config import Settings
from app.storage.base import ArtifactStorage
from app.storage.local import LocalStorage
from app.storage.s3 import S3Storage

__all__ = ["ArtifactStorage", "LocalStorage", "S3Storage", "build_storage"]


def build_storage(settings: Settings) -> ArtifactStorage:
    if settings.storage_backend == "local":
        return LocalStorage(settings.storage_dir)
    assert settings.s3_endpoint_url and settings.s3_secret_access_key  # checked by Settings

    def client(endpoint_url: str):
        return boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            region_name=settings.s3_region,
            aws_access_key_id=settings.s3_access_key_id,
            aws_secret_access_key=settings.s3_secret_access_key.get_secret_value(),
        )

    return S3Storage(
        client(settings.s3_endpoint_url),
        client(settings.s3_public_url or settings.s3_endpoint_url),
        settings.s3_bucket,
        settings.s3_link_expire_seconds,
    )
