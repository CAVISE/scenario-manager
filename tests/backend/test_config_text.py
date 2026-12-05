"""Formatting helpers shared by the config generators."""

import pytest
import yaml  # type: ignore[import-untyped]  # no types-PyYAML in dev deps

from app.config_generation.text import yaml_scalar


@pytest.mark.parametrize(
    "value",
    [1e-7, 1e21, "a: b", "true", "line   separator", "paragraph   separator"],
)
def test_yaml_scalar_reads_back_as_the_same_value(value):
    assert yaml.safe_load(f"key: {yaml_scalar(value)}")["key"] == value
