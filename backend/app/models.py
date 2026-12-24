from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def now() -> datetime:
    return datetime.now(timezone.utc)


def ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class SchemaMigration(Base):
    __tablename__ = "schema_migrations"

    version: Mapped[str] = mapped_column(String(64), primary_key=True)
    applied_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(32), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    failed_login_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)


class UserSession(Base):
    __tablename__ = "user_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    jti: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_reason: Mapped[str | None] = mapped_column(String(128), nullable=True)


class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    requested_ip: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class RateLimitEvent(Base):
    """Shared database-backed sliding-window counter across workers and instances."""

    __tablename__ = "rate_limit_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    bucket_key: Mapped[str] = mapped_column(String(192), index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)


class Screening(Base):
    __tablename__ = "screenings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    request_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    filename: Mapped[str] = mapped_column(String(255))
    document_type: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)

    # Risk assessment summary
    risk_score: Mapped[int] = mapped_column(Integer, default=0)
    classification: Mapped[str] = mapped_column(String(40), index=True)  # LOW_RISK, REVIEW_REQUIRED, HIGH_RISK, INSUFFICIENT_EVIDENCE
    evidence_coverage: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Case lifecycle
    case_status: Mapped[str] = mapped_column(String(40), default="PENDING_REVIEW", index=True)
    # Allowed: PENDING_REVIEW, VERIFIED, FURTHER_VERIFICATION_REQUIRED, ESCALATED, REJECTED, UNABLE_TO_DETERMINE
    priority: Mapped[str] = mapped_column(String(20), default="NORMAL", index=True)  # LOW, NORMAL, HIGH, URGENT

    # Attribution
    created_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    assigned_reviewer_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    reviewed_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Applicant info (masked versions stored for privacy/auditor views)
    applicant_name: Mapped[str | None] = mapped_column(String(200), nullable=True, index=True)
    applicant_dob: Mapped[str | None] = mapped_column(String(32), nullable=True)
    applicant_id_number_masked: Mapped[str | None] = mapped_column(String(64), nullable=True)
    applicant_country: Mapped[str | None] = mapped_column(String(80), nullable=True)
    applicant_address: Mapped[str | None] = mapped_column(Text, nullable=True)
    consent_recorded: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Core technical signals
    document_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    perceptual_hash: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    is_duplicate_flagged: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    ocr_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    ocr_engine: Mapped[str | None] = mapped_column(String(64), nullable=True)
    ocr_language: Mapped[str | None] = mapped_column(String(32), nullable=True)
    quality_grade: Mapped[str | None] = mapped_column(String(24), nullable=True)
    quality_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    face_similarity: Mapped[float | None] = mapped_column(Float, nullable=True)
    face_status: Mapped[str | None] = mapped_column(String(48), nullable=True)
    anomaly_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    processing_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Structured evidence payloads (JSON)
    verification_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    extracted_fields: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    field_confidences: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    raw_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    document_quality: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    anomalies_data: Mapped[list | None] = mapped_column(JSON, nullable=True)
    cross_document_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    face_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    authorized_source_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    risk_assessment_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    learned_model_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    ai_assessment_snapshot: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    duplicate_matches: Mapped[list | None] = mapped_column(JSON, nullable=True)

    # Data governance
    data_source: Mapped[str] = mapped_column(String(20), default="production", index=True)  # production, demo
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    is_anonymized: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    retention_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)

    flags: Mapped[list["RiskFlag"]] = relationship(
        back_populates="screening", cascade="all, delete-orphan"
    )
    documents: Mapped[list["CaseDocument"]] = relationship(
        back_populates="screening", cascade="all, delete-orphan"
    )
    decisions: Mapped[list["CaseDecision"]] = relationship(
        back_populates="screening", cascade="all, delete-orphan"
    )


class CaseDocument(Base):
    __tablename__ = "case_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    screening_id: Mapped[int] = mapped_column(ForeignKey("screenings.id", ondelete="CASCADE"), index=True)
    doc_role: Mapped[str] = mapped_column(String(32), nullable=False)  # primary, back, supporting, selfie, evidence
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(120), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    perceptual_hash: Mapped[str | None] = mapped_column(String(32), nullable=True)
    storage_path: Mapped[str] = mapped_column(String(512), nullable=False)
    preview_storage_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    is_encrypted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    page_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    uploaded_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)

    screening: Mapped[Screening] = relationship(back_populates="documents")


