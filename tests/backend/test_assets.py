import obstore
import pytest

from app.storage import upload_assets


def _stored(store):
    return {
        item["path"]: bytes(obstore.get(store, item["path"]).bytes())
        for item in obstore.list(store, "assets/").collect()
    }


def test_the_catalog_replaces_what_storage_holds(tmp_path, store):
    (tmp_path / "maps").mkdir()
    (tmp_path / "models").mkdir()
    (tmp_path / "maps" / "Town01.xodr").write_text("<OpenDRIVE/>")
    (tmp_path / "models" / "Car.obj").write_text("v 0 0 0")
    obstore.put(store, "assets/maps/Town01.xodr", b"old")
    obstore.put(store, "assets/maps/Removed.xodr", b"old")

    upload_assets(store, tmp_path)

    assert _stored(store) == {
        "assets/maps/Town01.xodr": b"<OpenDRIVE/>",
        "assets/models/Car.obj": b"v 0 0 0",
    }


def test_a_missing_catalog_leaves_storage_alone(tmp_path, store):
    obstore.put(store, "assets/maps/Town01.xodr", b"<OpenDRIVE/>")

    with pytest.raises(FileNotFoundError):
        upload_assets(store, tmp_path)

    assert list(_stored(store)) == ["assets/maps/Town01.xodr"]


def test_assets_are_served_with_an_etag(scenario_client, store):
    obstore.put(store, "assets/maps/Town01.xodr", b"<OpenDRIVE/>")

    response = scenario_client.get("/api/assets/maps/Town01.xodr")
    cached = scenario_client.get(
        "/api/assets/maps/Town01.xodr",
        headers={"If-None-Match": response.headers["etag"]},
    )

    assert response.content == b"<OpenDRIVE/>"
    assert response.headers["content-length"] == "12"
    assert cached.status_code == 304


@pytest.mark.parametrize("path", ["maps/None.xodr", "maps/%2E%2E/%2E%2E/.env"])
def test_missing_or_escaping_assets_are_not_found(scenario_client, path):
    assert scenario_client.get(f"/api/assets/{path}").status_code == 404
