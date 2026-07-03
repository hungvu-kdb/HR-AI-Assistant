"""
Feature A — Scoring Standard Management (CRUD). Spec §3.1.
"""
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from .. import models, schemas
from ..database import get_db

router = APIRouter(prefix="/api/employee-types", tags=["scoring-standards"])


@router.get("", response_model=List[schemas.EmployeeTypeWithCriteria])
def list_employee_types(db: Session = Depends(get_db)):
    return (
        db.query(models.EmployeeType)
        .options(joinedload(models.EmployeeType.criteria))
        .order_by(models.EmployeeType.name)
        .all()
    )


@router.post("", response_model=schemas.EmployeeTypeOut, status_code=201)
def create_employee_type(payload: schemas.EmployeeTypeCreate, db: Session = Depends(get_db)):
    existing = db.query(models.EmployeeType).filter(models.EmployeeType.name == payload.name).first()
    if existing:
        raise HTTPException(status_code=400, detail="Employee type already exists")
    et = models.EmployeeType(name=payload.name)
    db.add(et)
    db.commit()
    db.refresh(et)
    return et


@router.delete("/{employee_type_id}", status_code=204)
def delete_employee_type(employee_type_id: str, db: Session = Depends(get_db)):
    et = db.query(models.EmployeeType).filter(models.EmployeeType.id == employee_type_id).first()
    if not et:
        raise HTTPException(status_code=404, detail="Employee type not found")
    db.delete(et)
    db.commit()
    return None


@router.get("/{employee_type_id}/criteria", response_model=List[schemas.ScoringCriterionOut])
def list_criteria(employee_type_id: str, db: Session = Depends(get_db)):
    et = db.query(models.EmployeeType).filter(models.EmployeeType.id == employee_type_id).first()
    if not et:
        raise HTTPException(status_code=404, detail="Employee type not found")
    return (
        db.query(models.ScoringCriterion)
        .filter(models.ScoringCriterion.employee_type_id == employee_type_id)
        .all()
    )


@router.post(
    "/{employee_type_id}/criteria",
    response_model=schemas.CriterionCreateResponse,
    status_code=201,
)
def create_criterion(
    employee_type_id: str,
    payload: schemas.ScoringCriterionBase,
    db: Session = Depends(get_db),
):
    et = db.query(models.EmployeeType).filter(models.EmployeeType.id == employee_type_id).first()
    if not et:
        raise HTTPException(status_code=404, detail="Employee type not found")

    warning = None
    duplicate = (
        db.query(models.ScoringCriterion)
        .filter(
            models.ScoringCriterion.employee_type_id == employee_type_id,
            models.ScoringCriterion.criteria_text.ilike(payload.criteria_text),
        )
        .first()
    )
    if duplicate:
        # Spec: warn, don't hard-block duplicate criteria text.
        warning = "A criterion with this text already exists for this employee type."

    criterion = models.ScoringCriterion(
        employee_type_id=employee_type_id,
        criteria_text=payload.criteria_text,
        score=payload.score,
    )
    db.add(criterion)
    db.commit()
    db.refresh(criterion)
    return schemas.CriterionCreateResponse(criterion=criterion, warning=warning)


@router.put("/criteria/{criterion_id}", response_model=schemas.ScoringCriterionOut)
def update_criterion(
    criterion_id: str,
    payload: schemas.ScoringCriterionUpdate,
    db: Session = Depends(get_db),
):
    criterion = db.query(models.ScoringCriterion).filter(models.ScoringCriterion.id == criterion_id).first()
    if not criterion:
        raise HTTPException(status_code=404, detail="Criterion not found")

    if payload.criteria_text is not None:
        if not payload.criteria_text.strip():
            raise HTTPException(status_code=422, detail="criteria_text must not be empty")
        criterion.criteria_text = payload.criteria_text.strip()
    if payload.score is not None:
        if payload.score <= 0:
            raise HTTPException(status_code=422, detail="score must be a positive integer")
        criterion.score = payload.score

    db.commit()
    db.refresh(criterion)
    return criterion


@router.delete("/criteria/{criterion_id}", status_code=204)
def delete_criterion(criterion_id: str, db: Session = Depends(get_db)):
    criterion = db.query(models.ScoringCriterion).filter(models.ScoringCriterion.id == criterion_id).first()
    if not criterion:
        raise HTTPException(status_code=404, detail="Criterion not found")
    db.delete(criterion)
    db.commit()
    return None
