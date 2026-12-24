"""POST /api/login - two seeded accounts, bcrypt hashes, server-side roles."""
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from ..config import BANNER, DEMO_MODE
from ..db import audit, get_db
from ..security import create_session, current_user, verify_password

router = APIRouter(tags=["auth"])


class LoginIn(BaseModel):
    email: str
    password: str


def public_user(user) -> dict:
    return {"email": user["email"], "name": user["name"], "role": user["role"]}


@router.post("/login")
def login(payload: LoginIn, request: Request, conn=Depends(get_db)):
    email = (payload.email or "").strip().lower()
    user = conn.execute("SELECT * FROM users WHERE lower(email) = ?", (email,)).fetchone()
    if user is None or not verify_password(payload.password or "", user["password_hash"]):
        audit(conn, email or "anonymous", None, "Sign-in failed", "session",
              "email or password did not match", "denied")
        conn.commit()
        raise HTTPException(status_code=401,
                            detail="Those details do not match an account on this machine.")
    token = create_session(conn, dict(user))
    audit(conn, user["email"], user["role"], "Sign-in", "session", "password accepted")
    conn.commit()
    return {"token": token, "user": public_user(user),
            "demo_mode": DEMO_MODE, "banner": BANNER}


@router.get("/me")
def me(user: dict = Depends(current_user)):
    return {"user": {"email": user["email"], "name": user["name"], "role": user["role"]},
            "demo_mode": DEMO_MODE, "banner": BANNER}


@router.post("/logout")
def logout(user: dict = Depends(current_user), conn=Depends(get_db)):
    conn.execute("DELETE FROM sessions WHERE token = ?", (user["token"],))
    audit(conn, user["email"], user["role"], "Sign-out", "session", "token revoked")
    conn.commit()
    return {"signed_out": True}
