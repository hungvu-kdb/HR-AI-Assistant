"""
Seeds example data from spec §3.1 so the POC has data to demo immediately.
Idempotent: only seeds when the employee_types table is empty.
"""
from .database import SessionLocal
from . import models

SEED_DATA = [
    {
        "name": "Finance",
        "criteria": [
            ("Holds an English language certificate", 40),
            ("Holds a Master's degree", 40),
        ],
    },
    {
        "name": "IT",
        "criteria": [
            ("Holds an English language certificate", 30),
            ("Has 3 years of relevant work experience", 40),
        ],
    },
]


def seed_default_data():
    db = SessionLocal()
    try:
        if db.query(models.EmployeeType).count() > 0:
            return
        for entry in SEED_DATA:
            et = models.EmployeeType(name=entry["name"])
            db.add(et)
            db.flush()
            for text, score in entry["criteria"]:
                db.add(
                    models.ScoringCriterion(
                        employee_type_id=et.id, criteria_text=text, score=score
                    )
                )
        db.commit()
    finally:
        db.close()
