from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from sqlalchemy.orm import Session

from ..core.config import settings
from ..models import LearningSample, ModelVersion
from .training_service import FEATURE_NAMES, sample_to_feature_vector

try:
    import joblib  # type: ignore

    JOBLIB_AVAILABLE = True
except Exception:
    joblib = None
    JOBLIB_AVAILABLE = False

MODEL_DIR = settings.models_dir.resolve()


class ModelInferenceError(Exception):
    """Raised when an active model cannot be loaded safely."""


def verify_artifact_path(artifact_path_str: str | None) -> Path:
    if not artifact_path_str:
        raise ModelInferenceError("Model has no artifact path.")
    artifact_path = Path(artifact_path_str).resolve()
    try:
        artifact_path.relative_to(MODEL_DIR)
    except ValueError as exc:
        raise ModelInferenceError("Model artifact path is outside ShieldX models directory.") from exc
    if not artifact_path.exists() or not artifact_path.is_file():
        raise ModelInferenceError("Model artifact file does not exist.")
    return artifact_path


def get_active_model_version(db: Session) -> ModelVersion | None:
    return (
        db.query(ModelVersion)
        .filter(ModelVersion.status == "active")
        .order_by(ModelVersion.activated_at.desc())
        .first()
    )


def load_active_model(db: Session):
    model_version = get_active_model_version(db)
    if model_version is None:
        return None, None
    if not JOBLIB_AVAILABLE or joblib is None:
        raise ModelInferenceError("joblib is not installed on this host.")
    artifact_path = verify_artifact_path(model_version.artifact_path)
    try:
        model = joblib.load(artifact_path)
    except Exception as exc:
        raise ModelInferenceError(f"Unable to load active model artifact: {exc}") from exc
    return model_version, model


def predict_with_active_model(
    db: Session,
    *,
    ocr_confidence: float | None = None,
    face_similarity: float | None = None,
    anomaly_score: float | None = None,
    quality_score: float | None = None,
    cross_doc_score: float | None = None,
    contradiction_count: int = 0,
    duplicate_flagged: bool = False,
    evidence_coverage: float = 0.0,
) -> dict[str, Any]:
    model_version, model = load_active_model(db)
    if model_version is None or model is None:
        return {
            "status": "unavailable",
            "validation_status": "NONE_ACTIVE",
            "advisory_only": True,
            "reason": "No validated ML model is currently active.",
            "classification": None,
            "confidence": None,
        }

    # Refuse to silently present an unvalidated model as a validated second opinion
    has_validation = (
        model_version.validation_f1 is not None
        or model_version.macro_f1 is not None
        or model_version.validation_accuracy is not None
    )
    if not has_validation:
        return {
            "status": "unavailable",
            "validation_status": "UNVALIDATED_NOT_SERVED",
            "advisory_only": True,
            "model_version_id": model_version.id,
            "version": model_version.version,
            "algorithm": model_version.algorithm,
            "reason": "Active model record lacks recorded validation metrics and will not be served.",
            "classification": None,
            "confidence": None,
        }

    # Support both v2 8-feature models and legacy 4-feature models cleanly
    expected_features = model_version.feature_names_json or FEATURE_NAMES
    if len(expected_features) == 4:
        vec = [[
            float(0.0),
            float(ocr_confidence if ocr_confidence is not None else 0.0),
            float(face_similarity if face_similarity is not None else 0.0),
            float(anomaly_score if anomaly_score is not None else 0.0),
        ]]
    else:
        vec = [[
            float(ocr_confidence if ocr_confidence is not None else -1.0),
            float(face_similarity if face_similarity is not None else -1.0),
            float(anomaly_score if anomaly_score is not None else 0.0),
            float(quality_score if quality_score is not None else -1.0),
            float(cross_doc_score if cross_doc_score is not None else -1.0),
            float(contradiction_count),
            float(1.0 if duplicate_flagged else 0.0),
            float(evidence_coverage),
        ]]

    try:
        preds = model.predict(vec)
        conf = None
        probs_map = None
        if hasattr(model, "predict_proba"):
            proba = model.predict_proba(vec)[0]
            classes = [str(c) for c in getattr(model, "classes_", [])]
            conf = round(float(np.max(proba)), 4)
            if classes:
                probs_map = {c: round(float(p), 4) for c, p in zip(classes, proba)}
    except Exception as exc:
        raise ModelInferenceError(f"Active model prediction failed: {exc}") from exc

    if len(preds) == 0:
        raise ModelInferenceError("Active model returned no prediction.")

    return {
        "status": "predicted",
        "validation_status": "VALIDATED",
        "advisory_only": True,
        "model_version_id": model_version.id,
        "version": model_version.version,
        "algorithm": model_version.algorithm,
        "validation_metrics": {
            "validation_f1": model_version.validation_f1,
            "macro_f1": model_version.macro_f1,
            "validation_accuracy": model_version.validation_accuracy,
            "validation_samples": model_version.validation_samples,
        },
        "classification": str(preds[0]),
        "confidence": conf,
        "probabilities": probs_map,
    }


def compute_drift_report(db: Session, window_size: int = 100) -> dict[str, Any]:
    """
    Compare recent inference feature distributions against the active model's training baseline
    using standardized mean shift (z-shift) per feature.
    """
    active = get_active_model_version(db)
    if active is None or not active.feature_baseline_json:
        return {
            "status": "no_baseline",
            "message": "No active model with a recorded feature baseline is deployed.",
            "features": [],
            "overall_drift": "UNKNOWN",
        }

    recent = (
        db.query(LearningSample)
        .order_by(LearningSample.created_at.desc())
        .limit(max(10, min(window_size, 500)))
        .all()
    )
    if len(recent) < 10:
        return {
            "status": "insufficient_samples",
            "sample_count": len(recent),
            "message": f"Need at least 10 recent samples for drift monitoring (currently {len(recent)}).",
            "features": [],
            "overall_drift": "UNKNOWN",
        }

    matrix = np.asarray([sample_to_feature_vector(s) for s in recent], dtype=np.float64)
    baseline = active.feature_baseline_json
    features_report = []
    max_shift = 0.0

    for i, name in enumerate(FEATURE_NAMES):
        if name not in baseline:
            continue
        b_mean = float(baseline[name]["mean"])
        b_std = float(baseline[name]["std"])
        c_mean = float(np.mean(matrix[:, i]))
        z_shift = abs(c_mean - b_mean) / (b_std if b_std > 1e-6 else 1.0)
        max_shift = max(max_shift, z_shift)
        drift_level = "HIGH" if z_shift >= 1.5 else "MODERATE" if z_shift >= 0.75 else "LOW"
        features_report.append({
            "feature": name,
            "baseline_mean": round(b_mean, 4),
            "baseline_std": round(b_std, 4),
            "recent_mean": round(c_mean, 4),
            "z_shift": round(z_shift, 3),
            "drift_level": drift_level,
        })

    overall = "HIGH" if max_shift >= 1.5 else "MODERATE" if max_shift >= 0.75 else "LOW"
    return {
        "status": "ok",
        "model_version": active.version,
        "sample_count": len(recent),
        "max_z_shift": round(max_shift, 3),
        "overall_drift": overall,
        "retraining_recommended": overall == "HIGH",
        "features": features_report,
    }
