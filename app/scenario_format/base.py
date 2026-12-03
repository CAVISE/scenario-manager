import re
from typing import Annotated, ClassVar, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

ColorChannel = Annotated[int, Field(ge=0, le=255)]
Rgb = tuple[ColorChannel, ColorChannel, ColorChannel]
Port = Annotated[int, Field(ge=1, le=65535)]
SafeInt = Annotated[int, Field(ge=-(2**53), le=2**53)]
"""An int a JavaScript number (and a double) holds exactly."""
V2xProtocol = Literal["ITS-G5", "C-V2X", "DSRC"]


class StrictModel(BaseModel):
    """Immutable part of a scenario; unknown keys and non-finite numbers are rejected."""

    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    legacy_keys: ClassVar[frozenset[str]] = frozenset()
    """Keys old releases wrote that a before-validator still converts."""


_NOT_SINGLE_LINE = re.compile("[\x00-\x1f\x7f-\x9f\ud800-\udfff\ufffe\uffff]")


def _single_line(value: str) -> str:
    # Control characters, DEL, lone surrogates and non-characters: config
    # file readers refuse them, and Python cannot encode a lone surrogate.
    if _NOT_SINGLE_LINE.search(value):
        raise ValueError("must not contain line breaks or control characters")
    return value


SingleLine = Annotated[str, AfterValidator(_single_line)]
"""A string that ends up inside a generated file."""
