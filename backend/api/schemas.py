from datetime import datetime
from typing import Any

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
    api_key: str | None = None  # Returned only on creation

    model_config = ConfigDict(from_attributes=True)


# Project schemas
class ProjectCreate(BaseModel):
    name: str = Field(..., max_length=100)
    description: str | None = None
    repository_url: str | None = None
    plan_md: str | None = None


class ProjectUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    repository_url: str | None = None
    plan_md: str | None = None


class ProjectResponse(BaseModel):
    id: int
    name: str
    description: str | None = None
    repository_url: str | None = None
    plan_md: str | None = None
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
    language: str | None = None
    file_path: str | None = None
    project_id: int | None = None
    options: dict[str, Any] | None = None


# Where a finding came from. The three tiers must stay distinguishable:
# deterministic (AST-verified), heuristic (pattern/rule based), ai
# (model-generated, unverified), demo (canned text, no analysis performed).
FindingSource = str  # "deterministic" | "heuristic" | "ai" | "demo"


class Issue(BaseModel):
    id: str
    type: str
    severity: str  # critical, high, medium, low, info, nit, preexisting, important
    line: int
    message: str
    suggestion: str | None = None
    confidence: float | None = 0.5
    quick_fix: str | None = None
    cwe: str | None = None
    reference_url: str | None = None
    source: FindingSource = "heuristic"
    rule_id: str | None = None
    end_line: int | None = None
    evidence: str | None = None
    # Dataflow-lite verdict for verifiable security findings (see
    # backend/analyzer/detectors/verification.py). Absent when no verifier
    # exists for the rule — never fabricated.
    verification: dict[str, Any] | None = None
    # Repeat/new annotation vs this user's earlier scans of the same file.
    history: dict[str, Any] | None = None


class Metrics(BaseModel):
    lines_of_code: int
    complexity: float | None = None
    cyclomatic_complexity: float | None = None
    maintainability_index: float | None = None
    duplication_percentage: float | None = None
    cognitive_complexity: float | None = None


class AutoFix(BaseModel):
    file_path: str
    diff: str


class AnalysisResponse(BaseModel):
    analysis_id: int
    status: str
    language: str
    file_path: str
    issues: list[Issue]
    metrics: Metrics
    suggestions_count: int
    analyzed_at: datetime
    processing_time: float | None = None
    auto_fixes: list[AutoFix] | None = None
    # Repeat findings removed because options.suppress_repeats was set.
    suppressed_repeats: int = 0
    # Which LLM configuration produced AI findings: the user's own saved
    # provider ("user"), the server environment ("environment"), or none
    # ("demo"). Never carries key material.
    llm_source: str | None = None

    model_config = ConfigDict(from_attributes=True)


class DiffReviewRequest(BaseModel):
    diff: str
    context_lines: int | None = 3
    base_sha: str | None = None
    head_sha: str | None = None


# Feedback schemas
class FeedbackCreate(BaseModel):
    analysis_id: int
    rule_id: str
    feedback_type: str  # ACCEPT, REJECT, BETTER_FIX, IGNORE
    suggested_fix: str | None = None


# Research schemas
class HypothesizeFixRequest(BaseModel):
    problem_statement: str
    context_code: str | None = ""


class HypothesizeFixResponse(BaseModel):
    hypothesis: str
    confidence: float
    suggested_steps: list[str]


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


# Repository intelligence schemas
class RepoFile(BaseModel):
    path: str = Field(..., min_length=1, max_length=300)
    content: str = Field(..., max_length=400_000)


class RepoAnalyzeRequest(BaseModel):
    files: list[RepoFile] = Field(..., min_length=1, max_length=60)
    changed_paths: list[str] = Field(default_factory=list, max_length=200)
    forbidden_layers: list[tuple[str, str]] = Field(default_factory=list, max_length=20)


class RepoAnalyzeResponse(BaseModel):
    summary: dict[str, Any]
    impact: dict[str, Any]
    architecture: list[dict[str, Any]]
    debt: dict[str, Any]
    unresolvedImports: dict[str, list[str]]


