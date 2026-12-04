import hashlib

import pytest

from app.repositories.sumo_network_repository import SumoNetworkRepository
from app.services.sumo_network_service import (
    InvalidSumoNetworkError,
    SumoNetworkService,
)

NET = (
    b'<net><edge id="a"><lane id="a_0" index="0" length="10" shape="0,0 10,0"/>'
    b"</edge></net>"
)


@pytest.fixture
def repository(db_session):
    return SumoNetworkRepository(db_session)


@pytest.fixture
def service(repository):
    return SumoNetworkService(repository)


def test_upload_is_stored_once_by_content_hash(service, repository):
    sha256 = service.upload(NET)

    assert service.upload(NET) == sha256 == hashlib.sha256(NET).hexdigest()
    assert repository.get(sha256) == NET.decode()


@pytest.mark.parametrize(
    "content",
    [
        b"<osm/>",
        b"\xff\xfe",
        b'<!DOCTYPE n [<!ENTITY a "1">]><net/>',
        b'<net><location netOffset="0,0"/></net>',
    ],
    ids=["not-a-net", "not-utf8", "doctype", "no-passenger-lanes"],
)
def test_files_that_are_not_networks_are_refused(service, content):
    with pytest.raises(InvalidSumoNetworkError):
        service.upload(content)
