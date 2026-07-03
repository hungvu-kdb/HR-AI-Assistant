"""
Export service (spec §3.2 step 6, §3.3).

Produces a consolidated multi-candidate CSV/XLSX report: one summary row per
candidate plus a detail sheet/section with the per-criterion breakdown.
"""
import csv
import io
from typing import List

from openpyxl import Workbook

from .. import models


def _flatten_result(result: models.ScoreResult) -> dict:
    candidate = result.candidate
    return {
        "candidate_id": result.candidate_id,
        "candidate_name": (candidate.parsed_data or {}).get("full_name", "") if candidate else "",
        "file_name": candidate.file_name if candidate else "",
        "jd_id": result.jd_id,
        "jd_title": result.jd_title or "",
        "total_score": result.total_score,
        "generated_at": result.generated_at.isoformat(),
    }


def export_csv(results: List[models.ScoreResult]) -> bytes:
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        ["Candidate ID", "Candidate Name", "File Name", "JD ID", "JD Title", "Total Score", "Generated At"]
    )
    for r in results:
        row = _flatten_result(r)
        writer.writerow(
            [
                row["candidate_id"],
                row["candidate_name"],
                row["file_name"],
                row["jd_id"],
                row["jd_title"],
                row["total_score"],
                row["generated_at"],
            ]
        )

    writer.writerow([])
    writer.writerow(["--- Per-Criterion Breakdown ---"])
    writer.writerow(
        ["Candidate Name", "Criterion", "Matched", "Confidence", "Score Awarded", "Evidence"]
    )
    for r in results:
        candidate_name = (r.candidate.parsed_data or {}).get("full_name", "") if r.candidate else ""
        for item in r.criteria_breakdown or []:
            writer.writerow(
                [
                    candidate_name,
                    item.get("criteria_text", ""),
                    item.get("matched", False),
                    item.get("confidence", 0),
                    item.get("score_awarded", 0),
                    item.get("evidence", ""),
                ]
            )

    return output.getvalue().encode("utf-8-sig")  # BOM for Excel/Vietnamese diacritics


def export_xlsx(results: List[models.ScoreResult]) -> bytes:
    wb = Workbook()
    summary_ws = wb.active
    summary_ws.title = "Summary"
    summary_ws.append(
        ["Candidate ID", "Candidate Name", "File Name", "JD ID", "JD Title", "Total Score", "Generated At"]
    )
    for r in results:
        row = _flatten_result(r)
        summary_ws.append(
            [
                row["candidate_id"],
                row["candidate_name"],
                row["file_name"],
                row["jd_id"],
                row["jd_title"],
                row["total_score"],
                row["generated_at"],
            ]
        )

    detail_ws = wb.create_sheet("Breakdown")
    detail_ws.append(["Candidate Name", "Criterion", "Matched", "Confidence", "Score Awarded", "Evidence"])
    for r in results:
        candidate_name = (r.candidate.parsed_data or {}).get("full_name", "") if r.candidate else ""
        for item in r.criteria_breakdown or []:
            detail_ws.append(
                [
                    candidate_name,
                    item.get("criteria_text", ""),
                    item.get("matched", False),
                    item.get("confidence", 0),
                    item.get("score_awarded", 0),
                    item.get("evidence", ""),
                ]
            )

    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()
