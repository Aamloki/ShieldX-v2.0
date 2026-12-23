from __future__ import annotations

import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..audit_service import create_audit_event
from ..database import get_db
from ..models import LearningSample, ModelVersion, ensure_utc
from ..rbac import AuthenticatedUser, require_permission
from ..schemas.schemas import LearningSampleReviewRequest, LearningSampleValidateRequest
from ..services.model_inference_service import ModelInferenceError, compute_drift_report, verify_artifact_path
from ..services.model_training_service import create_model_candidate
from ..services.training_service import TrainingDataError

router = APIRouter(tags=["ML Governance & Training Pipeline"])


@router.get("/api/v1/learning-samples")
def list_learning_samples(
    include_reviewed: bool = Query(False),
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("view_cases")),
):
    query = db.query(LearningSample)
    if not include_reviewed:
        query = query.filter(LearningSample.is_reviewed.is_(False))
    samples = query.order_by(LearningSample.created_at.desc()).limit(200).all()
    return [
        {
            "id": s.id,
            "screening_id": s.screening_id,
            "risk_score": s.risk_score,
            "classification": s.classification,
            "ocr_confidence": s.ocr_confidence,
            "face_similarity": s.face_similarity,
            "anomaly_score": s.anomaly_score,
            "quality_score": s.quality_score,
            "cross_doc_score": s.cross_doc_score,
            "contradiction_count": s.contradiction_count,
            "duplicate_flagged": bool(s.duplicate_flagged),
            "evidence_coverage": s.evidence_coverage,
            "reviewer_label": s.reviewer_label,
            "reviewer_notes": s.reviewer_notes,
            "is_reviewed": bool(s.is_reviewed),
            "is_validated": bool(s.is_validated),
            "is_training_eligible": bool(s.is_training_eligible),
            "used_for_training": bool(s.used_for_training),
            "dataset_version": s.dataset_version,
            "created_at": ensure_utc(s.created_at).isoformat() if s.created_at else None,
            "reviewed_at": ensure_utc(s.reviewed_at).isoformat() if s.reviewed_at else None,
        }
        for s in samples
    ]


@router.patch("/api/v1/learning-samples/{sample_id}/review")
def review_learning_sample(
    sample_id: int,
    review_data: LearningSampleReviewRequest,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("review")),
):
    sample = db.query(LearningSample).filter(LearningSample.id == sample_id).first()
    if not sample:
        raise HTTPException(status_code=404, detail="Learning sample not found.")
    if sample.is_reviewed:
        raise HTTPException(status_code=400, detail="Learning sample has already been reviewed.")

    allowed_labels = {"VERIFIED", "HIGH_RISK", "MISMATCH_DETECTED", "REVIEW_REQUIRED"}
    label = review_data.label.strip().upper()
    if label not in allowed_labels:
        raise HTTPException(status_code=400, detail=f"Invalid label. Allowed: {sorted(allowed_labels)}")

    prev = {"is_reviewed": sample.is_reviewed, "reviewer_label": sample.reviewer_label}
    sample.reviewer_label = label
    sample.reviewer_id = user.id
    sample.reviewer_notes = review_data.notes.strip() if review_data.notes else None
    sample.is_reviewed = True
    sample.is_training_eligible = True
    sample.reviewed_at = datetime.now(timezone.utc)
    if review_data.validate_immediately and user.has_permission("manage_models"):
        sample.is_validated = True
        sample.validated_by_id = user.id

    create_audit_event(
        db,
        action="LEARNING_SAMPLE_REVIEWED",
        result=label,
        actor_id=str(user.id),
        actor_username=user.username,
        actor_role=user.role.value,
        ip_address=user.ip_address,
        entity_type="learning_sample",
        entity_id=str(sample.id),
        before_state=prev,
        after_state={"is_reviewed": True, "reviewer_label": label, "is_validated": sample.is_validated},
    )
    db.commit()
    return {
        "message": "Learning sample reviewed.",
        "sample_id": sample.id,
        "reviewer_label": sample.reviewer_label,
        "is_validated": bool(sample.is_validated),
        "is_training_eligible": bool(sample.is_training_eligible),
    }


