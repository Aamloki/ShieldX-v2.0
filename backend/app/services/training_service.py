from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import numpy as np
from sqlalchemy.orm import Session

from ..models import LearningSample

try:
    from sklearn.ensemble import ExtraTreesClassifier, RandomForestClassifier  # type: ignore
    from sklearn.linear_model import LogisticRegression  # type: ignore
    from sklearn.metrics import (  # type: ignore
        accuracy_score,
        classification_report,
        confusion_matrix,
        f1_score,
        precision_score,
        recall_score,
    )
    from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split  # type: ignore
    from sklearn.pipeline import Pipeline  # type: ignore
    from sklearn.preprocessing import StandardScaler  # type: ignore

    SKLEARN_AVAILABLE = True
except Exception:
    SKLEARN_AVAILABLE = False

MINIMUM_SAMPLES = 10
MINIMUM_CLASSES = 2
MINIMUM_SAMPLES_PER_CLASS = 2

# Independent raw signals — deliberately EXCLUDES heuristic `risk_score` to prevent target leakage!
FEATURE_NAMES = [
    "ocr_confidence",
    "face_similarity",
    "anomaly_score",
    "quality_score",
    "cross_doc_score",
    "contradiction_count",
    "duplicate_flagged",
    "evidence_coverage",
]


@dataclass
class TrainingDataset:
    samples: list[LearningSample]
    dataset_version: str
    dataset_fingerprint: str
    class_distribution: dict[str, int]

    @property
    def size(self) -> int:
        return len(self.samples)


class TrainingDataError(Exception):
    """Raised when the training dataset is not suitable for training."""


def sample_to_feature_vector(sample: LearningSample) -> list[float]:
    return [
        float(sample.ocr_confidence if sample.ocr_confidence is not None else -1.0),
        float(sample.face_similarity if sample.face_similarity is not None else -1.0),
        float(sample.anomaly_score if sample.anomaly_score is not None else 0.0),
        float(sample.quality_score if sample.quality_score is not None else -1.0),
        float(sample.cross_doc_score if sample.cross_doc_score is not None else -1.0),
        float(sample.contradiction_count or 0),
        float(sample.duplicate_flagged or 0),
        float(sample.evidence_coverage if sample.evidence_coverage is not None else 0.0),
    ]


def validate_feature_label_consistency(samples: list[LearningSample]) -> None:
    feature_labels: dict[tuple[float, ...], set[str]] = {}
    for sample in samples:
        if sample.reviewer_label is None:
            continue
        fv = tuple(round(v, 4) for v in sample_to_feature_vector(sample))
        feature_labels.setdefault(fv, set()).add(sample.reviewer_label)

    contradictory = [(f, sorted(ls)) for f, ls in feature_labels.items() if len(ls) > 1]
    if contradictory:
        raise TrainingDataError(
            f"Training dataset contains {len(contradictory)} contradictory label group(s) "
            "for identical feature vectors. Resolve conflicting reviews before training."
        )


def _compute_dataset_fingerprint(samples: list[LearningSample]) -> str:
    payload = [
        {"id": s.id, "screening_id": s.screening_id, "label": s.reviewer_label, "f": sample_to_feature_vector(s)}
        for s in samples
    ]
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def build_training_dataset(
    db: Session,
    minimum_samples: int = MINIMUM_SAMPLES,
    *,
    require_validated: bool = False,
) -> TrainingDataset:
    """
    Collect ONLY appropriately reviewed, eligible, deduplicated human-labelled samples.
    Prevents data leakage by keeping at most one latest sample per screening_id.
    """
    query = db.query(LearningSample).filter(
        LearningSample.is_reviewed.is_(True),
        LearningSample.is_training_eligible.is_(True),
        LearningSample.reviewer_label.isnot(None),
    )
    if require_validated:
        query = query.filter(LearningSample.is_validated.is_(True))

    all_rows = query.order_by(LearningSample.id.asc()).all()

    # Deduplicate by screening_id (leakage prevention!) keeping the latest reviewed record
    dedup_by_case: dict[int, LearningSample] = {}
    for row in all_rows:
        dedup_by_case[row.screening_id] = row
    samples = list(dedup_by_case.values())

    if len(samples) < minimum_samples:
        raise TrainingDataError(
            f"Insufficient reviewed training data: found {len(samples)} unique case sample(s), "
            f"at least {minimum_samples} are required."
        )

    labels = [s.reviewer_label for s in samples if s.reviewer_label is not None]
    dist: dict[str, int] = {}
    for lbl in labels:
        dist[lbl] = dist.get(lbl, 0) + 1

    if len(dist) < MINIMUM_CLASSES:
        raise TrainingDataError(
            f"Insufficient label diversity: found {len(dist)} class(es) {list(dist.keys())}, "
            f"at least {MINIMUM_CLASSES} are required."
        )

    low_classes = [lbl for lbl, cnt in dist.items() if cnt < MINIMUM_SAMPLES_PER_CLASS]
    if low_classes:
        raise TrainingDataError(
            f"Insufficient samples per class (minimum {MINIMUM_SAMPLES_PER_CLASS}): "
            f"{', '.join(low_classes)}."
        )

    validate_feature_label_consistency(samples)

    fingerprint = _compute_dataset_fingerprint(samples)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M")
    dataset_version = f"ds-{stamp}-{fingerprint[:8]}"

    return TrainingDataset(
        samples=samples,
        dataset_version=dataset_version,
        dataset_fingerprint=fingerprint,
        class_distribution=dist,
    )


