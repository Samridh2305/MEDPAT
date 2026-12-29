from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    computed_field,
    model_validator,
)

from extraction.reference_range import RangeStatus, range_status
from extraction.schema import LabValue


Email = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_lower=True,
        max_length=254,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    ),
]


class SignInRequest(BaseModel):
    email: Email
    password: str = Field(..., max_length=128)


class RegisterRequest(SignInRequest):
    password: str = Field(..., min_length=8, max_length=128)


class UserResponse(BaseModel):
    email: str


class LabValueResponse(LabValue):
    model_config = ConfigDict(from_attributes=True)

    # Worked out from the printed range each time, not stored
    @computed_field
    @property
    def range_status(self) -> RangeStatus | None:
        return range_status(self.value, self.unit, self.reference_range)


class UploadReportResponse(BaseModel):
    report_id: str
    filename: str
    extracted_values: list[LabValueResponse] = []
    # Set when the report was saved but its lab values could not be read
    extraction_error: str | None = None

class ReportSummary(BaseModel):
    report_id: str
    filename: str
    created_at: datetime


class AskQuestionRequest(BaseModel):
    report_id: str = Field(..., examples=["6f9b0db9-d7f2-45f1-9f2b-4a18d29f8d12"])
    question: str = Field(
        ...,
        examples=[
            "Explain this report in simple words and highlight values I should ask my doctor about."
        ],
    )


class AskQuestionResponse(BaseModel):
    report_id: str
    question: str
    answer: str
    sources: list[str]

class LabResultResponse(BaseModel):
    raw_name: str
    normalized_name: str | None
    value: float | None
    unit: str | None
    reference_range: str | None
    low_ref: float | None
    high_ref: float | None
    confidence: float

    class Config:
        from_attributes = True

class PredictionRequest(BaseModel):
    # The models were trained on adults aged 20 and over
    age: int = Field(..., ge=20, le=120)
    sex: Literal["male", "female"]
    systolic_bp: float | None = Field(None, ge=60, le=260)
    diastolic_bp: float | None = Field(None, ge=30, le=160)

    @model_validator(mode="after")
    def check_blood_pressure(self):
        if (self.systolic_bp is None) != (self.diastolic_bp is None):
            raise ValueError("Enter both blood pressure numbers, or neither.")
        if self.systolic_bp is not None and self.systolic_bp <= self.diastolic_bp:
            raise ValueError("The first blood pressure number must be the higher one.")
        return self


class KidneyFunction(BaseModel):
    # None when the report has no creatinine
    egfr: int | None
    egfr_category: str | None
    urine_albumin_creatinine_ratio: float | None
    outside_range: bool
    summary: str


class DiseasePredictionResponse(
    BaseModel
):
    # None means the report lacks the labs needed
    diabetes_risk: float | None
    hypertension_risk: float
    kidney: KidneyFunction | None
    # Results left out because the unit or value was not recognised
    unusable_labs: list[str] = []

@dataclass
class RAGResponse:
    answer: str
    sources: list[str]


@dataclass
class KnowledgeChunk:
    text: str
    source: str


@dataclass
class RetrievedChunk:
    text: str
    score: float
    source: str


@dataclass
class MedicalEntity:
    name: str