@router.patch("/api/v1/learning-samples/{sample_id}/validate")
def validate_learning_sample(
    sample_id: int,
    body: LearningSampleValidateRequest,
    db: Session = Depends(get_db),
    admin: AuthenticatedUser = Depends(require_permission("manage_models")),
):
    sample = db.query(LearningSample).filter(LearningSample.id == sample_id).first()
    if not sample:
        raise HTTPException(status_code=404, detail="Learning sample not found.")
    if not sample.is_reviewed:
        raise HTTPException(status_code=400, detail="Sample must be reviewed before validation.")

    sample.is_validated = bool(body.approved)
    sample.is_training_eligible = bool(body.approved)
    sample.validated_by_id = admin.id
    create_audit_event(
        db,
        action="LEARNING_SAMPLE_VALIDATED",
        result="APPROVED" if body.approved else "REJECTED",
        actor_id=str(admin.id),
        actor_username=admin.username,
        actor_role=admin.role.value,
        ip_address=admin.ip_address,
        entity_type="learning_sample",
        entity_id=str(sample.id),
        details=body.notes,
    )
    db.commit()
    return {"sample_id": sample.id, "is_validated": bool(sample.is_validated), "is_training_eligible": bool(sample.is_training_eligible)}


@router.get("/api/v1/training/overview")
def training_overview(
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("view_analytics")),
):
    total_samples = db.query(LearningSample).count()
    reviewed = db.query(LearningSample).filter(LearningSample.is_reviewed.is_(True)).count()
    validated = db.query(LearningSample).filter(LearningSample.is_validated.is_(True)).count()
    eligible = db.query(LearningSample).filter(
        LearningSample.is_reviewed.is_(True),
        LearningSample.is_training_eligible.is_(True),
    ).count()
    models = db.query(ModelVersion).order_by(ModelVersion.created_at.desc()).all()
    drift = compute_drift_report(db)

    return {
        "counts": {
            "total_samples": total_samples,
            "reviewed_samples": reviewed,
            "validated_samples": validated,
            "training_eligible": eligible,
            "model_versions": len(models),
        },
        "models": [
            {
                "id": m.id,
                "version": m.version,
                "algorithm": m.algorithm,
                "dataset_version": m.dataset_version,
                "dataset_fingerprint": m.dataset_fingerprint,
                "status": m.status,
                "training_samples": m.training_samples,
                "validation_samples": m.validation_samples,
                "validation_accuracy": m.validation_accuracy,
                "validation_precision": m.validation_precision,
                "validation_recall": m.validation_recall,
                "validation_f1": m.validation_f1,
                "macro_f1": m.macro_f1,
                "cv_mean_f1": m.cv_mean_f1,
                "confusion_matrix": m.confusion_matrix_json,
                "comparison": json.loads(m.comparison_notes) if m.comparison_notes else [],
                "created_by": m.created_by,
                "activated_by": m.activated_by,
                "created_at": ensure_utc(m.created_at).isoformat() if m.created_at else None,
                "activated_at": ensure_utc(m.activated_at).isoformat() if m.activated_at else None,
            }
            for m in models
        ],
        "drift": drift,
    }


@router.get("/api/v1/training/drift")
def get_drift_report(
    window_size: int = Query(100, ge=10, le=500),
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("view_analytics")),
):
    return compute_drift_report(db, window_size=window_size)


@router.post("/api/v1/training/run")
def run_training(
    require_validated: bool = Query(False),
    db: Session = Depends(get_db),
    admin: AuthenticatedUser = Depends(require_permission("manage_models")),
):
    try:
        result = create_model_candidate(db, created_by=admin.username, require_validated=require_validated)
        create_audit_event(
            db,
            action="MODEL_CANDIDATE_TRAINED",
            result="SUCCESS",
            actor_id=str(admin.id),
            actor_username=admin.username,
            actor_role=admin.role.value,
            ip_address=admin.ip_address,
            entity_type="model_version",
            entity_id=result["version"],
            after_state={
                "algorithm": result["algorithm"],
                "dataset_version": result["dataset_version"],
                "macro_f1": result["macro_f1"],
                "training_samples": result["training_samples"],
            },
        )
        db.commit()
        return {
            "status": "candidate_created",
            "message": "Candidate model trained and validated. It will NOT be activated until approved by an Administrator.",
            **result,
        }
    except TrainingDataError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Training failed: {exc}") from exc


