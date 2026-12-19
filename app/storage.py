from obstore.store import LocalStore, S3Store

from app.config import Settings


def build_store(settings: Settings, public: bool = False) -> LocalStore | S3Store:
    if settings.storage_backend == "local":
        return LocalStore(settings.storage_dir, mkdir=True)
    return S3Store(
        settings.s3_bucket,
        endpoint=(public and settings.s3_public_url) or settings.s3_endpoint_url,
        region=settings.s3_region,
        access_key_id=settings.s3_access_key_id,
        secret_access_key=settings.s3_secret_access_key.get_secret_value(),
        client_options={"allow_http": True},
    )
