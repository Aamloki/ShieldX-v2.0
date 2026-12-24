from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=1, max_length=256)


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: str
    idle_timeout_minutes: Optional[int] = None
    user: dict[str, Any]
    permissions: dict[str, bool] = {}


class UserCreateRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    email: str = Field(..., min_length=5, max_length=255)
    name: str = Field(..., min_length=2, max_length=120)
    role: str = Field(..., min_length=3, max_length=32)
    password: str = Field(..., min_length=8, max_length=256)


class UserUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=120)
    email: Optional[str] = Field(None, min_length=5, max_length=255)
    role: Optional[str] = Field(None, min_length=3, max_length=32)
    is_active: Optional[bool] = None
    password: Optional[str] = Field(None, min_length=8, max_length=256)


class PasswordResetRequest(BaseModel):
    identifier: str = Field(..., min_length=3, max_length=255)


class PasswordResetConfirmRequest(BaseModel):
    token: str = Field(..., min_length=16, max_length=256)
    new_password: str = Field(..., min_length=8, max_length=256)


class CaseDecisionRequest(BaseModel):
    status: str = Field(..., min_length=3, max_length=40)
    justification: Optional[str] = Field(None, max_length=2000)
    evidence_refs: list[str] = Field(default_factory=list)


class CasePriorityRequest(BaseModel):
    priority: str = Field(..., min_length=3, max_length=20)
    reason: Optional[str] = Field(None, max_length=500)


class CaseAssignRequest(BaseModel):
    reviewer_user_id: Optional[int] = None
    note: Optional[str] = Field(None, max_length=500)


class CaseNoteRequest(BaseModel):
    note: str = Field(..., min_length=1, max_length=2000)


class CaseFieldsUpdateRequest(BaseModel):
    fields: dict[str, Any] = Field(default_factory=dict)
    reason: str = Field(..., min_length=5, max_length=500)


class CaseVerifySourceRequest(BaseModel):
    consent_token: Optional[str] = Field(None, max_length=2048)


class SavedViewCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    filters: dict[str, Any] = Field(default_factory=dict)


class SettingsUpdateRequest(BaseModel):
    settings: dict[str, Any] = Field(default_factory=dict)


class LearningSampleReviewRequest(BaseModel):
    label: str
    notes: Optional[str] = None
    validate_immediately: bool = False


class LearningSampleValidateRequest(BaseModel):
    approved: bool = True
    notes: Optional[str] = None


class DocumentInfo(BaseModel):
    ocr_confidence: Optional[float] = None
    ocr_engine: Optional[str] = None
    ocr_language: Optional[str] = None
    scripts_detected: list[str] = Field(default_factory=list)
    extracted_fields: dict[str, Any] = Field(default_factory=dict)
    field_confidences: dict[str, Any] = Field(default_factory=dict)
    validations: dict[str, Any] = Field(default_factory=dict)
    raw_text: str = ""
    quality: dict[str, Any] = Field(default_factory=dict)


class FaceVerification(BaseModel):
    performed: bool
    status: str = "NOT_SUBMITTED"
    similarity: Optional[float] = None
    confidence_band: str = "UNAVAILABLE"
    provider: Optional[str] = None
    biometric_grade: bool = False
    liveness: dict[str, Any] = Field(default_factory=dict)
    thresholds: dict[str, Any] = Field(default_factory=dict)
    notes: Optional[str] = None
    disclaimer: Optional[str] = None


class CrossDocumentVerification(BaseModel):
    performed: bool
    supporting_document_provided: bool = False
    score: Optional[int] = None
    classification: str = "Not Performed"
    matches: list[str] = Field(default_factory=list)
    mismatches: list[str] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)
    unavailable: list[str] = Field(default_factory=list)
    comparisons: list[dict[str, Any]] = Field(default_factory=list)
    summary: dict[str, Any] = Field(default_factory=dict)


class VerificationResponse(BaseModel):
    request_id: str
    status: str
    case_status: str
    risk_score: int
    classification: str
    evidence_coverage_pct: float
    is_duplicate_flagged: bool = False
    duplicate_matches: list[dict[str, Any]] = Field(default_factory=list)
    learned_model: Optional[dict[str, Any]] = None
    authorized_source: dict[str, Any] = Field(default_factory=dict)
    document: DocumentInfo
    face_verification: FaceVerification
    cross_document: CrossDocumentVerification
    anomalies: list[dict[str, Any]] = Field(default_factory=list)
    risk_assessment: dict[str, Any] = Field(default_factory=dict)
    explanations: dict[str, Any] = Field(default_factory=dict)
    documents: list[dict[str, Any]] = Field(default_factory=list)
    processing_ms: int = 0
    is_demo: bool = False
