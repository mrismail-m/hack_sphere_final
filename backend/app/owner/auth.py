"""PIN-backed owner sessions for the dashboard."""

from __future__ import annotations

from dataclasses import dataclass
from threading import Lock
from time import monotonic, time

import bcrypt
from fastapi import APIRouter, HTTPException, Request, Response
import jwt
from pydantic import BaseModel, Field

from backend.app.config import get_settings

router = APIRouter(prefix="/api/owner")
_COOKIE = "kiryana_owner"
_ISSUER = "kiryana-order-agent"
_AUDIENCE = "owner-dashboard"
_FAILED_ATTEMPTS = 5
_WINDOW = 60.0
_attempts: dict[str, tuple[float, int]] = {}
_attempts_lock = Lock()
_cleanup_at = 0.0


class Login(BaseModel):
    pin: str = Field(pattern=r"^[0-9]{4,12}$")


@dataclass(frozen=True)
class OwnerSession:
    actor: str
    expires_at: int


def verify_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin is None:
        return
    current = f"{request.url.scheme}://{request.url.netloc}"
    configured = get_settings().public_base_url.rstrip("/")
    if origin not in {current, configured}:
        raise HTTPException(403, "Request origin is not allowed")


def _reserve_attempt(address: str) -> None:
    global _cleanup_at
    now = monotonic()
    with _attempts_lock:
        if now >= _cleanup_at:
            expired = [key for key, (until, _) in _attempts.items() if until <= now]
            for key in expired:
                _attempts.pop(key, None)
            _cleanup_at = now + _WINDOW
        until, count = _attempts.get(address, (now + _WINDOW, 0))
        if until <= now:
            until, count = now + _WINDOW, 0
        if count >= _FAILED_ATTEMPTS:
            raise HTTPException(429, "Too many login attempts", headers={"Retry-After": str(max(1, round(until - now)))})
        _attempts[address] = (until, count + 1)


def _local_demo(request: Request) -> bool:
    settings = get_settings()
    loopbacks = {"localhost", "127.0.0.1", "::1"}
    return (
        settings.demo_admin_enabled
        and settings.app_env == "dev"
        and request.url.scheme == "http"
        and request.url.hostname in loopbacks
        and request.client is not None
        and request.client.host in loopbacks
        and not any(
            header == "forwarded" or header.startswith("x-forwarded-")
            for header in request.headers
        )
    )


def require_owner(request: Request) -> OwnerSession:
    if _local_demo(request):
        return OwnerSession("owner", int(time()) + 60)
    token = request.cookies.get(_COOKIE)
    secret = get_settings().jwt_secret
    if not token or len(secret.encode("utf-8")) < 32:
        raise HTTPException(401, "Owner login required")
    try:
        claims = jwt.decode(
            token, secret, algorithms=["HS256"], issuer=_ISSUER, audience=_AUDIENCE,
            options={"require": ["exp", "iat", "sub"]},
        )
        if claims["sub"] != "owner":
            raise ValueError("Unexpected session subject")
        return OwnerSession(claims["sub"], int(claims["exp"]))
    except (jwt.InvalidTokenError, TypeError, ValueError):
        raise HTTPException(401, "Owner session expired or invalid") from None


@router.post("/login")
def login(payload: Login, request: Request, response: Response) -> dict[str, bool]:
    verify_origin(request)
    settings = get_settings()
    secret = settings.jwt_secret
    if not settings.owner_pin_hash or len(secret.encode("utf-8")) < 32 or settings.jwt_ttl_h <= 0:
        raise HTTPException(503, "Owner login is not configured")

    address = request.client.host if request.client is not None else "unknown"
    _reserve_attempt(address)
    try:
        matched = bcrypt.checkpw(payload.pin.encode("ascii"), settings.owner_pin_hash.encode("ascii"))
    except (UnicodeEncodeError, ValueError):
        raise HTTPException(503, "Owner PIN hash is invalid") from None
    if not matched:
        raise HTTPException(401, "Incorrect PIN")

    with _attempts_lock:
        _attempts.pop(address, None)
    issued = int(time())
    max_age = settings.jwt_ttl_h * 3600
    token = jwt.encode({
        "iss": _ISSUER, "aud": _AUDIENCE, "sub": "owner", "iat": issued, "exp": issued + max_age,
    }, secret, algorithm="HS256")
    response.set_cookie(
        _COOKIE, token, max_age=max_age, httponly=True,
        secure=request.url.scheme == "https" or settings.app_env == "prod",
        samesite="strict", path="/",
    )
    response.headers["Cache-Control"] = "no-store"
    return {"ok": True}


@router.post("/logout")
def logout(request: Request, response: Response) -> dict[str, bool]:
    verify_origin(request)
    response.delete_cookie(_COOKIE, path="/", samesite="strict", httponly=True)
    response.headers["Cache-Control"] = "no-store"
    return {"ok": True}
