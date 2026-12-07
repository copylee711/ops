from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from typing import Any

import httpx
from fastapi import HTTPException, Request, Response

from app.config import Settings
from app.database import Database

OPS_COOKIE = "copylee_ops_session"


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def verify_password(plain: str, configured: str) -> bool:
    if not configured:
        return False
    # Supports "sha256$<salt>$<hex>" or plain env secret
    if configured.startswith("sha256$"):
        parts = configured.split("$", 2)
        if len(parts) != 3:
            return False
        _, salt, expected = parts
        actual = hashlib.sha256(f"{salt}:{plain}".encode()).hexdigest()
        return hmac.compare_digest(actual, expected)
    return hmac.compare_digest(plain, configured)


def _check_rate_limit(db: Database, key: str) -> None:
    now = time.time()
    with db.connect() as conn:
        row = conn.execute("SELECT window_start, failures FROM login_attempts WHERE key = ?", (key,)).fetchone()
        if row and (now - float(row["window_start"])) < 900 and int(row["failures"]) >= 8:
            raise HTTPException(429, "登录失败次数过多，请 15 分钟后再试")


def _record_failure(db: Database, key: str) -> None:
    now = time.time()
    with db.connect() as conn:
        row = conn.execute("SELECT window_start, failures FROM login_attempts WHERE key = ?", (key,)).fetchone()
        if row and (now - float(row["window_start"])) < 900:
            conn.execute("UPDATE login_attempts SET failures = failures + 1 WHERE key = ?", (key,))
        else:
            conn.execute(
                """
                INSERT INTO login_attempts (key, window_start, failures) VALUES (?, ?, 1)
                ON CONFLICT(key) DO UPDATE SET window_start = excluded.window_start, failures = 1
                """,
                (key, now),
            )


def _clear_failures(db: Database, key: str) -> None:
    with db.connect() as conn:
        conn.execute("DELETE FROM login_attempts WHERE key = ?", (key,))


def issue_session(db: Database, settings: Settings, response: Response, username: str, auth_source: str = "local") -> dict[str, Any]:
    now = time.time()
    token = secrets.token_urlsafe(48)
    csrf = secrets.token_urlsafe(32)
    expires_at = now + settings.session_hours * 3600
    with db.connect() as conn:
        conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))
        conn.execute(
            """
            INSERT INTO sessions (token_hash, csrf_token, username, auth_source, created_at, expires_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (_digest(token), csrf, username, auth_source, now, expires_at),
        )
    response.set_cookie(
        key=OPS_COOKIE,
        value=token,
        httponly=True,
        secure=settings.secure_cookie,
        samesite="lax",
        max_age=settings.session_hours * 3600,
        path="/",
    )
    return {"username": username, "authSource": auth_source, "csrfToken": csrf}


def clear_session(db: Database, request: Request, response: Response) -> None:
    token = request.cookies.get(OPS_COOKIE, "")
    if token:
        with db.connect() as conn:
            conn.execute("DELETE FROM sessions WHERE token_hash = ?", (_digest(token),))
    response.delete_cookie(key=OPS_COOKIE, path="/")


def login_local(db: Database, settings: Settings, request: Request, response: Response, username: str, password: str) -> dict[str, Any]:
    client_ip = request.client.host if request.client else "unknown"
    key = f"login:{client_ip}"
    _check_rate_limit(db, key)
    user_ok = hmac.compare_digest(username.strip(), settings.admin_username)
    pass_ok = verify_password(password, settings.admin_password)
    if not (user_ok and pass_ok):
        _record_failure(db, key)
        raise HTTPException(401, "管理员账号或密码错误")
    _clear_failures(db, key)
    return issue_session(db, settings, response, settings.admin_username, auth_source="local")


async def try_homepage_bridge(request: Request, db: Database, settings: Settings, response: Response) -> dict[str, Any] | None:
    """If the user carries a valid copylee.cn admin session cookie, bridge into Ops seamlessly.
    Never blocks or fails if Homepage is unreachable (strict 2s timeout).
    """
    if not settings.homepage_bridge_enabled or not settings.homepage_api_url:
        return None
    cookie_header = request.headers.get("cookie", "")
    if "copylee_" not in cookie_header:
        return None
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            resp = await client.get(
                f"{settings.homepage_api_url.rstrip('/')}/api/account/me",
                headers={"Cookie": cookie_header},
            )
            if resp.status_code != 200:
                return None
            data = resp.json()
            user = data.get("user") if isinstance(data, dict) else None
            features = data.get("features") if isinstance(data, dict) else None
            is_admin = bool(
                (isinstance(features, dict) and features.get("admin"))
                or (isinstance(user, dict) and (user.get("isAdmin") or user.get("admin")))
            )
            if isinstance(user, dict) and is_admin:
                name = str(user.get("email") or user.get("name") or settings.admin_username)
                return issue_session(db, settings, response, name, auth_source="homepage")
    except Exception:
        return None
    return None


def get_session(request: Request, db: Database) -> dict[str, Any] | None:
    token = request.cookies.get(OPS_COOKIE, "")
    if not token:
        return None
    now = time.time()
    with db.connect() as conn:
        row = conn.execute(
            "SELECT * FROM sessions WHERE token_hash = ? AND expires_at > ?",
            (_digest(token), now),
        ).fetchone()
        return dict(row) if row else None


def require_admin(request: Request, write: bool = False) -> dict[str, Any]:
    db: Database = request.app.state.db
    sess = get_session(request, db)
    if not sess:
        raise HTTPException(401, "请先登录运维控制台")
    if write:
        csrf_header = request.headers.get("x-csrf-token", "")
        if not hmac.compare_digest(csrf_header, str(sess["csrf_token"])):
            raise HTTPException(403, "CSRF 校验失败")
    return sess