# Change-intelligence schemas (Slice B/C/D endpoints return dict payloads
# composed by the repo_intel services; request shapes stay strictly bounded).
class RepoDiffReviewRequest(BaseModel):
    diff: str = Field(..., min_length=1, max_length=1_000_000)
    files: list[RepoFile] = Field(default_factory=list, max_length=60)
    forbidden_layers: list[tuple[str, str]] = Field(default_factory=list, max_length=20)


class RepoExploreRequest(BaseModel):
    files: list[RepoFile] = Field(..., min_length=1, max_length=60)
    query: str | None = Field(default=None, max_length=200)
    path: str | None = Field(default=None, max_length=300)
    limit: int = Field(default=20, ge=1, le=100)


class TestSuggestionsRequest(BaseModel):
    files: list[RepoFile] = Field(..., min_length=1, max_length=60)
    path: str = Field(..., min_length=1, max_length=300)


class GateThresholds(BaseModel):
    max_risk_score: int | None = Field(default=None, ge=0, le=100)
    max_cycles: int | None = Field(default=None, ge=0)
    max_average_debt: float | None = Field(default=None, ge=0)
    max_high_architecture_findings: int | None = Field(default=None, ge=0)
    fail_on_critical_findings: bool = True
    fail_on_high_findings: bool = False


class GateEvaluateRequest(BaseModel):
    files: list[RepoFile] = Field(..., min_length=1, max_length=60)
    changed_paths: list[str] = Field(default_factory=list, max_length=200)
    diff: str | None = Field(default=None, max_length=1_000_000)
    thresholds: GateThresholds | None = None


class CrossfileVerifyRequest(BaseModel):
    files: list[RepoFile] = Field(..., min_length=1, max_length=60)
    path: str = Field(..., min_length=1, max_length=300)


class GitHistoryRequest(BaseModel):
    # Pasted `git log --numstat` machine-format text (see git_history.py).
    # Text only: no archives are accepted or extracted anywhere in this API.
    log: str = Field(..., min_length=1, max_length=1_000_000)
    files: list[RepoFile] = Field(default_factory=list, max_length=60)


class RepoFilesRequest(BaseModel):
    files: list[RepoFile] = Field(..., min_length=1, max_length=60)


class ApiSurfaceRequest(BaseModel):
    path: str = Field(..., min_length=1, max_length=300)
    before: str = Field(..., max_length=400_000)
    after: str = Field(..., max_length=400_000)
    files: list[RepoFile] = Field(default_factory=list, max_length=60)


class ReviewerSuggestionsRequest(BaseModel):
    log: str = Field(..., min_length=1, max_length=1_000_000)
    changed_paths: list[str] = Field(default_factory=list, max_length=200)
    files: list[RepoFile] = Field(default_factory=list, max_length=60)


class ManifestRequest(BaseModel):
    filename: str = Field(..., min_length=1, max_length=300)
    content: str = Field(..., min_length=1, max_length=100_000)


class ChangelogRequest(BaseModel):
    diff: str = Field(..., max_length=1_000_000)


class LlmConfigCreate(BaseModel):
    label: str | None = Field(default=None, max_length=100)
    provider: str = Field(..., min_length=1, max_length=30)
    base_url: str | None = Field(default=None, max_length=500)
    model: str | None = Field(default=None, max_length=200)
    api_key: str | None = Field(default=None, max_length=500)
    make_default: bool = False


class LlmConfigUpdate(BaseModel):
    label: str | None = Field(default=None, max_length=100)
    provider: str | None = Field(default=None, max_length=30)
    base_url: str | None = Field(default=None, max_length=500)
    model: str | None = Field(default=None, max_length=200)
    # None/"" = keep the stored key. clear_api_key removes it explicitly.
    api_key: str | None = Field(default=None, max_length=500)
    clear_api_key: bool = False
    make_default: bool = False


class LlmTestRequest(BaseModel):
    provider: str = Field(..., min_length=1, max_length=30)
    base_url: str | None = Field(default=None, max_length=500)
    model: str | None = Field(default=None, max_length=200)
    api_key: str | None = Field(default=None, max_length=500)
    config_id: int | None = None


class RepoSnapshotCreate(BaseModel):
    files: list[RepoFile] = Field(..., min_length=1, max_length=60)
    changed_paths: list[str] = Field(default_factory=list, max_length=200)
    label: str | None = Field(default=None, max_length=120)
    project_id: int | None = None
