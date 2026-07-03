# HR AI Assistant — POC

Implements the two core features from `Specs/HR_Assitant.md`:
1. Scoring Standards Admin (CRUD of Employee Types + Scoring Criteria)
2. CV Scoring Workflow (upload CV → select JD & standard → score → download)

## Stack
- Backend: FastAPI + SQLAlchemy + SQLite
- Frontend: React (Vite)
- CV parsing / criterion matching: Claude API (Anthropic) if `ANTHROPIC_API_KEY` is set,
  otherwise a deterministic heuristic fallback so the POC runs fully offline.
- Export: CSV (built-in) and XLSX (openpyxl)

## Setup

### Backend
```
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
# optionally set ANTHROPIC_API_KEY in .env for LLM-based parsing/scoring
uvicorn app.main:app --reload --port 8000
```
API docs at http://localhost:8000/docs

### Frontend
```
cd frontend
npm install
npm run dev
```
App at http://localhost:5173 (proxies /api to http://localhost:8000)

## Pages
- **Scoring Standards** — CRUD for employee types + scoring criteria (Feature A).
- **CV Scoring & Export** — upload CV(s), pick JD + standard, run scoring, view
  per-criterion breakdown, download CSV/XLSX (Feature B).
- **LLM Config** — choose provider (Anthropic / OpenAI-compatible / none), set the
  API key, model, base URL, confidence threshold, and edit the CV-extraction and
  criterion-scoring prompts. "Test Connection" verifies credentials live.

## LLM configuration
LLM settings are stored in the database and editable from the **LLM Config** page
at runtime — no restart or `.env` edit needed. On first run the settings row is
seeded from `.env` (if `ANTHROPIC_API_KEY` is present) otherwise defaults to the
offline heuristic engine. The API key is write-only: it is never returned by the
API (the UI only shows whether a key is stored).

Prompt placeholders:
- Extraction prompt must contain `{cv_text}`.
- Scoring prompt must contain `{criterion_text}` and `{candidate_json}`.

If the configured LLM call fails at runtime, the app falls back to the heuristic
engine so scoring always returns a result.

## Notes / Assumptions (see spec §10)
- JD API is stubbed with `backend/app/data/jd_mock.json` (3 sample JDs). Swap
  `services/jd_service.py` for a real HTTP client once the actual JD API contract
  is confirmed.
- Confidence threshold for criterion matching defaults to 0.6, editable on the
  LLM Config page (or per-request in the score API).
- Seed data (Finance / IT employee types + example criteria from spec §3.1) is
  inserted automatically on first run.
- No auth — out of scope per spec §10/§11 for this POC.
- CORS is wide open (`allow_origins=["*"]`) for local POC convenience only;
  restrict this before any shared/production deployment.
