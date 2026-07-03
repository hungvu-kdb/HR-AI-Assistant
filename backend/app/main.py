from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import models
from .database import Base, engine
from .routers import scoring_standards, jd, candidates, settings
from .seed import seed_default_data

Base.metadata.create_all(bind=engine)
seed_default_data()

app = FastAPI(title="HR AI Assistant POC", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # POC only — restrict before any real deployment.
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(scoring_standards.router)
app.include_router(jd.router)
app.include_router(candidates.router)
app.include_router(settings.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}
