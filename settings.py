"""Settings: weights, risk bands and blacklist sources. Admin writes only."""
import json

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..config import BANNER, DEMO_MODE, LLM_ENDPOINT, LLM_MODEL
from ..db import audit, get_db, get_setting, now_iso, rows
from ..scoring import DEFAULT_BANDS, DEFAULT_WEIGHTS, recompute_scores
from ..security import admin, require_role
from .. import llm

router = APIRouter(tags=["settings"])

both_roles = require_role("officer", "admin", action="read settings")
CATEGORIES = ("domain", "content", "payment", "intel")
BAND_NAMES = ("LOW", "MEDIUM", "HIGH", "CRITICAL")


class SettingsIn(BaseModel):
    weights: dict | None = None
    risk_bands: list | None = None
    blacklist_sources: list | None = None
    demo_mode: bool | None = None


def _stored(conn, key, default):
    raw = get_setting(conn, key)
    if raw is None:
        return default
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        return raw


def payload(conn) -> dict:
    weights = _stored(conn, "weights", dict(DEFAULT_WEIGHTS))
    bands = _stored(conn, "risk_bands", [dict(b) for b in DEFAULT_BANDS])
    sources = _stored(conn, "blacklist_sources", [])
    demo_mode = _stored(conn, "demo_mode", DEMO_MODE)
    model = llm.status()
    catalogue = rows(conn, "SELECT category, COUNT(*) AS flags, SUM(default_weight) AS weight "
                           "FROM red_flags GROUP BY category")
    return {
        "demo_mode": demo_mode,
        "demo_indicator": "Demo data" if demo_mode else "Live data",
        "banner": _stored(conn, "banner", BANNER),
        "weights": weights,
        "risk_bands": bands,
        "blacklist_sources": sources,
        "model": {"name": _stored(conn, "model_name", LLM_MODEL),
                  "endpoint": LLM_ENDPOINT, "required": False,
                  "reachable": model["reachable"], "status": model["status"]},
        "score_denominator": _stored(conn, "score_denominator", "all_criteria"),
        "catalogue": catalogue,
        "roles": {
            "officer": ["complaints", "cases", "domains", "graph", "notices", "monitoring",
                        "alerts", "verifications", "audit read"],
            "admin": ["settings write", "audit export"],
        },
        "updated_at": get_setting(conn, "updated_at"),
    }


def validate(payload_in: SettingsIn) -> None:
    if payload_in.weights is not None:
        if not isinstance(payload_in.weights, dict):
            raise HTTPException(status_code=422, detail="weights must be an object")
        for key, value in payload_in.weights.items():
            if key not in CATEGORIES:
                raise HTTPException(status_code=422, detail=f"unknown weight category: {key}")
            if not isinstance(value, int) or not 1 <= value <= 20:
                raise HTTPException(status_code=422,
                                    detail=f"weight for {key} must be an integer from 1 to 20")
    if payload_in.risk_bands is not None:
        bands = payload_in.risk_bands
        if not isinstance(bands, list) or not bands:
            raise HTTPException(status_code=422, detail="risk_bands must be a non-empty list")
        seen = set()
        for band in bands:
            if not isinstance(band, dict) or not {"band", "from", "to"} <= set(band):
                raise HTTPException(status_code=422, detail="each band needs band, from and to")
            if band["band"] not in BAND_NAMES:
                raise HTTPException(status_code=422, detail=f"unknown band name: {band['band']}")
            if not (isinstance(band["from"], int) and isinstance(band["to"], int)):
                raise HTTPException(status_code=422, detail="band bounds must be integers")
            if band["from"] >= band["to"]:
                raise HTTPException(status_code=422, detail="band from must be below to")
            seen.add(band["band"])
        if seen != set(BAND_NAMES):
            raise HTTPException(status_code=422,
                                detail="all four bands (LOW, MEDIUM, HIGH, CRITICAL) are required")
    if payload_in.blacklist_sources is not None:
        if not isinstance(payload_in.blacklist_sources, list):
            raise HTTPException(status_code=422, detail="blacklist_sources must be a list")
        for source in payload_in.blacklist_sources:
            if not isinstance(source, dict) or "source" not in source:
                raise HTTPException(status_code=422,
                                    detail="each blacklist source needs at least a source name")


@router.get("/settings")
def get_settings(user: dict = Depends(both_roles), conn=Depends(get_db)):
    return payload(conn)


@router.put("/settings")
def put_settings(changes: SettingsIn, user: dict = Depends(admin("write settings")),
                 conn=Depends(get_db)):
    validate(changes)
    stamp = now_iso()
    before = payload(conn)
    touched = []
    for key in ("weights", "risk_bands", "blacklist_sources", "demo_mode"):
        value = getattr(changes, key)
        if value is None:
            continue
        conn.execute(
            "INSERT INTO settings (key, value, updated_at, updated_by) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value, "
            "updated_at = excluded.updated_at, updated_by = excluded.updated_by",
            (key, json.dumps(value), stamp, user["email"]))
        touched.append(key)
    if not touched:
        raise HTTPException(status_code=422, detail="Nothing to change.")
    conn.execute("INSERT INTO settings (key, value, updated_at, updated_by) VALUES ('updated_at', ?, ?, ?) "
                 "ON CONFLICT(key) DO UPDATE SET value = excluded.value, "
                 "updated_at = excluded.updated_at, updated_by = excluded.updated_by",
                 (json.dumps(stamp), stamp, user["email"]))
    summary = recompute_scores(conn)
    detail_bits = []
    if "weights" in touched:
        detail_bits.append("weights " + json.dumps(changes.weights, sort_keys=True))
    if "risk_bands" in touched:
        detail_bits.append("risk bands " + json.dumps(changes.risk_bands))
    if "blacklist_sources" in touched:
        detail_bits.append(f"{len(changes.blacklist_sources)} blacklist sources")
    if "demo_mode" in touched:
        detail_bits.append(f"demo_mode {changes.demo_mode}")
    audit(conn, user["email"], user["role"], "Edited settings", ",".join(touched),
          "; ".join(detail_bits))
    conn.commit()
    after = payload(conn)
    return {"settings": after, "changed": touched, "scores": summary,
            "previous": {"weights": before["weights"], "risk_bands": before["risk_bands"]}}
