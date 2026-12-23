from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import CaseDecision, IntegrationLog, ModelVersion, Screening, User, ensure_utc
from ..rbac import AuthenticatedUser, require_permission
from .serializers import serialize_case_summary

router = APIRouter(tags=["Dashboard & Operational Analytics"])


def _cutoff_for_range(range_key: str) -> tuple[datetime | None, int]:
    rk = (range_key or "30d").lower()
    now_dt = datetime.now(timezone.utc)
    if rk == "7d":
        return now_dt - timedelta(days=7), 7
    if rk == "14d":
        return now_dt - timedelta(days=14), 14
    if rk == "30d":
        return now_dt - timedelta(days=30), 30
    if rk == "90d":
        return now_dt - timedelta(days=90), 90
    return None, 30


@router.get("/api/v1/dashboard/stats")
def dashboard_stats(
    date_range: str = Query("30d", alias="range"),
    data_source: str = Query("all"),  # all | production | demo
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("view_cases")),
):
    cutoff, trend_days = _cutoff_for_range(date_range)

    query = db.query(Screening)
    if cutoff is not None:
        query = query.filter(Screening.created_at >= cutoff)
    if data_source in {"production", "demo"}:
        query = query.filter(Screening.data_source == data_source)

    rows = query.order_by(Screening.created_at.desc()).all()
    total = len(rows)

    # Distinct AI assessment buckets (mutually exclusive — sum == total)
    low_risk = sum(1 for r in rows if r.classification == "LOW_RISK")
    review_required = sum(1 for r in rows if r.classification == "REVIEW_REQUIRED")
    high_risk = sum(1 for r in rows if r.classification == "HIGH_RISK")
    insufficient = sum(1 for r in rows if r.classification == "INSUFFICIENT_EVIDENCE")

    # Distinct human disposition buckets (overlapping with AI buckets — explicitly labelled!)
    verified = sum(1 for r in rows if r.case_status == "VERIFIED")
    pending_review = sum(1 for r in rows if r.case_status == "PENDING_REVIEW")
    further_verif = sum(1 for r in rows if r.case_status == "FURTHER_VERIFICATION_REQUIRED")
    escalated = sum(1 for r in rows if r.case_status == "ESCALATED")
    rejected = sum(1 for r in rows if r.case_status == "REJECTED")
    unable = sum(1 for r in rows if r.case_status == "UNABLE_TO_DETERMINE")
    duplicates = sum(1 for r in rows if r.is_duplicate_flagged)
    demo_count = sum(1 for r in rows if r.is_demo)
    prod_count = total - demo_count

    # Daily screening trend (accurate UTC day buckets)
    now_date = datetime.now(timezone.utc).date()
    bucket_counts: dict[str, dict[str, int]] = {}
    days_ordered = []
    chart_days = min(trend_days, 30)
    for i in range(chart_days - 1, -1, -1):
        d = now_date - timedelta(days=i)
        key = d.isoformat()
        days_ordered.append(key)
        bucket_counts[key] = {"total": 0, "high_risk": 0, "review_required": 0, "low_risk": 0, "insufficient": 0}

    for r in rows:
        dt = ensure_utc(r.created_at)
        if not dt:
            continue
        k = dt.date().isoformat()
        if k in bucket_counts:
            bucket_counts[k]["total"] += 1
            if r.classification == "HIGH_RISK":
                bucket_counts[k]["high_risk"] += 1
            elif r.classification == "REVIEW_REQUIRED":
                bucket_counts[k]["review_required"] += 1
            elif r.classification == "INSUFFICIENT_EVIDENCE":
                bucket_counts[k]["insufficient"] += 1
            else:
                bucket_counts[k]["low_risk"] += 1

    screening_trends = [
        {"date": d, "label": datetime.fromisoformat(d).strftime("%b %d"), **bucket_counts[d]}
        for d in days_ordered
    ]

    # Document-type distribution
    doc_counter = Counter(r.document_type or "Unspecified" for r in rows)
    document_type_distribution = [{"type": k, "count": v} for k, v in doc_counter.most_common()]

    # Quality distribution
    qual_counter = Counter(r.quality_grade or "UNKNOWN" for r in rows)

    # Verification outcomes (human disposition)
    verification_outcomes = {
        "VERIFIED": verified,
        "PENDING_REVIEW": pending_review,
        "FURTHER_VERIFICATION_REQUIRED": further_verif,
        "ESCALATED": escalated,
        "REJECTED": rejected,
        "UNABLE_TO_DETERMINE": unable,
    }

    # Reviewer activity (real recorded human decisions within range)
    dec_q = db.query(CaseDecision).filter(CaseDecision.decision_type == "HUMAN_REVIEW")
    if cutoff is not None:
        dec_q = dec_q.filter(CaseDecision.created_at >= cutoff)
    decisions = dec_q.all()
    rev_map: dict[str, dict[str, int]] = defaultdict(lambda: {"total": 0, "verified": 0, "rejected": 0, "escalated": 0, "overrides": 0})
    for d in decisions:
        entry = rev_map[d.actor_name]
        entry["total"] += 1
        if d.new_status == "VERIFIED":
            entry["verified"] += 1
        elif d.new_status == "REJECTED":
            entry["rejected"] += 1
        elif d.new_status == "ESCALATED":
            entry["escalated"] += 1
        if d.is_override:
            entry["overrides"] += 1
    reviewer_activity = [
        {"reviewer": name, **stats}
        for name, stats in sorted(rev_map.items(), key=lambda x: -x[1]["total"])
    ]

    # Authorized-source integration outcomes (strictly truthful!)
    int_q = db.query(IntegrationLog)
    if cutoff is not None:
        int_q = int_q.filter(IntegrationLog.created_at >= cutoff)
    int_logs = int_q.all()
    source_status_counts = Counter(il.status for il in int_logs)

    # Recent cases & pending officer actions
    uids = {x for r in rows[:15] for x in (r.created_by_user_id, r.assigned_reviewer_id, r.reviewed_by_user_id) if x}
    user_names = {u.id: u.name for u in db.query(User).filter(User.id.in_(uids)).all()} if uids else {}
    recent_cases = [serialize_case_summary(r, user=user, user_names=user_names) for r in rows[:8]]

    pending_actions = [
        serialize_case_summary(r, user=user, user_names=user_names)
        for r in rows
        if r.case_status in {"PENDING_REVIEW", "ESCALATED", "FURTHER_VERIFICATION_REQUIRED"}
    ][:8]

    return {
        "range": date_range,
        "data_source_filter": data_source,
        "total": total,
        "production_cases": prod_count,
        "demo_cases": demo_count,
        # AI Assessment counts (mutually exclusive)
        "low_risk": low_risk,
        "review_required": review_required,
        "suspicious": review_required,  # alias for clarity
        "high_risk": high_risk,
        "insufficient_evidence": insufficient,
        # Human Disposition counts (separate axis; can overlap with AI assessment)
        "verified_identities": verified,
        "pending_review": pending_review,
        "further_verification_required": further_verif,
        "escalated": escalated,
        "rejected": rejected,
        "unable_to_determine": unable,
        "duplicate_flagged": duplicates,
        "metric_notes": {
            "ai_buckets": "LOW_RISK, REVIEW_REQUIRED, HIGH_RISK, and INSUFFICIENT_EVIDENCE are mutually exclusive AI assessment outcomes.",
            "disposition_buckets": "Verified, Pending Review, Escalated, and Rejected reflect human officer decisions and intentionally overlap with AI risk assessments.",
        },
        "screening_trends": screening_trends,
        "risk_distribution": {
            "LOW_RISK": low_risk,
            "REVIEW_REQUIRED": review_required,
            "HIGH_RISK": high_risk,
            "INSUFFICIENT_EVIDENCE": insufficient,
        },
        "verification_outcomes": verification_outcomes,
        "document_type_distribution": document_type_distribution,
        "quality_distribution": dict(qual_counter),
        "reviewer_activity": reviewer_activity,
        "authorized_source_outcomes": dict(source_status_counts),
        "recent_cases": recent_cases,
        "pending_officer_actions": pending_actions,
    }