class CaseDecision(Base):
    """Immutable append-only history of AI baseline & human review decisions."""

    __tablename__ = "case_decisions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    screening_id: Mapped[int] = mapped_column(ForeignKey("screenings.id", ondelete="CASCADE"), index=True)
    decision_type: Mapped[str] = mapped_column(String(32), default="HUMAN_REVIEW")  # AI_INITIAL, HUMAN_REVIEW, REASSIGN, ESCALATION, NOTE
    previous_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    new_status: Mapped[str] = mapped_column(String(40), nullable=False)
    ai_classification_at_time: Mapped[str | None] = mapped_column(String(40), nullable=True)
    ai_risk_score_at_time: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_override: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    justification: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_refs: Mapped[list | None] = mapped_column(JSON, nullable=True)
    actor_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    actor_name: Mapped[str] = mapped_column(String(120), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(32), nullable=False)
    audit_event_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, index=True)

    screening: Mapped[Screening] = relationship(back_populates="decisions")


class RiskFlag(Base):
    __tablename__ = "risk_flags"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    screening_id: Mapped[int] = mapped_column(ForeignKey("screenings.id", ondelete="CASCADE"), index=True)
    flag_type: Mapped[str] = mapped_column(String(80))
    factor_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    severity: Mapped[str] = mapped_column(String(20))
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    evidence_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)
    description: Mapped[str] = mapped_column(Text)

    screening: Mapped[Screening] = relationship(back_populates="flags")


class LearningSample(Base):
    __tablename__ = "learning_samples"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    screening_id: Mapped[int] = mapped_column(ForeignKey("screenings.id", ondelete="CASCADE"), nullable=False, index=True)

    # Raw independent signals captured at screening time
    risk_score: Mapped[int] = mapped_column(Integer, nullable=False)
    classification: Mapped[str] = mapped_column(String(40), nullable=False)
    ocr_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    face_similarity: Mapped[float | None] = mapped_column(Float, nullable=True)
    anomaly_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    quality_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    cross_doc_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    contradiction_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duplicate_flagged: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    evidence_coverage: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Human ground truth + two-stage validation
    reviewer_label: Mapped[str | None] = mapped_column(String(40), nullable=True)
    reviewer_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    reviewer_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_reviewed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_validated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    validated_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    is_training_eligible: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    used_for_training: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    dataset_version: Mapped[str | None] = mapped_column(String(64), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ModelVersion(Base):
    __tablename__ = "model_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    version: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    model_type: Mapped[str] = mapped_column(String(64), nullable=False)
    algorithm: Mapped[str | None] = mapped_column(String(64), nullable=True)
    dataset_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    dataset_fingerprint: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="candidate")
    # candidate, validated, active, retired, rejected

    training_samples: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    validation_samples: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    validation_accuracy: Mapped[float | None] = mapped_column(Float, nullable=True)
    validation_precision: Mapped[float | None] = mapped_column(Float, nullable=True)
    validation_recall: Mapped[float | None] = mapped_column(Float, nullable=True)
    validation_f1: Mapped[float | None] = mapped_column(Float, nullable=True)
    macro_f1: Mapped[float | None] = mapped_column(Float, nullable=True)
    cv_mean_f1: Mapped[float | None] = mapped_column(Float, nullable=True)
    confusion_matrix_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    class_report_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    feature_names_json: Mapped[list | None] = mapped_column(JSON, nullable=True)
    feature_baseline_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    comparison_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    artifact_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    created_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    activated_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    activated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    recipient_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    recipient_role: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(20), default="info")  # info, warn, high
    case_request_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, index=True)


class SystemSetting(Base):
    __tablename__ = "system_settings"

    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    value_json: Mapped[dict | list | str | int | bool | None] = mapped_column(JSON, nullable=True)
    updated_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)


class SavedView(Base):
    __tablename__ = "saved_views"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    filters_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class IntegrationLog(Base):
    __tablename__ = "integration_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    provider: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)  # SUCCESS, MISMATCH, NOT_FOUND, PENDING, FAILED, UNAVAILABLE, NOT_CONFIGURED
    reference_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    response_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, index=True)
