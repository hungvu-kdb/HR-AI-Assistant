import uuid
from datetime import datetime

from sqlalchemy import Column, String, Integer, Float, ForeignKey, DateTime, JSON
from sqlalchemy.orm import relationship

from .database import Base


def gen_uuid() -> str:
    return str(uuid.uuid4())


class EmployeeType(Base):
    __tablename__ = "employee_types"

    id = Column(String, primary_key=True, default=gen_uuid)
    name = Column(String, unique=True, nullable=False, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    criteria = relationship(
        "ScoringCriterion",
        back_populates="employee_type",
        cascade="all, delete-orphan",
    )


class ScoringCriterion(Base):
    __tablename__ = "scoring_criteria"

    id = Column(String, primary_key=True, default=gen_uuid)
    employee_type_id = Column(String, ForeignKey("employee_types.id"), nullable=False)
    criteria_text = Column(String, nullable=False)
    score = Column(Integer, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    employee_type = relationship("EmployeeType", back_populates="criteria")


class Candidate(Base):
    __tablename__ = "candidates"

    id = Column(String, primary_key=True, default=gen_uuid)
    file_name = Column(String, nullable=False)
    file_path = Column(String, nullable=False)
    language = Column(String, default="vi")
    parsed_data = Column(JSON, default=dict)
    uploaded_at = Column(DateTime, default=datetime.utcnow)

    score_results = relationship(
        "ScoreResult", back_populates="candidate", cascade="all, delete-orphan"
    )


class LLMConnection(Base):
    """A reusable, named LLM configuration. Exactly one row is is_active=True."""

    __tablename__ = "llm_connections"

    id = Column(String, primary_key=True, default=gen_uuid)
    name = Column(String, nullable=False)
    provider = Column(String, default="anthropic")  # "anthropic" | "openai" | "none"
    api_key = Column(String, default="")
    model = Column(String, default="")
    base_url = Column(String, default="")  # optional, for OpenAI-compatible endpoints
    extraction_prompt = Column(String, default="")
    scoring_prompt = Column(String, default="")
    confidence_threshold = Column(Float, default=0.6)  # 0.0 - 1.0
    is_active = Column(Integer, default=0)  # 0/1 — exactly one active
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ScoreResult(Base):
    __tablename__ = "score_results"

    id = Column(String, primary_key=True, default=gen_uuid)
    candidate_id = Column(String, ForeignKey("candidates.id"), nullable=False)
    jd_id = Column(String, nullable=False)
    jd_title = Column(String, nullable=True)
    employee_type_id = Column(String, ForeignKey("employee_types.id"), nullable=False)
    total_score = Column(Integer, default=0)
    criteria_breakdown = Column(JSON, default=list)
    generated_at = Column(DateTime, default=datetime.utcnow)

    candidate = relationship("Candidate", back_populates="score_results")