@router.get("/api/v1/analytics/operational")
def operational_analytics(
    date_range: str = Query("30d", alias="range"),
    data_source: str = Query("all"),
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("view_analytics")),
):
    cutoff, _ = _cutoff_for_range(date_range)
    query = db.query(Screening)
    if cutoff is not None:
        query = query.filter(Screening.created_at >= cutoff)
    if data_source in {"production", "demo"}:
        query = query.filter(Screening.data_source == data_source)
    rows = query.all()

    proc_times = [r.processing_ms for r in rows if r.processing_ms is not None]
    avg_proc_ms = round(sum(proc_times) / len(proc_times)) if proc_times else None
    p95_proc_ms = sorted(proc_times)[int(0.95 * (len(proc_times) - 1))] if proc_times else None

    # Turnaround time from submission to first human review
    turnaround_hours = []
    for r in rows:
        if r.reviewed_at and r.created_at:
            diff_h = (ensure_utc(r.reviewed_at) - ensure_utc(r.created_at)).total_seconds() / 3600.0
            if diff_h >= 0:
                turnaround_hours.append(diff_h)
    avg_turnaround_h = round(sum(turnaround_hours) / len(turnaround_hours), 2) if turnaround_hours else None

    ocr_vals = [r.ocr_confidence for r in rows if r.ocr_confidence is not None]
    avg_ocr = round((sum(ocr_vals) / len(ocr_vals)) * 100, 1) if ocr_vals else None

    qual_vals = [r.quality_score for r in rows if r.quality_score is not None]
    avg_quality = round((sum(qual_vals) / len(qual_vals)) * 100, 1) if qual_vals else None

    # Reviewer workload (pending assigned + completed decisions)
    pending_by_reviewer: dict[int, int] = Counter(r.assigned_reviewer_id for r in rows if r.assigned_reviewer_id and r.case_status == "PENDING_REVIEW")
    unassigned_pending = sum(1 for r in rows if not r.assigned_reviewer_id and r.case_status == "PENDING_REVIEW")
    reviewers = db.query(User).filter(User.role.in_(["Reviewer", "Administrator"])).all()
    workload = [
        {
            "reviewer": u.name,
            "role": u.role,
            "assigned_pending": pending_by_reviewer.get(u.id, 0),
            "completed_reviews": sum(1 for r in rows if r.reviewed_by_user_id == u.id),
        }
        for u in reviewers
    ]

    # Active ML model summary
    active_model = (
        db.query(ModelVersion)
        .filter(ModelVersion.status == "active")
        .order_by(ModelVersion.activated_at.desc())
        .first()
    )
    model_summary = (
        {
            "version": active_model.version,
            "algorithm": active_model.algorithm,
            "validation_f1": active_model.validation_f1,
            "macro_f1": active_model.macro_f1,
            "training_samples": active_model.training_samples,
            "activated_at": ensure_utc(active_model.activated_at).isoformat() if active_model.activated_at else None,
        }
        if active_model
        else None
    )

    # Anonymized quality by document type
    doc_quality_map: dict[str, list[float]] = defaultdict(list)
    for r in rows:
        if r.quality_score is not None:
            doc_quality_map[r.document_type or "Unspecified"].append(r.quality_score * 100.0)
    quality_by_doc_type = [
        {"document_type": dt, "avg_quality_pct": round(sum(vs) / len(vs), 1), "count": len(vs)}
        for dt, vs in sorted(doc_quality_map.items(), key=lambda x: -len(x[1]))
    ]

    return {
        "range": date_range,
        "total_screenings": len(rows),
        "avg_processing_ms": avg_proc_ms,
        "p95_processing_ms": p95_proc_ms,
        "avg_review_turnaround_hours": avg_turnaround_h,
        "avg_ocr_confidence_pct": avg_ocr,
        "avg_document_quality_pct": avg_quality,
        "unassigned_pending": unassigned_pending,
        "quality_by_doc_type": quality_by_doc_type,
        "reviewer_workload": workload,
        "active_model": model_summary,
        "fairness_notice": (
            "Operational analytics are strictly anonymized for system performance, staffing, and document-quality "
            "improvement. Aggregate demographic, language, or geographic correlations are NEVER used as evidence "
            "of individual wrongdoing."
        ),
    }
