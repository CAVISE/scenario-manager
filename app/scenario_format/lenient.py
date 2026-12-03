"""Validation helpers for data the user cannot easily fix.

Browser drafts carry keys an old release wrote, and stored scenarios may hold
values a newer release rejects. Saving must not fail on the first, and reading
must not fail on either.
"""

import types
import typing
from collections.abc import Mapping
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from app.scenario_format.base import StrictModel

ModelT = TypeVar("ModelT", bound=BaseModel)
# Each pass removes every reported error (deepest first), so a few passes
# suffice; the cap only guards against a loop.
_MAX_REPAIRS = 50


def strip_unknown_keys(
    model: type[StrictModel], data: Any, path: str = ""
) -> tuple[Any, list[str]]:
    """Drop keys the model does not declare, recursively; return the dropped paths."""
    if not isinstance(data, Mapping):
        return data, []
    known = set(model.model_fields) | model.legacy_keys
    cleaned: dict[str, Any] = {}
    dropped: list[str] = []
    for key, value in data.items():
        where = f"{path}.{key}" if path else str(key)
        if key not in known:
            dropped.append(where)
            continue
        field = model.model_fields.get(key)
        annotation = field.annotation if field else None
        item_annotation = _list_item(annotation)
        if isinstance(value, list) and item_annotation is not None:
            items = [
                _strip_value(item_annotation, item, f"{where}[{i}]")
                for i, item in enumerate(value)
            ]
            cleaned[key] = [item for item, _ in items]
            dropped += [entry for _, removed in items for entry in removed]
        else:
            cleaned[key], removed = _strip_value(annotation, value, where)
            dropped += removed
    return cleaned, dropped


def _strip_value(annotation: Any, value: Any, path: str) -> tuple[Any, list[str]]:
    nested = _model_for(annotation, value)
    return strip_unknown_keys(nested, value, path) if nested else (value, [])


def validate_leniently(model: type[ModelT], data: Any) -> ModelT | None:
    """Validate, dropping each invalid value so its default applies.

    Returns None when a required value is missing or invalid.
    """
    data = _mutable_copy(data)
    for _ in range(_MAX_REPAIRS):
        try:
            return model.model_validate(data)
        except ValidationError as exc:
            paths = [_existing_path(data, error["loc"]) for error in exc.errors()]
            if not all(paths):
                return None
            # Deepest and highest list indexes first, so no index shifts.
            for path in sorted(set(paths), reverse=True):
                _delete(data, path)
    return None


def _list_item(annotation: Any) -> Any:
    """X for `list[X]` or `list[X] | None`, else None."""
    if typing.get_origin(annotation) in (typing.Union, types.UnionType):
        options = [arg for arg in typing.get_args(annotation) if arg is not type(None)]
        return _list_item(options[0]) if len(options) == 1 else None
    if typing.get_origin(annotation) is list:
        return typing.get_args(annotation)[0]
    return None


def _model_for(annotation: Any, value: Any) -> type[StrictModel] | None:
    """The model `value` is validated against under `annotation`, if any:
    unwraps Optional and Annotated, and picks a union member by its tag."""
    origin = typing.get_origin(annotation)
    if origin is typing.Annotated:
        return _model_for(typing.get_args(annotation)[0], value)
    if origin in (typing.Union, types.UnionType):
        models = [
            model
            for arg in typing.get_args(annotation)
            if (model := _model_for(arg, value)) is not None
        ]
        if len(models) <= 1:
            return models[0] if models else None
        return next((model for model in models if _tag_matches(model, value)), None)
    if isinstance(annotation, type) and issubclass(annotation, StrictModel):
        return annotation
    return None


def _tag_matches(model: type[StrictModel], value: Any) -> bool:
    """Whether a Literal field of `model` (the union tag) equals the value's."""
    if not isinstance(value, Mapping):
        return False
    return any(
        typing.get_origin(field.annotation) is typing.Literal
        and value.get(name) in typing.get_args(field.annotation)
        for name, field in model.model_fields.items()
    )


def _mutable_copy(data: Any) -> Any:
    if isinstance(data, Mapping):
        return {key: _mutable_copy(value) for key, value in data.items()}
    if isinstance(data, (list, tuple)):
        return [_mutable_copy(item) for item in data]
    return data


def _existing_path(data: Any, loc: tuple[Any, ...]) -> tuple[Any, ...]:
    """The part of `loc` that exists in `data`; empty when nothing does
    (a missing required value, or data that is not a mapping at all)."""
    path: list[Any] = []
    current = data
    for part in loc:
        if (isinstance(current, dict) and part in current) or (
            isinstance(current, list) and isinstance(part, int) and part < len(current)
        ):
            path.append(part)
            current = current[part]
        # Other parts are union tags or validator names; skip them.
    return tuple(path)


def _delete(data: Any, path: tuple[Any, ...]) -> None:
    parent = data
    for part in path[:-1]:
        parent = parent[part]
    del parent[path[-1]]
