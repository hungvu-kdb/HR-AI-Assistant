"""
JD retrieval endpoints. Spec §5.1. Stubbed via services/jd_service.py.
"""
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import schemas
from ..database import get_db
from ..services import jd_service

router = APIRouter(prefix="/api/jd", tags=["jd"])


@router.get("", response_model=List[schemas.JDOut])
def list_jds(db: Session = Depends(get_db)):
    return jd_service.list_jds(db)


@router.get("/{jd_id}", response_model=schemas.JDOut)
def get_jd(jd_id: str, db: Session = Depends(get_db)):
    jd = jd_service.get_jd(db, jd_id)
    if not jd:
        raise HTTPException(status_code=404, detail="JD not found")
    return jd
