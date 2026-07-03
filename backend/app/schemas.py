from datetime import datetime
from typing import Optional, List, Dict, Any

from pydantic import BaseModel, Field, field_validator


class EmployeeTypeCreate(BaseModel):
    name: str = Field(min_length=1)

    @field_validator("name")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("name must not be empty")
        return v.strip()


class EmployeeTypeOut(BaseModel):
    id: str
    name: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ScoringCriterionBase(BaseModel):
    criteria_text: str = Field(min_length=1)
    score: int = Field(gt=0)

    @field_validator("criteria_text")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("criteria_text must not be empty")
        return v.strip()


class ScoringCriterionCreate(ScoringCriterionBase):
    employee_type_id: str


class ScoringCriterionUpdate(BaseModel):
    criteria_text: Optional[str] = None
    score: Optional[int] = Field(default=None, gt=0)


class ScoringCriterionOut(ScoringCriterionBase):
    id: str
    employee_type_id: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class CriterionCreateResponse(BaseModel):
    criterion: ScoringCriterionOut
    warning: Optional[str] = None


class EmployeeTypeWithCriteria(EmployeeTypeOut):
    criteria: List[ScoringCriterionOut] = []


class JDOut(BaseModel):
    id: str
    title: str
    raw_content: str
    employee_type_id: Optional[str] = None
    employee_type_name: Optional[str] = None


class CandidateOut(BaseModel):
    id: str
    file_name: str
    parsed_data: Dict[str, Any]
    uploaded_at: datetime

    class Config:
        from_attributes = True


class ScoringRunRequest(BaseModel):
    candidate_ids: List[str]
    jd_id: str
    employee_type_id: str
    confidence_threshold: Optional[float] = None


class CriterionBreakdown(BaseModel):
    criterion_id: str
    criteria_text: str
    matched: bool
    confidence: float
    score_awarded: int
    evidence: str


class ConnectionOut(BaseModel):
    id: str
    name: str
    provider: str
    model: str
    base_url: str
    extraction_prompt: str
    scoring_prompt: str
    confidence_threshold: float
    api_key_set: bool  # never expose the key itself; just whether one is stored
    is_active: bool
    llm_enabled: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ConnectionCreate(BaseModel):
    name: str = Field(min_length=1)
    provider: str = "none"
    api_key: Optional[str] = None
    model: Optional[str] = None
    base_url: Optional[str] = None
    extraction_prompt: Optional[str] = None
    scoring_prompt: Optional[str] = None
    confidence_threshold: Optional[float] = Field(default=None, ge=0, le=1)

    @field_validator("name")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("name must not be empty")
        return v.strip()


class ConnectionUpdate(BaseModel):
    name: Optional[str] = None
    provider: Optional[str] = None
    api_key: Optional[str] = None  # send "" to clear, omit to leave unchanged
    model: Optional[str] = None
    base_url: Optional[str] = None
    extraction_prompt: Optional[str] = None
    scoring_prompt: Optional[str] = None
    confidence_threshold: Optional[float] = Field(default=None, ge=0, le=1)


class SettingsTestResult(BaseModel):
    ok: bool
    message: str


class OllamaModelsResult(BaseModel):
    ok: bool
    models: List[str] = []
    message: str = ""


class ScoreResultOut(BaseModel):
    id: str
    candidate_id: str
    candidate_name: str
    jd_id: str
    jd_title: Optional[str] = None
    employee_type_id: str
    total_score: int
    criteria_breakdown: List[CriterionBreakdown]
    generated_at: datetime

    class Config:
        from_attributes = True
