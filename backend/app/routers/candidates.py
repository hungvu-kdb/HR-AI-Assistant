"""
Feature B — CV Scoring Workflow. Spec §3.2, §3.3, §6 (file limits).
"""
import os
import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session, joinedload
import io

from .. import models, schemas
from ..config import UPLOAD_DIR, ALLOWED_EXTENSIONS, MAX_UPLOAD_SIZE_MB
from ..database import get_db
from ..services import cv_parser, jd_service, scoring_engine, export_service, settings_service

router = APIRouter(prefix="/api/candidates", tags=["candidates"])

MAX_UPLOAD_BYTES = MAX_UPLOAD_SIZE_MB * 1024 * 1024


@router.post("/upload", response_model=List[schemas.CandidateOut], status_code=201)
async def upload_cvs(files: List[UploadFile] = File(...), db: Session = Depends(get_db)):
    settings = settings_service.get_active_connection(db)
    created = []
    for upload in files:
        ext = os.path.splitext(upload.filename or "")[1].lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=422,
                detail=f"Unsupported file type '{ext}' for {upload.filename}. Allowed: PDF, DOCX.",
            )

        contents = await upload.read()
        if len(contents) > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"File {upload.filename} exceeds {MAX_UPLOAD_SIZE_MB}MB limit.",
            )

        stored_name = f"{uuid.uuid4()}{ext}"
        file_path = os.path.join(UPLOAD_DIR, stored_name)
        with open(file_path, "wb") as f:
            f.write(contents)

        try:
            parsed_data = cv_parser.parse_cv(file_path, settings)
        except Exception as e:
            raise HTTPException(status_code=422, detail=f"Failed to parse {upload.filename}: {e}")

        candidate = models.Candidate(
            file_name=upload.filename,
            file_path=file_path,
            language="vi",
            parsed_data=parsed_data,
        )
        db.add(candidate)
        db.commit()
        db.refresh(candidate)
        created.append(candidate)

    return created


@router.get("", response_model=List[schemas.CandidateOut])
def list_candidates(db: Session = Depends(get_db)):
    return db.query(models.Candidate).order_by(models.Candidate.uploaded_at.desc()).all()


@router.post("/score", response_model=List[schemas.ScoreResultOut])
def run_scoring(payload: schemas.ScoringRunRequest, db: Session = Depends(get_db)):
    employee_type = (
        db.query(models.EmployeeType)
        .filter(models.EmployeeType.id == payload.employee_type_id)
        .first()
    )
    if not employee_type:
        raise HTTPException(status_code=404, detail="Employee type not found")

    criteria = (
        db.query(models.ScoringCriterion)
        .filter(models.ScoringCriterion.employee_type_id == payload.employee_type_id)
        .all()
    )
    if not criteria:
        raise HTTPException(status_code=400, detail="Selected employee type has no scoring criteria")

    jd = jd_service.get_jd(db, payload.jd_id)
    if not jd:
        raise HTTPException(status_code=404, detail="JD not found")

    settings = settings_service.get_active_connection(db)

    results = []
    for candidate_id in payload.candidate_ids:
        candidate = db.query(models.Candidate).filter(models.Candidate.id == candidate_id).first()
        if not candidate:
            raise HTTPException(status_code=404, detail=f"Candidate {candidate_id} not found")

        outcome = scoring_engine.score_candidate(
            candidate.parsed_data or {},
            criteria,
            payload.confidence_threshold,
            settings,
        )

        score_result = models.ScoreResult(
            candidate_id=candidate.id,
            jd_id=jd["id"],
            jd_title=jd["title"],
            employee_type_id=employee_type.id,
            total_score=outcome["total_score"],
            criteria_breakdown=outcome["breakdown"],
        )
        db.add(score_result)
        db.commit()
        db.refresh(score_result)

        results.append(
            schemas.ScoreResultOut(
                id=score_result.id,
                candidate_id=candidate.id,
                candidate_name=(candidate.parsed_data or {}).get("full_name", "") or candidate.file_name,
                jd_id=jd["id"],
                jd_title=jd["title"],
                employee_type_id=employee_type.id,
                total_score=score_result.total_score,
                criteria_breakdown=outcome["breakdown"],
                generated_at=score_result.generated_at,
            )
        )

    return results


@router.get("/results", response_model=List[schemas.ScoreResultOut])
def list_results(db: Session = Depends(get_db)):
    results = (
        db.query(models.ScoreResult)
        .options(joinedload(models.ScoreResult.candidate))
        .order_by(models.ScoreResult.generated_at.desc())
        .all()
    )
    out = []
    for r in results:
        candidate_name = (r.candidate.parsed_data or {}).get("full_name", "") if r.candidate else ""
        out.append(
            schemas.ScoreResultOut(
                id=r.id,
                candidate_id=r.candidate_id,
                candidate_name=candidate_name or (r.candidate.file_name if r.candidate else ""),
                jd_id=r.jd_id,
                jd_title=r.jd_title,
                employee_type_id=r.employee_type_id,
                total_score=r.total_score,
                criteria_breakdown=r.criteria_breakdown or [],
                generated_at=r.generated_at,
            )
        )
    return out


@router.get("/results/export")
def export_results(format: str = "csv", db: Session = Depends(get_db)):
    results = (
        db.query(models.ScoreResult)
        .options(joinedload(models.ScoreResult.candidate))
        .order_by(models.ScoreResult.generated_at.desc())
        .all()
    )
    if not results:
        raise HTTPException(status_code=404, detail="No score results to export")

    if format == "xlsx":
        content = export_service.export_xlsx(results)
        media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        filename = "hr_scoring_results.xlsx"
    else:
        content = export_service.export_csv(results)
        media_type = "text/csv"
        filename = "hr_scoring_results.csv"

    return StreamingResponse(
        io.BytesIO(content),
        media_type=media_type,
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