def extract_features(samples: list[LearningSample]) -> list[list[float]]:
    return [sample_to_feature_vector(s) for s in samples]


def compute_feature_baseline(X: np.ndarray) -> dict[str, dict[str, float]]:
    baseline: dict[str, dict[str, float]] = {}
    for i, name in enumerate(FEATURE_NAMES):
        col = X[:, i]
        baseline[name] = {
            "mean": round(float(np.mean(col)), 4),
            "std": round(float(np.std(col)), 4),
            "min": round(float(np.min(col)), 4),
            "max": round(float(np.max(col)), 4),
        }
    return baseline


def train_model(dataset: TrainingDataset) -> dict[str, Any]:
    """
    Train & compare multiple class-balanced candidate models using stratified holdout
    + stratified cross-validation (when sample count permits). Selects the best model
    by macro F1 to guard against class imbalance bias.
    """
    if not SKLEARN_AVAILABLE:
        raise TrainingDataError(
            "scikit-learn is not installed in this environment. Install backend/requirements.txt to train models."
        )

    samples = dataset.samples
    X = np.asarray(extract_features(samples), dtype=np.float64)
    y = [str(s.reviewer_label) for s in samples]
    labels_sorted = sorted(set(y))

    min_class_count = min(dataset.class_distribution.values())
    test_size = 0.25 if len(samples) >= 12 else max(len(labels_sorted) / len(samples), 0.2)

    try:
        X_train, X_val, y_train, y_val = train_test_split(
            X, y, test_size=test_size, random_state=42, stratify=y
        )
    except ValueError as exc:
        raise TrainingDataError(f"Unable to create stratified train/validation split: {exc}") from exc

    candidates = {
        "random_forest_balanced": RandomForestClassifier(
            n_estimators=150, max_depth=8, random_state=42, class_weight="balanced"
        ),
        "extra_trees_balanced": ExtraTreesClassifier(
            n_estimators=150, max_depth=8, random_state=42, class_weight="balanced"
        ),
        "logistic_regression_balanced": Pipeline([
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(max_iter=1000, class_weight="balanced", random_state=42)),
        ]),
    }

    best_name = None
    best_model = None
    best_score = -1.0
    comparison: list[dict[str, Any]] = []
    best_metrics: dict[str, Any] = {}

    cv_splits = min(5, min_class_count)
    use_cv = cv_splits >= 2 and len(samples) >= 10

    for name, est in candidates.items():
        cv_mean_f1 = None
        if use_cv:
            try:
                skf = StratifiedKFold(n_splits=cv_splits, shuffle=True, random_state=42)
                scores = cross_val_score(est, X, y, cv=skf, scoring="f1_macro")
                cv_mean_f1 = round(float(np.mean(scores)), 4)
            except Exception:
                cv_mean_f1 = None

        est.fit(X_train, y_train)
        preds = est.predict(X_val)

        acc = float(accuracy_score(y_val, preds))
        prec = float(precision_score(y_val, preds, average="weighted", zero_division=0))
        rec = float(recall_score(y_val, preds, average="weighted", zero_division=0))
        w_f1 = float(f1_score(y_val, preds, average="weighted", zero_division=0))
        m_f1 = float(f1_score(y_val, preds, average="macro", zero_division=0))
        cm = confusion_matrix(y_val, preds, labels=labels_sorted).tolist()
        report = classification_report(y_val, preds, labels=labels_sorted, output_dict=True, zero_division=0)

        rank_metric = cv_mean_f1 if cv_mean_f1 is not None else m_f1
        comparison.append({
            "algorithm": name,
            "accuracy": round(acc, 4),
            "precision_weighted": round(prec, 4),
            "recall_weighted": round(rec, 4),
            "f1_weighted": round(w_f1, 4),
            "f1_macro": round(m_f1, 4),
            "cv_mean_f1_macro": cv_mean_f1,
        })

        if rank_metric > best_score:
            best_score = rank_metric
            best_name = name
            best_model = est
            best_metrics = {
                "accuracy": round(acc, 4),
                "precision": round(prec, 4),
                "recall": round(rec, 4),
                "f1": round(w_f1, 4),
                "macro_f1": round(m_f1, 4),
                "cv_mean_f1": cv_mean_f1,
                "confusion_matrix": {"labels": labels_sorted, "matrix": cm},
                "class_report": report,
            }

    return {
        "model": best_model,
        "algorithm": best_name,
        "training_samples": len(X_train),
        "validation_samples": len(X_val),
        "labels": labels_sorted,
        "class_distribution": dataset.class_distribution,
        "comparison": comparison,
        "feature_names": FEATURE_NAMES,
        "feature_baseline": compute_feature_baseline(X_train),
        **best_metrics,
    }
