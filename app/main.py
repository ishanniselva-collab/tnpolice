"""FastAPI application for the Cyber Patrolling Workbench (local demo).

Run it with:  uvicorn app.main:app --reload --port 8000
Everything is local: SQLite on disk, no cloud service, no external API.
"""
import json
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import llm
from .config import BANNER, CORS_ORIGINS, DEMO_MODE, SERVICE_NAME, VERSION
from .db import connect, get_setting, init_db
from .routers import (audit, auth, cases, complaints, domains, exports, graph, monitoring,
                      notices, settings, upload, verifications)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Cyber Patrolling Workbench API", version=VERSION, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)

for module in (auth, upload, complaints, cases, domains, graph, notices, monitoring, audit,
               settings, verifications, exports):
    app.include_router(module.router, prefix="/api")


def counts() -> dict:
    conn = connect()
    try:
        tables = ("complaints", "indicators", "cases", "case_members", "domains", "evidence",
                  "domain_intel", "blacklist_entries", "payment_findings", "red_flags",
                  "domain_red_flags", "scores", "classifications", "verifications", "notices",
                  "monitoring_runs", "alerts", "audit_log", "users")
        out = {}
        for table in tables:
            out[table] = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        demo = get_setting(conn, "demo_mode")
        return {"counts": out, "demo_mode": DEMO_MODE if demo is None else json.loads(demo)}
    finally:
        conn.close()


@app.get("/api/health")
def health():
    state = counts()
    return {
        "status": "ok",
        "service": SERVICE_NAME,
        "version": VERSION,
        "demo_mode": state["demo_mode"],
        "demo_indicator": "Demo data" if state["demo_mode"] else "Live data",
        "banner": BANNER,
        "database": {"engine": "sqlite", "file": "data/workbench.db", "cloud": False},
        "llm": llm.status(),
        "network": {"external_calls": False},
        "seeded": state["counts"]["complaints"] > 0,
        "counts": state["counts"],
    }


@app.get("/")
def root():
    return {"service": SERVICE_NAME, "version": VERSION, "docs": "/docs", "health": "/api/health",
            "banner": BANNER}
