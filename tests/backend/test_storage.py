import io
import os
import urllib.request
from datetime import timedelta

import obstore
import pytest
from pydantic import ValidationError

from app.config import Settings
from app.storage import build_store

needs_s3 = pytest.mark.skipif(
    not os.environ.get("S3_TEST_ENDPOINT_URL"), reason="S3_TEST_ENDPOINT_URL is not set"
)


def s3_settings(**overrides) -> Settings:
    values = {
        "storage_backend": "s3",
        "s3_endpoint_url": os.environ.get("S3_TEST_ENDPOINT_URL"),
        "s3_public_url": None,
        "s3_access_key_id": os.environ.get("S3_TEST_ACCESS_KEY_ID"),
        "s3_secret_access_key": os.environ.get("S3_TEST_SECRET_ACCESS_KEY"),
        "s3_bucket": "scenario-manager",
    }
    return Settings(**{**values, **overrides})


def test_local_store_keeps_files_in_its_folder(tmp_path):
    store = build_store(
        Settings(storage_backend="local", storage_dir=tmp_path / "storage")
    )

    obstore.put(store, "runs/a.json", b"{}")

    assert (tmp_path / "storage/runs/a.json").read_bytes() == b"{}"


@needs_s3
def test_file_uploaded_in_parts_reads_back():
    store = build_store(s3_settings())
    data = os.urandom(9 * 1024 * 1024)

    obstore.put(store, "tests/map.xodr", io.BytesIO(data))

    assert obstore.get(store, "tests/map.xodr").bytes() == data
    obstore.delete(store, "tests/map.xodr")


@needs_s3
def test_download_link_opens_without_credentials():
    settings = s3_settings()
    obstore.put(build_store(settings), "tests/link.json", b'{"ok": true}')

    url = obstore.sign(
        build_store(settings, public=True),
        "GET",
        "tests/link.json",
        timedelta(hours=1),
    )

    with urllib.request.urlopen(url) as link:
        assert link.read() == b'{"ok": true}'
    obstore.delete(build_store(settings), "tests/link.json")


def test_download_links_point_to_the_public_address():
    settings = s3_settings(
        s3_endpoint_url="http://garage:3900",
        s3_public_url="https://s3.example.org",
        s3_access_key_id="test-key",
        s3_secret_access_key="test-secret",
    )

    url = obstore.sign(
        build_store(settings, public=True), "GET", "a.json", timedelta(hours=1)
    )

    assert url.startswith("https://s3.example.org/scenario-manager/a.json?")


def test_s3_storage_needs_an_address_and_a_key():
    with pytest.raises(ValidationError, match="STORAGE_BACKEND=s3 needs"):
        Settings(
            storage_backend="s3",
            s3_endpoint_url=None,
            s3_access_key_id="",
            s3_secret_access_key="",
        )
