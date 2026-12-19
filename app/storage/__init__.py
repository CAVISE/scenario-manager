import boto3

from app.config import Settings
from app.storage.base import Storage
from app.storage.local import LocalStorage
from app.storage.s3 import S3Storage


def build_storage(settings: Settings) -> Storage:
    if settings.storage_backend == "local":
        return LocalStorage(settings.storage_dir)
    session = boto3.Session(
        aws_access_key_id=settings.s3_access_key_id,
        aws_secret_access_key=settings.s3_secret_access_key.get_secret_value(),
        region_name=settings.s3_region,
    )
    return S3Storage(
        session.client("s3", endpoint_url=settings.s3_endpoint_url),
        session.client(
            "s3", endpoint_url=settings.s3_public_url or settings.s3_endpoint_url
        ),
        settings.s3_bucket,
    )
