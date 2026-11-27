from typing import Literal

from pydantic import BaseModel, Field

Pattern = Literal["straight", "curve"]
Cohort = Literal["reference", "exercise"]
Label = Literal["normal", "unchecked", "transition"]


class FeltInput(BaseModel):
    code: str = Field(pattern=r"^[A-Z][A-Z0-9-]{1,23}$")
    lesson: str = Field(min_length=2, max_length=70)
    pattern: Pattern
    cohort: Cohort = "exercise"
    nominal_mm: float = Field(ge=1, le=20)


class StitchInput(BaseModel):
    ordinal: int = Field(ge=1, le=100)
    pitch_mm: float = Field(gt=0, le=35)
    offset_mm: float = Field(ge=-20, le=20)
    tension_n: float = Field(gt=0, le=10)
    label: Label


class PracticeInput(BaseModel):
    felt_code: str = Field(max_length=24)
    ordinal: int = Field(ge=1, le=100)
    assignment: str = Field(min_length=4, max_length=100)


class VerificationInput(BaseModel):
    followup_felt: str = Field(max_length=24)
    followup_ordinal: int = Field(ge=1, le=100)


def vector(stitch, nominal):
    return [(stitch["pitch_mm"] - nominal) / nominal, stitch["offset_mm"] / nominal, stitch["tension_n"]]
