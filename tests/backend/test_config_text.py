"""Writing the generated configs."""

import math

import pytest
import yaml  # type: ignore[import-untyped]  # no types-PyYAML in dev deps

from app.config_generation.text import NumberOutOfRangeError, to_yaml


@pytest.mark.parametrize(
    "value",
    [1e-7, 1e21, "a: b", "true", "0x1f", "a\u2028b", "a\x7f", "a\x85", "Привет"],
)
def test_values_read_back_unchanged(value):
    assert yaml.safe_load(to_yaml({"key": value}))["key"] == value


def test_tuples_are_written_as_lists():
    assert yaml.safe_load(to_yaml({"key": (1, 2)}))["key"] == [1, 2]


@pytest.mark.parametrize("value", [math.inf, math.nan])
def test_numbers_without_a_finite_value_are_refused(value):
    with pytest.raises(NumberOutOfRangeError):
        to_yaml({"key": value})


def test_a_repeated_list_is_written_out_again():
    shared = [1, 2]

    assert "&" not in to_yaml({"a": shared, "b": shared})
