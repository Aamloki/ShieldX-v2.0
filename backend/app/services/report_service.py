from __future__ import annotations

import html
import io
from datetime import datetime, timezone
from typing import Any

try:
    from reportlab.lib import colors  # type: ignore
    from reportlab.lib.pagesizes import A4  # type: ignore
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet  # type: ignore
    from reportlab.lib.units import mm  # type: ignore
    from reportlab.platypus import (  # type: ignore
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    REPORTLAB_AVAILABLE = True
except Exception:
    REPORTLAB_AVAILABLE = False


NAVY = "#0B1524"
TEAL = "#0AA6A6"
SLATE = "#5C6B84"
BORDER = "#D8E1EC"
BG_SOFT = "#F3F6FA"
SAFE = "#178A5A"
WARN = "#B5720C"
DANGER = "#C23434"


def _status_color(status: str) -> str:
    s = (status or "").upper()
    if s in {"LOW_RISK", "VERIFIED", "CLEAR", "MATCH", "FUZZY_MATCH", "CONSISTENT", "SUCCESS", "GOOD"}:
        return SAFE
    if s in {"HIGH_RISK", "REJECTED", "FLAGGED", "CONTRADICTION", "MISMATCH", "UNUSABLE"}:
        return DANGER
    return WARN


def generate_case_pdf_bytes(case_payload: dict[str, Any]) -> tuple[bytes, str]:
    """
    Generate a professionally formatted government-grade PDF case report.
    Falls back cleanly to printable HTML if reportlab is unavailable.
    Returns (bytes, media_type).
    """
    if not REPORTLAB_AVAILABLE:
        return generate_case_html_report(case_payload).encode("utf-8"), "text/html"

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=18 * mm,
        title=f"ShieldX Case Report - {case_payload.get('request_id', '')}",
        author="ShieldX Identity Intelligence Platform",
    )

    styles = getSampleStyleSheet()
    s_title = ParagraphStyle("SXTitle", parent=styles["Heading1"], fontSize=17, textColor=colors.HexColor("#FFFFFF"), spaceAfter=2)
    s_sub = ParagraphStyle("SXSub", parent=styles["Normal"], fontSize=8.5, textColor=colors.HexColor("#CBD5E5"))
    s_h2 = ParagraphStyle("SXH2", parent=styles["Heading2"], fontSize=11, textColor=colors.HexColor(NAVY), spaceBefore=10, spaceAfter=4)
    s_body = ParagraphStyle("SXBody", parent=styles["Normal"], fontSize=8.5, textColor=colors.HexColor("#101828"), leading=12)
    s_small = ParagraphStyle("SXSmall", parent=styles["Normal"], fontSize=7.2, textColor=colors.HexColor(SLATE), leading=10)

    def esc(val: Any) -> str:
        return html.escape(str(val) if val is not None and str(val) != "" else "—")

    story: list[Any] = []
    req_id = case_payload.get("request_id", "N/A")
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    is_demo = case_payload.get("is_demo", False)

    # Header banner
    hdr_tbl = Table(
        [
            [
                Paragraph("<b>ShieldX</b> — Identity Intelligence Case Report", s_title),
                Paragraph(
                    f"<b>CASE REF:</b> {esc(req_id[:16])}<br/><b>GENERATED:</b> {esc(generated_at)}"
                    + ("<br/><b>DATA TAG:</b> DEMO RECORD" if is_demo else ""),
                    ParagraphStyle("R", parent=s_sub, alignment=2),
                ),
            ]
        ],
        colWidths=[118 * mm, 60 * mm],
    )
    hdr_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(NAVY)),
                ("PADDING", (0, 0), (-1, -1), 10),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LINEBELOW", (0, 0), (-1, 0), 3, colors.HexColor(TEAL)),
            ]
        )
    )
    story.append(hdr_tbl)
    story.append(Spacer(1, 8))

    # Executive Summary Banner
    cls = case_payload.get("classification", "UNKNOWN")
    c_status = case_payload.get("case_status", "PENDING_REVIEW")
    risk_score = case_payload.get("risk_score", 0)
    cov = case_payload.get("evidence_coverage_pct")
    sum_tbl = Table(
        [
            [
                Paragraph(f"<font size='7' color='{SLATE}'>RISK ASSESSMENT</font><br/><font color='{_status_color(cls)}'><b>{esc(cls.replace('_', ' '))}</b></font>", s_body),
                Paragraph(f"<font size='7' color='{SLATE}'>COMPOSITE SCORE</font><br/><b>{esc(risk_score)} / 100</b>", s_body),
                Paragraph(f"<font size='7' color='{SLATE}'>EVIDENCE COVERAGE</font><br/><b>{esc(f'{cov}%' if cov is not None else 'N/A')}</b>", s_body),
                Paragraph(f"<font size='7' color='{SLATE}'>CASE DISPOSITION</font><br/><b>{esc(c_status.replace('_', ' '))}</b>", s_body),
            ]
        ],
        colWidths=[46 * mm, 42 * mm, 42 * mm, 48 * mm],
    )
    sum_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(BG_SOFT)),
                ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor(BORDER)),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor(BORDER)),
                ("PADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    story.append(sum_tbl)

    # Applicant & Case Metadata
    story.append(Paragraph("1. Applicant &amp; Case Information", s_h2))
    app_rows = [
        ["Applicant Name", esc(case_payload.get("applicant_name")), "Date of Birth", esc(case_payload.get("applicant_dob"))],
        ["Document Type", esc(case_payload.get("document_type")), "Document No.", esc(case_payload.get("applicant_id_number_masked"))],
        ["Country / Region", esc(case_payload.get("applicant_country")), "Priority", esc(case_payload.get("priority"))],
        ["Submitted At", esc(case_payload.get("created_at")), "OCR Engine / Lang", esc(f"{case_payload.get('ocr_engine') or 'N/A'} / {case_payload.get('ocr_language') or 'eng'}")],
        ["Consent Recorded", "Yes" if case_payload.get("consent_recorded") else "No", "Quality Grade", esc(case_payload.get("quality_grade"))],
    ]
    t_app = Table(app_rows, colWidths=[33 * mm, 56 * mm, 33 * mm, 56 * mm])
    t_app.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor(SLATE)),
                ("TEXTCOLOR", (2, 0), (2, -1), colors.HexColor(SLATE)),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor(BORDER)),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor(BG_SOFT)),
                ("BACKGROUND", (2, 0), (2, -1), colors.HexColor(BG_SOFT)),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(t_app)

    # Submitted Documents & SHA-256 Fingerprints
    story.append(Paragraph("2. Submitted Documents &amp; Integrity Fingerprints", s_h2))
    docs = case_payload.get("documents") or []
    if docs:
        d_rows = [["Role", "Filename", "MIME", "Size", "Encrypted", "SHA-256 (prefix)"]]
        for d in docs:
            d_rows.append([
                esc(d.get("doc_role")),
                esc(d.get("original_filename"))[:36],
                esc(d.get("mime_type")),
                f"{round((d.get('file_size_bytes') or 0) / 1024, 1)} KB",
                "Yes" if d.get("is_encrypted") else "No",
                esc((d.get("sha256_hash") or "")[:20] + "..."),
            ])
        t_docs = Table(d_rows, colWidths=[22 * mm, 54 * mm, 26 * mm, 18 * mm, 18 * mm, 40 * mm])
        t_docs.setStyle(_std_table_style())
        story.append(t_docs)
    else:
        story.append(Paragraph(f"Primary SHA-256: {esc(case_payload.get('document_hash'))}", s_body))

    # Extracted Fields & Field-Level Confidence
    story.append(Paragraph("3. Extracted OCR Fields &amp; Confidence", s_h2))
    fields = case_payload.get("extracted_fields") or {}
    fconf = case_payload.get("field_confidences") or {}
    if fields:
        f_rows = [["Field", "Extracted Value", "Confidence", "Level"]]
        for k, v in fields.items():
            meta = fconf.get(k) if isinstance(fconf.get(k), dict) else {}
            cpct = f"{meta['confidence_pct']}%" if meta.get("confidence_pct") is not None else "N/A"
            f_rows.append([esc(k.replace("_", " ").title()), esc(str(v)[:60]), cpct, esc(meta.get("level", "UNKNOWN"))])
        t_fields = Table(f_rows, colWidths=[40 * mm, 88 * mm, 25 * mm, 25 * mm])
        t_fields.setStyle(_std_table_style())
        story.append(t_fields)
    else:
        story.append(Paragraph("No structured OCR fields were extracted.", s_small))

    # Cross-Document Comparison
    story.append(Paragraph("4. Cross-Document &amp; Applicant Comparison", s_h2))
    cd = case_payload.get("cross_document") or {}
    comps = cd.get("comparisons") or []
    if comps:
        c_rows = [["Check", "Source A", "Source B", "Status", "Note"]]
        for r in comps:
            c_rows.append([
                Paragraph(esc(r.get("label")), s_small),
                Paragraph(esc(r.get("source_a_value")), s_small),
                Paragraph(esc(r.get("source_b_value")), s_small),
                Paragraph(f"<font color='{_status_color(r.get('status', ''))}'><b>{esc(r.get('status'))}</b></font>", s_small),
                Paragraph(esc(r.get("note")), s_small),
            ])
        t_cd = Table(c_rows, colWidths=[30 * mm, 32 * mm, 32 * mm, 32 * mm, 52 * mm])
        t_cd.setStyle(_std_table_style())
        story.append(t_cd)
    else:
        story.append(Paragraph(f"Comparison status: {esc(cd.get('classification', 'Not Performed'))}", s_small))

    # Evidence-Based Risk Factors
    story.append(Paragraph("5. Evidence-Based Risk Assessment", s_h2))
    ra = case_payload.get("risk_assessment") or {}
    factors = ra.get("factors") or []
    if factors:
        r_rows = [["Signal Factor", "Status", "Severity", "Pts", "Evidence & Explanation"]]
        for fac in factors:
            r_rows.append([
                Paragraph(esc(fac.get("label")), s_small),
                Paragraph(f"<font color='{_status_color(fac.get('status', ''))}'><b>{esc(fac.get('status'))}</b></font>", s_small),
                Paragraph(esc(fac.get("severity")), s_small),
                Paragraph(f"+{fac.get('contribution', 0)}", s_small),
                Paragraph(esc(fac.get("explanation")), s_small),
            ])
        t_ra = Table(r_rows, colWidths=[40 * mm, 26 * mm, 18 * mm, 12 * mm, 82 * mm])
        t_ra.setStyle(_std_table_style())
        story.append(t_ra)

    steps = ra.get("recommended_next_steps") or []
    if steps:
        story.append(Spacer(1, 4))
        story.append(Paragraph("<b>Recommended Next Steps:</b> " + esc(" | ".join(steps)), s_small))

    # Verification Provenance
    story.append(Paragraph("6. Identity &amp; Authorized-Source Provenance", s_h2))
    face = case_payload.get("face_verification") or {}
    src = case_payload.get("authorized_source") or {}
    prov_rows = [
        ["Face Matching", esc(face.get("status", "NOT_SUBMITTED")), esc(f"Similarity: {face.get('similarity') if face.get('similarity') is not None else 'N/A'} ({face.get('provider') or 'none'})")],
        ["Liveness Check", esc((face.get("liveness") or {}).get("status", "UNAVAILABLE")), "Certified PAD: No (basic heuristic only)"],
        [f"Authorized Source ({esc(src.get('provider', 'DigiLocker'))})", esc(src.get("status", "NOT_CONFIGURED")), esc(src.get("message") or "No external verification performed.")],
    ]
    t_prov = Table(prov_rows, colWidths=[45 * mm, 38 * mm, 95 * mm])
    t_prov.setStyle(_std_table_style(header=False))
    story.append(t_prov)

    # Immutable Reviewer Decision History
    story.append(Paragraph("7. Immutable Decision History &amp; Audit References", s_h2))
    decisions = case_payload.get("decisions") or []
    if decisions:
        h_rows = [["Timestamp (UTC)", "Actor / Role", "Transition", "Override", "Justification / Audit Ref"]]
        for d in decisions:
            trans = f"{d.get('previous_status') or 'NEW'} -> {d.get('new_status')}"
            h_rows.append([
                Paragraph(esc((d.get("created_at") or "")[:19].replace("T", " ")), s_small),
                Paragraph(esc(f"{d.get('actor_name')} ({d.get('actor_role')})"), s_small),
                Paragraph(esc(trans), s_small),
                Paragraph("YES" if d.get("is_override") else "No", s_small),
                Paragraph(esc(f"{d.get('justification') or ''} [audit:{(d.get('audit_event_id') or 'n/a')[:10]}]"), s_small),
            ])
        t_dec = Table(h_rows, colWidths=[30 * mm, 34 * mm, 34 * mm, 16 * mm, 64 * mm])
        t_dec.setStyle(_std_table_style())
        story.append(t_dec)
    else:
        story.append(Paragraph("No decision history entries recorded yet.", s_small))

    # Footer / Governance Disclaimer
    story.append(Spacer(1, 10))
    disclaimer = (
        "<b>Governance &amp; Oversight Notice:</b> This report is generated by ShieldX as explainable decision-support "
        "documentation. Missing fields, unavailable integrations, or automated heuristic scores are never conclusive proof "
        "of identity, tampering, or wrongdoing. All consequential outcomes require review by an authorized officer and are "
        "preserved in ShieldX's SHA-256 hash-linked audit trail."
    )
    disc_tbl = Table([[Paragraph(disclaimer, s_small)]], colWidths=[178 * mm])
    disc_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#EDF4F7")),
                ("LINEBEFORE", (0, 0), (0, -1), 3, colors.HexColor(TEAL)),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(disc_tbl)

    def _draw_page_footer(canvas, _doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(colors.HexColor(SLATE))
        canvas.drawString(16 * mm, 10 * mm, f"ShieldX Case Report | Ref: {req_id} | {generated_at}")
        canvas.drawRightString(A4[0] - 16 * mm, 10 * mm, f"Page {canvas.getPageNumber()}")
        canvas.restoreState()

    doc.build(story, onFirstPage=_draw_page_footer, onLaterPages=_draw_page_footer)
    return buf.getvalue(), "application/pdf"


def _std_table_style(*, header: bool = True) -> TableStyle:
    rules = [
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor(BORDER)),
        ("FONTSIZE", (0, 0), (-1, -1), 7.5),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("PADDING", (0, 0), (-1, -1), 4.5),
    ]
    if header:
        rules.extend([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(NAVY)),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor(BG_SOFT)]),
        ])
    else:
        rules.extend([
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor(BG_SOFT)),
        ])
    return TableStyle(rules)


