"""
JD (Job Description) service.

Stubs the external JD API contract described in spec §5.1:
  GET /jd/{id}
  GET /jd

Backed by a local mock JSON file for the POC. Swap `_load_jd_data` with a real
HTTP client call once the actual JD API contract is confirmed.
"""
import json
import os
from typing import List, Optional

from sqlalchemy.orm import Session

from .. import models

_JD_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "jd_mock.json")


def _load_jd_data() -> List[dict]:
    with open(_JD_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def _resolve_employee_type_id(db: Session, employee_type_name: Optional[str]) -> Optional[str]:
    if not employee_type_name:
        return None
    et = (
        db.query(models.EmployeeType)
        .filter(models.EmployeeType.name == employee_type_name)
        .first()
    )
    return et.id if et else None


def list_jds(db: Session) -> List[dict]:
    jds = _load_jd_data()
    result = []
    for jd in jds:
        et_id = _resolve_employee_type_id(db, jd.get("employee_type_name"))
        result.append(
            {
                "id": jd["id"],
                "title": jd["title"],
                "raw_content": jd["raw_content"],
                "employee_type_id": et_id,
                "employee_type_name": jd.get("employee_type_name"),
            }
        )
    return result


def get_jd(db: Session, jd_id: str) -> Optional[dict]:
    for jd in list_jds(db):
        if jd["id"] == jd_id:
            return jd
    return None
