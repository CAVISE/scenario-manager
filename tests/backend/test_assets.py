import os

import obstore

from app.storage import upload_assets


def _stored(store):
    return {
        item["path"]: bytes(obstore.get(store, item["path"]).bytes())
        for item in obstore.list(store, "assets/").collect()
    }


def test_new_and_changed_files_are_uploaded(tmp_path, store):
    (tmp_path / "maps").mkdir()
    town = tmp_path / "maps" / "Town01.xodr"
    town.write_text("<OpenDRIVE/>")
    (tmp_path / "Car.obj").write_text("v 0 0 0")
    upload_assets(store, tmp_path)

    town.write_text("<OpenDRIVE version='2'/>")
    os.utime(town, (town.stat().st_atime + 60, town.stat().st_mtime + 60))
    obstore.put(store, "assets/Car.obj", b"newer in storage")
    upload_assets(store, tmp_path)

    assert _stored(store) == {
        "assets/Car.obj": b"newer in storage",
        "assets/maps/Town01.xodr": b"<OpenDRIVE version='2'/>",
    }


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


def test_missing_or_escaping_assets_are_not_found(scenario_client):
    assert scenario_client.get("/api/assets/maps/None.xodr").status_code == 404
    assert scenario_client.get("/api/assets/maps/../../.env").status_code == 404
    assert scenario_client.get("/api/assets/maps/%2E%2E/x").status_code == 404
