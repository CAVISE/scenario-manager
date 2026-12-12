"""Writing the generated configs."""

import yaml  # type: ignore[import-untyped]  # no types-PyYAML in dev deps

from app.config_generation.text import to_yaml


def test_a_next_line_character_reads_back_unchanged():
    assert yaml.safe_load(to_yaml({"key": "a\x85b"}))["key"] == "a\x85b"


def test_tuples_are_written_as_lists():
    assert yaml.safe_load(to_yaml({"key": (1, 2)}))["key"] == [1, 2]


def test_a_repeated_list_is_written_out_again():
    shared = [1, 2]

    assert "&" not in to_yaml({"a": shared, "b": shared})