def generate_case_html_report(case_payload: dict[str, Any]) -> str:
    def esc(val: Any) -> str:
        return html.escape(str(val) if val is not None and str(val) != "" else "—")

    ra = case_payload.get("risk_assessment") or {}
    factors_html = "".join(
        f"<tr><td>{esc(f.get('label'))}</td><td><b>{esc(f.get('status'))}</b></td>"
        f"<td>{esc(f.get('severity'))}</td><td>+{esc(f.get('contribution', 0))}</td>"
        f"<td>{esc(f.get('explanation'))}</td></tr>"
        for f in (ra.get("factors") or [])
    )
    decisions_html = "".join(
        f"<tr><td>{esc((d.get('created_at') or '')[:19])}</td><td>{esc(d.get('actor_name'))} ({esc(d.get('actor_role'))})</td>"
        f"<td>{esc(d.get('new_status'))}</td><td>{esc(d.get('justification'))}</td>"
        f"<td><code>{esc((d.get('audit_event_id') or 'n/a')[:12])}</code></td></tr>"
        for d in (case_payload.get("decisions") or [])
    )
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<title>ShieldX Report — {esc(case_payload.get('request_id'))}</title>
<style>
body{{font-family:Inter,Arial,sans-serif;max-width:860px;margin:28px auto;color:#101828;font-size:12.5px;padding:0 18px}}
.hdr{{background:#0B1524;color:#fff;padding:18px 22px;border-bottom:4px solid #0AA6A6;border-radius:8px 8px 0 0;display:flex;justify-content:space-between;align-items:center}}
table{{width:100%;border-collapse:collapse;margin:8px 0 18px}}
th,td{{border:1px solid #D8E1EC;padding:6px 8px;text-align:left;vertical-align:top;font-size:11.5px}}
th{{background:#0B1524;color:#fff}}
.note{{background:#EDF4F7;border-left:4px solid #0AA6A6;padding:10px 12px;font-size:11px;margin-top:16px}}
</style></head><body>
<div class="hdr"><div><strong style="font-size:17px">ShieldX Case Report</strong><div style="opacity:.8;font-size:11px">Identity Intelligence &amp; Document Verification Platform</div></div>
<div style="text-align:right;font-size:11px">Ref: {esc(case_payload.get('request_id'))}<br>Classification: <b>{esc(case_payload.get('classification'))}</b> | Status: <b>{esc(case_payload.get('case_status'))}</b></div></div>
<h3>Summary</h3>
<p>Applicant: <b>{esc(case_payload.get('applicant_name'))}</b> | Document: {esc(case_payload.get('document_type'))} ({esc(case_payload.get('applicant_id_number_masked'))}) | Risk Score: <b>{esc(case_payload.get('risk_score'))}/100</b> | Evidence Coverage: <b>{esc(case_payload.get('evidence_coverage_pct'))}%</b></p>
<h3>Evidence-Based Risk Factors</h3>
<table><thead><tr><th>Factor</th><th>Status</th><th>Severity</th><th>Pts</th><th>Explanation</th></tr></thead><tbody>{factors_html}</tbody></table>
<h3>Immutable Decision History</h3>
<table><thead><tr><th>Timestamp</th><th>Actor</th><th>Status</th><th>Justification</th><th>Audit Ref</th></tr></thead><tbody>{decisions_html}</tbody></table>
<div class="note"><b>Governance Notice:</b> Explainable decision-support report. Missing data or unavailable services are never treated as fraud. Authorized human oversight is required.</div>
</body></html>"""
