import re
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

MAX_SAFE_INT = 2**53

ColorChannel = Annotated[int, Field(ge=0, le=255)]
Rgb = tuple[ColorChannel, ColorChannel, ColorChannel]
Port = Annotated[int, Field(ge=1, le=65535)]
SafeInt = Annotated[int, Field(ge=-MAX_SAFE_INT, le=MAX_SAFE_INT)]
"""An int a JavaScript number (and a double) holds exactly."""
MaxTicks = Annotated[int, Field(ge=1, le=10000)]
V2xProtocol = Literal["ITS-G5", "C-V2X", "DSRC"]


class StrictModel(BaseModel):
    """Immutable part of a scenario; unknown keys are ignored and non-finite
    numbers rejected."""

    model_config = ConfigDict(
        extra="ignore", frozen=True, allow_inf_nan=False, validate_default=True
    )


class EditorMapOffsets(StrictModel):
    """libOpenDRIVE's x_offs/y_offs of the editor map (editor = OpenDRIVE - offset)."""

    x: float
    y: float


_NOT_SINGLE_LINE = re.compile(
    "[\x00-\x1f\x7f-\x9f\u2028\u2029\ud800-\udfff\ufffe\uffff]"
)


def _single_line(value: str) -> str:
    # Control characters, DEL, line and paragraph separators, lone surrogates
    # and non-characters: config readers refuse or split on them, and Python
    # cannot encode a lone surrogate.
    if _NOT_SINGLE_LINE.search(value):
        raise ValueError("must not contain line breaks or control characters")
    return value


SingleLine = Annotated[str, AfterValidator(_single_line)]
"""A string that ends up inside a generated file."""
