from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field


# Auth & User schemas
class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    id: int
    email: EmailStr
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class TokenPayload(BaseModel):
    sub: str  # Email
    exp: float


class PasswordChange(BaseModel):
    old_password: str
    new_password: str = Field(..., min_length=8)


# API Key schemas
class ApiKeyCreate(BaseModel):
    name: str = Field(..., max_length=100)


class ApiKeyResponse(BaseModel):
    id: int
    name: str
    created_at: datetime
    api_key: Optional[str] = None  # Returned only on creation

    model_config = ConfigDict(from_attributes=True)


# Project schemas
class ProjectCreate(BaseModel):
    name: str = Field(..., max_length=100)
    description: Optional[str] = None
    repository_url: Optional[str] = None
    plan_md: Optional[str] = None


class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    repository_url: Optional[str] = None
    plan_md: Optional[str] = None


class ProjectResponse(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    repository_url: Optional[str] = None
    plan_md: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# Custom Rule schemas
class CustomRuleCreate(BaseModel):
    name: str
    definition_yaml: str


class CustomRuleResponse(BaseModel):
    id: int
    name: str
    definition_yaml: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# Analysis schemas
class AnalysisRequest(BaseModel):
    code: str
    language: Optional[str] = None
    file_path: Optional[str] = None
    project_id: Optional[int] = None
    options: Optional[Dict[str, Any]] = None


class Issue(BaseModel):
    id: str
    type: str
    severity: str  # critical, high, medium, low, info, nit, preexisting, important
    line: int
    message: str
    suggestion: Optional[str] = None
    confidence: Optional[float] = 0.5
    quick_fix: Optional[str] = None
    cwe: Optional[str] = None
    reference_url: Optional[str] = None


class Metrics(BaseModel):
    lines_of_code: int
    complexity: Optional[float] = None
    maintainability_index: Optional[float] = None
    duplication_percentage: Optional[float] = None
    cognitive_complexity: Optional[float] = None


class AutoFix(BaseModel):
    file_path: str
    diff: str


class AnalysisResponse(BaseModel):
    analysis_id: int
    status: str
    language: str
    file_path: str
    issues: List[Issue]
    metrics: Metrics
    suggestions_count: int
    analyzed_at: datetime
    processing_time: Optional[float] = None
    auto_fixes: Optional[List[AutoFix]] = None

    model_config = ConfigDict(from_attributes=True)


class DiffReviewRequest(BaseModel):
    diff: str
    context_lines: Optional[int] = 3
    base_sha: Optional[str] = None
    head_sha: Optional[str] = None


# Feedback schemas
class FeedbackCreate(BaseModel):
    analysis_id: int
    rule_id: str
    feedback_type: str  # ACCEPT, REJECT, BETTER_FIX, IGNORE
    suggested_fix: Optional[str] = None


# Research schemas
class HypothesizeFixRequest(BaseModel):
    problem_statement: str
    context_code: Optional[str] = ""


class HypothesizeFixResponse(BaseModel):
    hypothesis: str
    confidence: float
    suggested_steps: List[str]


class ThresholdSweepResponse(BaseModel):
    threshold: float
    precision: float
    recall: float
    f1: float


class HeatmapFile(BaseModel):
    file_path: str
    debt_score: int


class PatternLearnerRule(BaseModel):
    rule_id: str
    acceptance_rate: float
    total_reviews: int
    status: str  # ACTIVE, DEMOTED, IGNORED
