"""Red-flag scoring.

The percentage is the weight of the flags that fired divided by the weight of
the whole catalogue, which is the formula the front-end mock already uses. The
risk band comes from the bands stored in settings, so an admin can change both
weights and bands without touching code.
"""
import json

from .db import get_setting, now_iso, rows

DEFAULT_WEIGHTS = {"domain": 8, "content": 5, "payment": 7, "intel": 6}
DEFAULT_BANDS = [
    {"band": "LOW", "from": 0, "to": 30},
    {"band": "MEDIUM", "from": 30, "to": 55},
    {"band": "HIGH", "from": 55, "to": 80},
    {"band": "CRITICAL", "from": 80, "to": 100},
]


def weights(conn) -> dict:
    raw = get_setting(conn, "weights")
    return json.loads(raw) if raw else dict(DEFAULT_WEIGHTS)


def bands(conn) -> list:
    raw = get_setting(conn, "risk_bands")
    return json.loads(raw) if raw else [dict(b) for b in DEFAULT_BANDS]


def band_for(pct: int, band_list: list) -> str:
    for b in sorted(band_list, key=lambda x: x["from"]):
        if b["from"] <= pct < b["to"]:
            return b["band"]
    return band_list[-1]["band"] if band_list else "LOW"


def sync_weights(conn) -> None:
    """Push the category weights from settings onto every flag."""
    for category, weight in weights(conn).items():
        conn.execute("UPDATE red_flags SET default_weight = ? WHERE category = ?",
                     (int(weight), category))
    conn.execute(
        "UPDATE domain_red_flags SET weight = "
        "(SELECT default_weight FROM red_flags WHERE red_flags.id = domain_red_flags.flag_id)"
    )


def recompute_scores(conn) -> dict:
    """Recompute every domain score from the flag catalogue and settings."""
    sync_weights(conn)
    catalogue = rows(conn, "SELECT default_weight FROM red_flags")
    total_weight = sum(r["default_weight"] for r in catalogue)
    criteria = len(catalogue)
    band_list = bands(conn)
    scored_at = now_iso()
    for d in rows(conn, "SELECT domain FROM domains"):
        fired = rows(conn,
                     "SELECT weight FROM domain_red_flags WHERE domain = ? AND fired = 1",
                     (d["domain"],))
        fired_weight = sum(r["weight"] for r in fired)
        pct = round(fired_weight / total_weight * 100) if total_weight else 0
        conn.execute(
            "INSERT INTO scores (domain, red_flag_count, applicable_criteria, weighted_score,"
            " applicable_weight, risk_percentage, risk_level, scored_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)"
            " ON CONFLICT(domain) DO UPDATE SET red_flag_count = excluded.red_flag_count,"
            " applicable_criteria = excluded.applicable_criteria,"
            " weighted_score = excluded.weighted_score,"
            " applicable_weight = excluded.applicable_weight,"
            " risk_percentage = excluded.risk_percentage,"
            " risk_level = excluded.risk_level, scored_at = excluded.scored_at",
            (d["domain"], len(fired), criteria, fired_weight, total_weight, pct,
             band_for(pct, band_list), scored_at),
        )
    return {"domains_scored": len(rows(conn, "SELECT domain FROM domains")),
            "applicable_criteria": criteria, "applicable_weight": total_weight,
            "scored_at": scored_at}
