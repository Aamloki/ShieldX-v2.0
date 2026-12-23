from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from ..core.config import settings
from ..models import ModelVersion
from .training_service import (
    TrainingDataError,
    build_training_dataset,
    train_model,
)

try:
    import joblib  # type: ignore

    JOBLIB_AVAILABLE = True
except Exception:
    joblib = None
    JOBLIB_AVAILABLE = False

MODEL_DIR = settings.models_dir


def create_model_candidate(
    db: Session,
    *,
    created_by: str | None = None,
    require_validated: bool = False,
) -> dict[str, Any]:
    if not JOBLIB_AVAILABLE or joblib is None:
        raise TrainingDataError("joblib is not installed; cannot serialize model artifact.")

    dataset = build_training_dataset(db, require_validated=require_validated)
    training_result = train_model(dataset)

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    version = f"shieldx-{timestamp}"

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    artifact_file = (MODEL_DIR / f"{version}.joblib").resolve()
    joblib.dump(training_result["model"], artifact_file)

    model_version = ModelVersion(
        version=version,
        model_type="risk_classifier",
        algorithm=training_result["algorithm"],
        dataset_version=dataset.dataset_version,
        dataset_fingerprint=dataset.dataset_fingerprint,
        artifact_path=str(artifact_file),
        status="candidate",
        training_samples=training_result["training_samples"],
        validation_samples=training_result["validation_samples"],
        validation_accuracy=training_result["accuracy"],
        validation_precision=training_result["precision"],
        validation_recall=training_result["recall"],
        validation_f1=training_result["f1"],
        macro_f1=training_result["macro_f1"],
        cv_mean_f1=training_result["cv_mean_f1"],
        confusion_matrix_json=training_result["confusion_matrix"],
        class_report_json=training_result["class_report"],
        feature_names_json=training_result["feature_names"],
        feature_baseline_json=training_result["feature_baseline"],
        comparison_notes=json.dumps(training_result["comparison"]),
        created_by=created_by,
    )
    db.add(model_version)
    db.flush()

    for sample in dataset.samples:
        sample.used_for_training = True
        sample.dataset_version = dataset.dataset_version
    db.flush()

    return {
        "model_version_id": model_version.id,
        "version": model_version.version,
        "status": model_version.status,
        "algorithm": model_version.algorithm,
        "dataset_version": model_version.dataset_version,
        "dataset_fingerprint": model_version.dataset_fingerprint,
        "training_samples": model_version.training_samples,
        "validation_samples": model_version.validation_samples,
        "validation_accuracy": model_version.validation_accuracy,
        "validation_precision": model_version.validation_precision,
        "validation_recall": model_version.validation_recall,
        "validation_f1": model_version.validation_f1,
        "macro_f1": model_version.macro_f1,
        "cv_mean_f1": model_version.cv_mean_f1,
        "confusion_matrix": model_version.confusion_matrix_json,
        "comparison": training_result["comparison"],
        "class_distribution": training_result["class_distribution"],
        "labels": training_result["labels"],
    }
