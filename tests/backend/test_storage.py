import io
import os
import urllib.request

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.storage import LocalStorage, build_storage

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


@pytest.fixture(params=["local", pytest.param("s3", marks=needs_s3)])
def storage(request, tmp_path):
    if request.param == "local":
        return LocalStorage(tmp_path)
    return build_storage(s3_settings())


def test_file_uploaded_in_parts_reads_back(storage):
    data = os.urandom(9 * 1024 * 1024)
    storage.save("tests/map.xodr", io.BytesIO(data))

    with storage.open("tests/map.xodr") as file:
        assert file.read() == data
    storage.delete("tests/map.xodr")


def test_deleting_twice_leaves_no_file(storage):
    storage.save("tests/charts.json", io.BytesIO(b"{}"))

    storage.delete("tests/charts.json")
    storage.delete("tests/charts.json")

    with pytest.raises(FileNotFoundError):
        storage.open("tests/charts.json")


@pytest.mark.parametrize("key", ["", "/a", "a/", "a//b", "../a", "a/./b", "a\\b"])
def test_keys_are_relative_paths(storage, key):
    with pytest.raises(ValueError):
        storage.save(key, io.BytesIO())
    with pytest.raises(ValueError):
        storage.open(key)
    with pytest.raises(ValueError):
        storage.delete(key)
    with pytest.raises(ValueError):
        storage.download_url(key)


def test_local_storage_keeps_files_in_its_folder(tmp_path):
    storage = build_storage(Settings(storage_backend="local", storage_dir=tmp_path))

    storage.save("a.json", io.BytesIO(b"{}"))

    assert (tmp_path / "a.json").read_bytes() == b"{}"
    assert storage.download_url("a.json") is None


@needs_s3
def test_download_link_opens_without_credentials():
    storage = build_storage(s3_settings())
    storage.save("tests/link.json", io.BytesIO(b'{"ok": true}'))

    with urllib.request.urlopen(storage.download_url("tests/link.json")) as link:
        assert link.read() == b'{"ok": true}'
        assert link.headers["Content-Type"] == "application/json"
    storage.delete("tests/link.json")


def test_download_links_point_to_the_public_address():
    storage = build_storage(
        s3_settings(
            s3_endpoint_url="http://garage:3900",
            s3_public_url="https://s3.example.org",
            s3_access_key_id="test-key",
            s3_secret_access_key="test-secret",
        )
    )

    url = storage.download_url("a.json")

    assert url.startswith("https://s3.example.org/scenario-manager/a.json?")


def test_s3_storage_needs_an_address_and_a_key():
    with pytest.raises(ValidationError, match="STORAGE_BACKEND=s3 needs"):
        Settings(
            storage_backend="s3",
            s3_endpoint_url=None,
            s3_access_key_id="",
            s3_secret_access_key="",
        )
