import pytest

from app.maps.opendrive import OpenDriveError, editor_map_offsets


def _map(*geometries: str, prefix: str = "") -> str:
    body = "".join(f"<geometry {attrs}/>" for attrs in geometries)
    return f"{prefix}<OpenDRIVE><road><planView>{body}</planView></road></OpenDRIVE>"


def test_offsets_are_the_mean_of_the_geometry_starts():
    offsets = editor_map_offsets(_map('x="10" y="-4"', 'x="20" y="-8"', 'y="3"'))

    assert (offsets.x, offsets.y) == (10, -3)


def test_namespaced_geometry_counts():
    text = (
        '<OpenDRIVE xmlns="urn:x"><road><planView>'
        '<geometry x="2" y="4"/></planView></road></OpenDRIVE>'
    )

    assert editor_map_offsets(text).x == 2


@pytest.mark.parametrize(
    "text",
    [
        # A DOCTYPE after a long comment is still refused.
        _map(
            'x="&a;"', prefix="<!--" + "x" * 5000 + '--><!DOCTYPE d [<!ENTITY a "1">]>'
        ),
        _map('x="nan" y="0"'),
        _map('x="1e308" y="0"', 'x="-1e308" y="0"', 'x="1e308" y="0"'),
        "<OpenDRIVE>",
    ],
    ids=["late-doctype", "nan", "overflow", "broken"],
)
def test_unreadable_maps_are_refused(text):
    with pytest.raises(OpenDriveError):
        editor_map_offsets(text)
