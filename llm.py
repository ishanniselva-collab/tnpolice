"""Optional local language model.

Ollama on http://localhost:11434 is never required. The probe is a localhost
socket check with a short timeout, cached for a minute, and every failure falls
back to the rules-based output that is seeded in the database.
"""
import socket
import time
from urllib.parse import urlparse

from .config import LLM_ENDPOINT, LLM_MODEL

_cache = {"checked_at": 0.0, "reachable": False}
_TTL_SECONDS = 60


def probe(timeout: float = 0.25) -> bool:
    now = time.time()
    if now - _cache["checked_at"] < _TTL_SECONDS:
        return _cache["reachable"]
    reachable = False
    try:
        parsed = urlparse(LLM_ENDPOINT)
        host = parsed.hostname or "localhost"
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        with socket.create_connection((host, port), timeout=timeout):
            reachable = True
    except OSError:
        reachable = False
    _cache.update({"checked_at": now, "reachable": reachable})
    return reachable


def status() -> dict:
    up = probe()
    return {
        "endpoint": LLM_ENDPOINT,
        "model": LLM_MODEL,
        "required": False,
        "reachable": up,
        "status": "available" if up else "not running · rules-based fallback active",
    }
