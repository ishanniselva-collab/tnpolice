"""Password hashing, session tokens and role enforcement."""
import secrets
from datetime import datetime, timedelta

import bcrypt
from fastapi import Depends, HTTPException, Request

from .config import TOKEN_TTL_HOURS
from .db import IST, audit, get_db, now_iso


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def new_token() -> str:
    return secrets.token_urlsafe(32)


def current_user(request: Request, conn=Depends(get_db)) -> dict:
    header = request.headers.get("authorization", "")
    if not header.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Sign-in required.")
    token = header.split(" ", 1)[1].strip()
    session = conn.execute(
        "SELECT s.token, s.expires_at, u.id, u.email, u.name, u.role "
        "FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token = ?",
        (token,),
    ).fetchone()
    if session is None:
        audit(conn, "anonymous", None, "Blocked action", request.url.path,
              "unknown session token · 401", "denied")
        conn.commit()
        raise HTTPException(status_code=401, detail="Session not recognised. Sign in again.")
    expires = datetime.fromisoformat(session["expires_at"])
    if expires <= datetime.now(IST):
        conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
        audit(conn, session["email"], session["role"], "Blocked action", request.url.path,
              "expired session · 401", "denied")
        conn.commit()
        raise HTTPException(status_code=401, detail="Session expired. Sign in again.")
    return {"id": session["id"], "email": session["email"], "name": session["name"],
            "role": session["role"], "token": token}


def create_session(conn, user) -> str:
    token = new_token()
    created = datetime.now(IST)
    conn.execute(
        "INSERT INTO sessions (token, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
        (token, user["id"], created.isoformat(timespec="seconds"),
         (created + timedelta(hours=TOKEN_TTL_HOURS)).isoformat(timespec="seconds")),
    )
    return token


def require_role(*roles: str, action: str = ""):
    """Dependency factory. A refused action is written to audit_log."""

    def dependency(request: Request, user: dict = Depends(current_user),
                   conn=Depends(get_db)) -> dict:
        if user["role"] not in roles:
            audit(conn, user["email"], user["role"], "Blocked action", request.url.path,
                  f"{action or request.method} · 403", "denied")
            conn.commit()
            raise HTTPException(
                status_code=403,
                detail=f"The {user['role']} role cannot access this. Enforced on the server.",
            )
        return user

    return dependency


def officer(action: str = ""):
    return require_role("officer", action=action)


def admin(action: str = ""):
    return require_role("admin", action=action)
