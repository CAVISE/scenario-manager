import io
import os
import urllib.request
import uuid

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.storage import LocalStorage, build_storage

# The S3 tests run against a real server, Garage in CI.
S3_ENDPOINT = os.environ.get("S3_TEST_ENDPOINT_URL")
needs_s3 = pytest.mark.skipif(not S3_ENDPOINT, reason="S3_TEST_ENDPOINT_URL is not set")


def s3_settings(**overrides) -> Settings:
    values = {
        "storage_backend": "s3",
        "s3_endpoint_url": S3_ENDPOINT or "http://garage:3900",
        "s3_access_key_id": os.environ.get("S3_TEST_ACCESS_KEY_ID", "GK00"),
        "s3_secret_access_key": os.environ.get("S3_TEST_SECRET_ACCESS_KEY", "00"),
        "s3_bucket": os.environ.get("S3_TEST_BUCKET", "scenario-manager"),
    }
    return Settings(**{**values, **overrides})


@pytest.fixture(params=["local", pytest.param("s3", marks=needs_s3)])
def storage(request, tmp_path):
    if request.param == "local":
        return LocalStorage(tmp_path)
    return build_storage(s3_settings())


@pytest.fixture
def folder():
    """A fresh folder, so runs against one bucket do not collide."""
    return f"tests/{uuid.uuid4().hex}"


def test_saved_file_reads_back(storage, folder):
    data = os.urandom(9 * 1024 * 1024)  # S3 uploads it in parts
    storage.save(f"{folder}/map.xodr", io.BytesIO(data))

    with storage.open(f"{folder}/map.xodr") as file:
        assert file.read() == data
    storage.delete(f"{folder}/map.xodr")


def test_missing_file_is_not_found(storage, folder):
    with pytest.raises(FileNotFoundError):
        storage.open(f"{folder}/charts.json")


def test_deleted_file_is_gone(storage, folder):
    storage.save(f"{folder}/charts.json", io.BytesIO(b"{}"))

    storage.delete(f"{folder}/charts.json")
    storage.delete(f"{folder}/charts.json")

    with pytest.raises(FileNotFoundError):
        storage.open(f"{folder}/charts.json")


@pytest.mark.parametrize("key", ["", "/a", "a/", "a//b", "../a", "a/./b", "a\\b"])
def test_keys_are_relative_paths(storage, key):
    with pytest.raises(ValueError):
        storage.save(key, io.BytesIO(b""))
    with pytest.raises(ValueError):
        storage.open(key)
    with pytest.raises(ValueError):
        storage.delete(key)
    with pytest.raises(ValueError):
        storage.download_url(key)


def test_local_files_have_no_download_links(tmp_path):
    assert LocalStorage(tmp_path).download_url("results/1/charts.json") is None


@needs_s3
def test_download_link_opens_without_credentials(folder):
    storage = build_storage(s3_settings())
    storage.save(f"{folder}/charts.json", io.BytesIO(b'{"ok": true}'))

    with urllib.request.urlopen(storage.download_url(f"{folder}/charts.json")) as link:
        assert link.read() == b'{"ok": true}'
        assert link.headers["Content-Type"] == "application/json"
    storage.delete(f"{folder}/charts.json")


def test_download_links_point_to_the_public_address():
    storage = build_storage(
        s3_settings(
            s3_public_url="https://s3.example.org",
            s3_bucket="scenario-manager",
            s3_link_expire_seconds=60,
        )
    )

    url = storage.download_url("results/1/charts.json")

    assert url.startswith(
        "https://s3.example.org/scenario-manager/results/1/charts.json?"
    )
    assert "X-Amz-Expires=60" in url


def test_local_storage_keeps_files_in_its_folder(tmp_path):
    storage = build_storage(Settings(storage_backend="local", storage_dir=tmp_path))

    storage.save("a.json", io.BytesIO(b"{}"))

    assert (tmp_path / "a.json").read_bytes() == b"{}"


def test_s3_storage_needs_an_address_and_a_key():
    with pytest.raises(ValidationError) as error:
        Settings(
            storage_backend="s3",
            s3_endpoint_url=None,
            s3_access_key_id="",
            s3_secret_access_key="",
        )

    assert "S3_ENDPOINT_URL, S3_ACCESS_KEY_ID, S3_SECRET_ACCESS_KEY" in str(error.value)
