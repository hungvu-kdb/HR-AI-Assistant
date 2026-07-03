"""
Scoring engine (spec §4).

For each ScoringCriterion, ask the configured LLM to verdict whether the
candidate's parsed CV data satisfies the (natural-language) criterion. Falls
back to a keyword-overlap heuristic when no LLM is configured, so the POC
still produces deterministic, explainable results offline.
"""
import json
import re
from typing import Any, Dict, List, Optional

from .. import models
from . import llm_client
from .settings_service import llm_is_enabled
from ..llm_defaults import DEFAULT_CONFIDENCE_THRESHOLD


def _candidate_summary(parsed_data: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "full_name": parsed_data.get("full_name", ""),
        "education": parsed_data.get("education", []),
        "certificates": parsed_data.get("certificates", []),
        "work_experience": parsed_data.get("work_experience", []),
        "skills": parsed_data.get("skills", []),
        "total_years_experience": parsed_data.get("total_years_experience", 0),
    }


def _heuristic_match(criterion_text: str, parsed_data: Dict[str, Any]) -> Dict[str, Any]:
    """Simple keyword-overlap fallback matcher."""
    haystack_parts = [
        parsed_data.get("full_name", ""),
        " ".join(parsed_data.get("certificates", [])),
        " ".join(
            f"{e.get('degree','')} {e.get('institution','')} {e.get('major','')}"
            for e in parsed_data.get("education", [])
        ),
        " ".join(
            f"{w.get('company','')} {w.get('title','')} {w.get('description','')}"
            for w in parsed_data.get("work_experience", [])
        ),
        " ".join(parsed_data.get("skills", [])),
        parsed_data.get("_raw_text_snippet", ""),
    ]
    haystack = " ".join(haystack_parts).lower()

    keywords = [w for w in re.findall(r"[a-zA-ZÀ-ỹ0-9]+", criterion_text.lower()) if len(w) > 2]
    if not keywords:
        return {"matched": False, "confidence": 0.0, "evidence": ""}

    hits = [kw for kw in keywords if kw in haystack]
    overlap = len(hits) / len(keywords)

    # Special-case: "years of experience" style criteria compare numerically.
    years_req = re.search(r"(\d+)\s*(year|năm)", criterion_text.lower())
    if years_req:
        required_years = int(years_req.group(1))
        candidate_years = parsed_data.get("total_years_experience", 0) or 0
        matched = candidate_years >= required_years
        confidence = 0.9 if matched else 0.3
        evidence = f"Candidate has {candidate_years} years of experience" if matched else ""
        return {"matched": matched, "confidence": confidence, "evidence": evidence}

    matched = overlap >= 0.5
    confidence = round(min(0.5 + overlap / 2, 0.95), 2) if matched else round(overlap * 0.5, 2)
    evidence = ", ".join(hits) if hits else ""
    return {"matched": matched, "confidence": confidence, "evidence": evidence}


def _llm_match(criterion_text: str, parsed_data: Dict[str, Any], settings: models.AppSettings) -> Dict[str, Any]:
    summary = _candidate_summary(parsed_data)
    prompt_template = settings.scoring_prompt or ""
    if "{criterion_text}" not in prompt_template or "{candidate_json}" not in prompt_template:
        prompt_template += (
            '\n\nCRITERION: "{criterion_text}"\n\nCANDIDATE DATA (JSON):\n{candidate_json}\n'
        )
    prompt = prompt_template.format(
        criterion_text=criterion_text,
        candidate_json=json.dumps(summary, ensure_ascii=False),
    )

    raw = llm_client.complete(settings, prompt, max_tokens=400)
    raw = re.sub(r"^```json|```$", "", raw, flags=re.MULTILINE).strip()
    try:
        data = json.loads(raw)
        return {
            "matched": bool(data.get("matched", False)),
            "confidence": float(data.get("confidence", 0.0)),
            "evidence": data.get("evidence", ""),
        }
    except (json.JSONDecodeError, ValueError, TypeError):
        return _heuristic_match(criterion_text, parsed_data)


def evaluate_criterion(
    criterion_text: str,
    parsed_data: Dict[str, Any],
    settings: Optional[models.AppSettings] = None,
) -> Dict[str, Any]:
    if settings is not None and llm_is_enabled(settings):
        try:
            return _llm_match(criterion_text, parsed_data, settings)
        except Exception:
            return _heuristic_match(criterion_text, parsed_data)
    return _heuristic_match(criterion_text, parsed_data)


def score_candidate(
    parsed_data: Dict[str, Any],
    criteria: List[Any],
    confidence_threshold: float = None,
    settings: Optional[models.AppSettings] = None,
) -> Dict[str, Any]:
    """
    criteria: list of ScoringCriterion ORM objects (id, criteria_text, score).
    Returns {"total_score": int, "breakdown": [ {..criterion breakdown..} ], "engine": str}
    """
    if confidence_threshold is None:
        if settings is not None and settings.confidence_threshold is not None:
            confidence_threshold = settings.confidence_threshold
        else:
            confidence_threshold = DEFAULT_CONFIDENCE_THRESHOLD

    using_llm = settings is not None and llm_is_enabled(settings)
    breakdown = []
    total_score = 0

    for criterion in criteria:
        verdict = evaluate_criterion(criterion.criteria_text, parsed_data, settings)
        confidence = verdict.get("confidence", 0.0)
        matched = bool(verdict.get("matched", False)) and confidence >= confidence_threshold
        score_awarded = criterion.score if matched else 0
        total_score += score_awarded

        breakdown.append(
            {
                "criterion_id": criterion.id,
                "criteria_text": criterion.criteria_text,
                "matched": matched,
                "confidence": confidence,
                "score_awarded": score_awarded,
                "evidence": verdict.get("evidence", ""),
            }
        )

    return {
        "total_score": total_score,
        "breakdown": breakdown,
        "engine": "llm" if using_llm else "heuristic",
    }
