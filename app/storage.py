from functools import lru_cache
from pathlib import Path

import obstore
from obstore.store import LocalStore, S3Store

from app.config import Settings, get_settings
from app.log_config import get_logger

log = get_logger(__name__)


def build_store(settings: Settings) -> LocalStore | S3Store:
    if settings.storage_backend == "local":
        return LocalStore(settings.storage_dir, mkdir=True, automatic_cleanup=True)
    return S3Store(
        settings.s3_bucket,
        endpoint=settings.s3_endpoint_url,
        region=settings.s3_region,
        access_key_id=settings.s3_access_key_id,
        secret_access_key=settings.s3_secret_access_key.get_secret_value(),
        client_options={"allow_http": True},
    )


@lru_cache
def get_store() -> LocalStore | S3Store:
    return build_store(get_settings())


def upload_assets(store: LocalStore | S3Store, directory: Path) -> None:
    files = {
        f"assets/{folder}/{path.name}": path
        for folder in ("maps", "models")
        for path in (directory / folder).iterdir()
    }
    stored = [item["path"] for item in obstore.list(store, "assets/").collect()]
    obstore.delete(store, [key for key in stored if key not in files])
    for key, path in files.items():
        obstore.put(store, key, path)
    log.info("Uploaded %d maps and models to storage", len(files))
