"""Authentification : mot de passe du panel (cookie signé) et jetons API pour les clients PC."""
from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from datetime import datetime

from fastapi import HTTPException, Request

from .config import config

COOKIE_NAME = "jarvis_session"
SESSION_TTL = 7 * 24 * 3600


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000).hex()
    return f"pbkdf2${salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, salt, digest = stored.split("$")
    except ValueError:
        return False
    test = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000).hex()
    return hmac.compare_digest(test, digest)


def set_password(password: str) -> None:
    auth = config.get("auth")
    auth["password_hash"] = hash_password(password)
    config.set("auth", auth)


def _secret() -> bytes:
    return config.data["auth"]["secret"].encode()


def make_session() -> str:
    expiry = str(int(time.time()) + SESSION_TTL)
    sig = hmac.new(_secret(), expiry.encode(), hashlib.sha256).hexdigest()
    return f"{expiry}.{sig}"


def check_session(value: str | None) -> bool:
    if not value or "." not in value:
        return False
    expiry, sig = value.split(".", 1)
    good = hmac.new(_secret(), expiry.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(sig, good) and expiry.isdigit() and int(expiry) > time.time()


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_api_token(name: str) -> str:
    token = "jrv_" + secrets.token_urlsafe(32)
    auth = config.get("auth")
    auth["api_tokens"].append({
        "id": secrets.token_hex(4),
        "name": name,
        "hash": _token_hash(token),
        "prefix": token[:10],
        "created": datetime.now().isoformat(timespec="seconds"),
    })
    config.set("auth", auth)
    return token


def revoke_api_token(token_id: str) -> None:
    auth = config.get("auth")
    auth["api_tokens"] = [t for t in auth["api_tokens"] if t["id"] != token_id]
    config.set("auth", auth)


def check_api_token(token: str) -> dict | None:
    h = _token_hash(token)
    for t in config.data["auth"]["api_tokens"]:
        if hmac.compare_digest(t["hash"], h):
            return t
    return None


def require_auth(request: Request) -> str:
    """Dépendance FastAPI : renvoie l'identité ('panel' ou 'client:<nom>')."""
    if check_session(request.cookies.get(COOKIE_NAME)):
        return "panel"
    header = request.headers.get("authorization", "")
    if header.lower().startswith("bearer "):
        tok = check_api_token(header[7:].strip())
        if tok:
            return f"client:{tok['name']}"
    raise HTTPException(status_code=401, detail="Non authentifié")


def require_panel(request: Request) -> str:
    """Actions d'administration : session panel ou jeton API."""
    return require_auth(request)