@router.post("/api/v1/training/models/{model_version_id}/activate")
def activate_model(
    model_version_id: int,
    db: Session = Depends(get_db),
    admin: AuthenticatedUser = Depends(require_permission("manage_models")),
):
    model_version = db.query(ModelVersion).filter(ModelVersion.id == model_version_id).first()
    if not model_version:
        raise HTTPException(status_code=404, detail="Model version not found.")
    if model_version.status not in {"candidate", "validated", "retired"}:
        raise HTTPException(status_code=400, detail=f"Model in status '{model_version.status}' cannot be activated.")

    try:
        artifact_path = verify_artifact_path(model_version.artifact_path)
        import joblib
        joblib.load(artifact_path)
    except ModelInferenceError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Model artifact could not be loaded: {exc}") from exc

    active_models = db.query(ModelVersion).filter(ModelVersion.status == "active").all()
    prev_active = [m.version for m in active_models]
    for am in active_models:
        am.status = "retired"

    model_version.status = "active"
    model_version.activated_at = datetime.now(timezone.utc)
    model_version.activated_by = admin.username

    create_audit_event(
        db,
        action="MODEL_ACTIVATED",
        result="SUCCESS",
        actor_id=str(admin.id),
        actor_username=admin.username,
        actor_role=admin.role.value,
        ip_address=admin.ip_address,
        entity_type="model_version",
        entity_id=model_version.version,
        before_state={"active_models": prev_active},
        after_state={"active_model": model_version.version},
    )
    db.commit()
    return {
        "status": "active",
        "message": f"Model {model_version.version} activated.",
        "model_version_id": model_version.id,
        "version": model_version.version,
        "activated_at": model_version.activated_at.isoformat(),
    }


@router.post("/api/v1/training/models/{model_version_id}/rollback")
def rollback_model(
    model_version_id: int,
    db: Session = Depends(get_db),
    admin: AuthenticatedUser = Depends(require_permission("manage_models")),
):
    current_model = db.query(ModelVersion).filter(ModelVersion.id == model_version_id).first()
    if not current_model:
        raise HTTPException(status_code=404, detail="Model version not found.")
    if current_model.status != "active":
        raise HTTPException(status_code=400, detail="Only the currently active model can be rolled back.")

    previous_model = (
        db.query(ModelVersion)
        .filter(ModelVersion.status == "retired", ModelVersion.activated_at.isnot(None))
        .order_by(ModelVersion.activated_at.desc())
        .first()
    )
    if not previous_model:
        raise HTTPException(status_code=400, detail="No previous retired model is available for rollback.")

    # Security fix: enforce same models directory path check on rollback too!
    try:
        verify_artifact_path(previous_model.artifact_path)
    except ModelInferenceError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    current_model.status = "retired"
    previous_model.status = "active"
    previous_model.activated_at = datetime.now(timezone.utc)
    previous_model.activated_by = admin.username

    create_audit_event(
        db,
        action="MODEL_ROLLED_BACK",
        result="SUCCESS",
        actor_id=str(admin.id),
        actor_username=admin.username,
        actor_role=admin.role.value,
        ip_address=admin.ip_address,
        entity_type="model_version",
        entity_id=previous_model.version,
        before_state={"active_model": current_model.version},
        after_state={"active_model": previous_model.version},
    )
    db.commit()
    return {
        "status": "rollback_completed",
        "active_model_version_id": previous_model.id,
        "active_version": previous_model.version,
        "activated_at": previous_model.activated_at.isoformat(),
    }
