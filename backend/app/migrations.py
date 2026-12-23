from __future__ import annotations

import logging

from sqlalchemy import Engine, inspect, text

logger = logging.getLogger(__name__)

# Idempotent additive column migrations for existing ShieldX databases
MIGRATIONS: list[tuple[str, list[tuple[str, str, str]]]] = [
    (
        "0001_expand_screenings_v2",
        [
            ("screenings", "document_type", "VARCHAR(64)"),
            ("screenings", "evidence_coverage", "FLOAT"),
            ("screenings", "case_status", "VARCHAR(40) DEFAULT 'PENDING_REVIEW'"),
            ("screenings", "priority", "VARCHAR(20) DEFAULT 'NORMAL'"),
            ("screenings", "created_by_user_id", "INTEGER"),
            ("screenings", "assigned_reviewer_id", "INTEGER"),
            ("screenings", "reviewed_by_user_id", "INTEGER"),
            ("screenings", "reviewed_at", "TIMESTAMP"),
            ("screenings", "applicant_name", "VARCHAR(200)"),
            ("screenings", "applicant_dob", "VARCHAR(32)"),
            ("screenings", "applicant_id_number_masked", "VARCHAR(64)"),
            ("screenings", "applicant_country", "VARCHAR(80)"),
            ("screenings", "applicant_address", "TEXT"),
            ("screenings", "consent_recorded", "BOOLEAN DEFAULT FALSE"),
            ("screenings", "perceptual_hash", "VARCHAR(32)"),
            ("screenings", "is_duplicate_flagged", "BOOLEAN DEFAULT FALSE"),
            ("screenings", "ocr_engine", "VARCHAR(64)"),
            ("screenings", "ocr_language", "VARCHAR(32)"),
            ("screenings", "quality_grade", "VARCHAR(24)"),
            ("screenings", "quality_score", "FLOAT"),
            ("screenings", "face_status", "VARCHAR(48)"),
            ("screenings", "processing_ms", "INTEGER"),
            ("screenings", "extracted_fields", "JSON"),
            ("screenings", "field_confidences", "JSON"),
            ("screenings", "raw_text", "TEXT"),
            ("screenings", "document_quality", "JSON"),
            ("screenings", "anomalies_data", "JSON"),
            ("screenings", "cross_document_data", "JSON"),
            ("screenings", "face_data", "JSON"),
            ("screenings", "authorized_source_data", "JSON"),
            ("screenings", "risk_assessment_data", "JSON"),
            ("screenings", "learned_model_data", "JSON"),
            ("screenings", "ai_assessment_snapshot", "JSON"),
            ("screenings", "duplicate_matches", "JSON"),
            ("screenings", "data_source", "VARCHAR(20) DEFAULT 'production'"),
            ("screenings", "is_demo", "BOOLEAN DEFAULT FALSE"),
            ("screenings", "is_anonymized", "BOOLEAN DEFAULT FALSE"),
            ("screenings", "retention_expires_at", "TIMESTAMP"),
            ("screenings", "updated_at", "TIMESTAMP"),
        ],
    ),
    (
        "0002_expand_users_audit_ml_v2",
        [
            ("users", "must_change_password", "BOOLEAN DEFAULT FALSE"),
            ("users", "mfa_enabled", "BOOLEAN DEFAULT FALSE"),
            ("users", "failed_login_attempts", "INTEGER DEFAULT 0"),
            ("users", "locked_until", "TIMESTAMP"),
            ("users", "last_login_at", "TIMESTAMP"),
            ("users", "created_by", "VARCHAR(64)"),
            ("risk_flags", "factor_key", "VARCHAR(64)"),
            ("risk_flags", "confidence", "FLOAT"),
            ("risk_flags", "evidence_ref", "VARCHAR(255)"),
            ("audit_logs", "sequence_no", "INTEGER"),
            ("audit_logs", "actor_username", "VARCHAR(64)"),
            ("audit_logs", "ip_address", "VARCHAR(64)"),
            ("audit_logs", "entity_type", "VARCHAR(64)"),
            ("audit_logs", "entity_id", "VARCHAR(128)"),
            ("audit_logs", "before_state", "JSON"),
            ("audit_logs", "after_state", "JSON"),
            ("learning_samples", "quality_score", "FLOAT"),
            ("learning_samples", "cross_doc_score", "FLOAT"),
            ("learning_samples", "contradiction_count", "INTEGER DEFAULT 0"),
            ("learning_samples", "duplicate_flagged", "INTEGER DEFAULT 0"),
            ("learning_samples", "evidence_coverage", "FLOAT"),
            ("learning_samples", "is_validated", "BOOLEAN DEFAULT FALSE"),
            ("learning_samples", "validated_by_id", "INTEGER"),
            ("learning_samples", "dataset_version", "VARCHAR(64)"),
            ("model_versions", "algorithm", "VARCHAR(64)"),
            ("model_versions", "dataset_version", "VARCHAR(64)"),
            ("model_versions", "dataset_fingerprint", "VARCHAR(64)"),
            ("model_versions", "validation_samples", "INTEGER DEFAULT 0"),
            ("model_versions", "macro_f1", "FLOAT"),
            ("model_versions", "cv_mean_f1", "FLOAT"),
            ("model_versions", "confusion_matrix_json", "JSON"),
            ("model_versions", "class_report_json", "JSON"),
            ("model_versions", "feature_names_json", "JSON"),
            ("model_versions", "feature_baseline_json", "JSON"),
            ("model_versions", "comparison_notes", "TEXT"),
            ("model_versions", "created_by", "VARCHAR(64)"),
            ("model_versions", "activated_by", "VARCHAR(64)"),
        ],
    ),
]


def run_migrations(engine: Engine) -> list[str]:
    """Apply any missing additive columns to existing tables safely."""
    applied: list[str] = []
    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())

    with engine.begin() as conn:
        done: set[str] = set()
        if "schema_migrations" in existing_tables:
            rows = conn.execute(text("SELECT version FROM schema_migrations")).fetchall()
            done = {r[0] for r in rows}

        for version, alters in MIGRATIONS:
            if version in done:
                continue
            for table, column, col_type in alters:
                if table not in existing_tables:
                    continue
                cols = {c["name"] for c in inspector.get_columns(table)}
                if column not in cols:
                    sql = f"ALTER TABLE {table} ADD COLUMN {column} {col_type}"
                    conn.execute(text(sql))
                    logger.info("Migration %s: added %s.%s", version, table, column)
            if "schema_migrations" in existing_tables:
                conn.execute(
                    text("INSERT INTO schema_migrations (version, applied_at) VALUES (:v, CURRENT_TIMESTAMP)"),
                    {"v": version},
                )
            applied.append(version)

    return applied
