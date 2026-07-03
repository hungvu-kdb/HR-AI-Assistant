"""
CV parsing service.

Extracts raw text from PDF/DOCX (Vietnamese-friendly, UTF-8) and produces a
structured candidate profile. Uses the configured LLM (see settings_service)
for extraction when enabled; otherwise falls back to a lightweight heuristic
extractor so the POC still runs end-to-end offline.
"""
import json
import os
import re
from typing import Any, Dict, Optional

import docx
from pypdf import PdfReader

from .. import models
from . import llm_client
from .settings_service import llm_is_enabled


def extract_text_from_file(file_path: str) -> str:
    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".pdf":
        reader = PdfReader(file_path)
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    if ext == ".docx":
        document = docx.Document(file_path)
        return "\n".join(p.text for p in document.paragraphs)
    raise ValueError(f"Unsupported file extension: {ext}")


def _empty_profile() -> Dict[str, Any]:
    return {
        "full_name": "",
        "email": "",
        "phone": "",
        "education": [],
        "certificates": [],
        "work_experience": [],
        "skills": [],
        "total_years_experience": 0,
    }


def _heuristic_extract(text: str) -> Dict[str, Any]:
    """Best-effort regex-based fallback when no LLM is configured."""
    profile = _empty_profile()

    email_match = re.search(r"[\w\.\-]+@[\w\.\-]+\.\w+", text)
    if email_match:
        profile["email"] = email_match.group(0)

    phone_match = re.search(r"(\+?\d[\d\s\.\-]{7,}\d)", text)
    if phone_match:
        profile["phone"] = phone_match.group(0).strip()

    lines = [l.strip() for l in text.splitlines() if l.strip()]
    if lines:
        profile["full_name"] = lines[0][:80]

    lower = text.lower()
    for cert_kw in ["toeic", "ielts", "toefl", "certificate", "chứng chỉ", "chung chi"]:
        if cert_kw in lower:
            profile["certificates"].append(cert_kw.upper())

    years_match = re.search(r"(\d+)\s*(years|năm)", lower)
    if years_match:
        try:
            profile["total_years_experience"] = int(years_match.group(1))
        except ValueError:
            pass

    profile["work_experience"] = []
    profile["skills"] = []
    profile["_raw_text_snippet"] = text[:2000]
    return profile


def _llm_extract(text: str, settings: models.AppSettings) -> Dict[str, Any]:
    prompt_template = settings.extraction_prompt or ""
    if "{cv_text}" not in prompt_template:
        prompt_template += "\n\nCV TEXT:\n---\n{cv_text}\n---\n"
    prompt = prompt_template.format(cv_text=text[:12000])

    raw = llm_client.complete(settings, prompt, max_tokens=1500)
    raw = re.sub(r"^```json|```$", "", raw, flags=re.MULTILINE).strip()
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        data = _heuristic_extract(text)
    profile = _empty_profile()
    profile.update({k: data.get(k, profile[k]) for k in profile})
    profile["_raw_text_snippet"] = text[:2000]
    return profile


def parse_cv(file_path: str, settings: Optional[models.AppSettings] = None) -> Dict[str, Any]:
    text = extract_text_from_file(file_path)
    if not text.strip():
        profile = _empty_profile()
        profile["_raw_text_snippet"] = ""
        return profile

    if settings is not None and llm_is_enabled(settings):
        try:
            return _llm_extract(text, settings)
        except Exception:
            # Fall back gracefully if the LLM call fails (POC resilience).
            return _heuristic_extract(text)
    return _heuristic_extract(text)
