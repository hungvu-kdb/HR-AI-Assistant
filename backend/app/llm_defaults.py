"""
Default LLM prompts and settings. Kept in one place so both the settings
seeder and the parsing/scoring services share the same baseline.

Prompt placeholders:
  - EXTRACTION prompt must contain "{cv_text}".
  - SCORING prompt must contain "{criterion_text}" and "{candidate_json}".
"""

DEFAULT_EXTRACTION_PROMPT = """You are an expert HR assistant. Extract structured information from the
following CV text (the CV may be written in Vietnamese). Return ONLY valid JSON matching this schema:

{{
  "full_name": string,
  "email": string,
  "phone": string,
  "education": [{{"degree": string, "institution": string, "major": string}}],
  "certificates": [string],
  "work_experience": [{{"company": string, "title": string, "duration": string, "description": string}}],
  "skills": [string],
  "total_years_experience": number
}}

If a field is unknown, use an empty string, empty list, or 0. Do not add commentary.

CV TEXT:
---
{cv_text}
---
"""

DEFAULT_SCORING_PROMPT = """You are an HR scoring assistant. Decide whether the candidate satisfies the
following criterion, based ONLY on the candidate data provided. Respond with ONLY valid JSON:

{{
  "matched": true|false,
  "confidence": number between 0 and 1,
  "evidence": "short quote or explanation from the candidate data, or empty string"
}}

CRITERION: "{criterion_text}"

CANDIDATE DATA (JSON):
{candidate_json}
"""

DEFAULT_PROVIDER = "anthropic"
DEFAULT_ANTHROPIC_MODEL = "claude-3-5-haiku-20241022"
DEFAULT_OPENAI_MODEL = "gpt-4o-mini"
DEFAULT_OPENAI_BASE_URL = "https://api.openai.com/v1"
DEFAULT_OLLAMA_MODEL = "llama3.1"
DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434/v1"
DEFAULT_CONFIDENCE_THRESHOLD = 0.6
