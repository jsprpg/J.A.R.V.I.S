"""Application Android : appairage par code à 6 chiffres, APK proposée au téléchargement, adresses joignables.

L'APK compilée (mobile/build.ps1) est rangée dans ce paquet (dossier mobile/) : elle arrive sur chaque serveur avec
ses mises à jour, quel que soit le mode (git ou archive).
"""
from __future__ import annotations

import hmac
import json
import os
import secrets
import socket
import time
from pathlib import Path
from typing import Any

from .config import BASE_DIR, config

APK_DIR = BASE_DIR / "mobile"
APK = APK_DIR / "Jarvis.apk"
APK_INFO = APK_DIR / "Jarvis.apk.json"
PAIR_TTL = 600                      # un code vaut 10 minutes
MAX_TRIES = 5                       # au-delà, le code est annulé (6 chiffres : pas de force brute possible)
_pair: dict[str, Any] = {}


def apk_info() -> dict[str, Any]:
    if not APK.exists():
        return {"available": False}
    try:
        info = json.loads(APK_INFO.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        info = {}
    return {"available": True, "version": info.get("version", ""), "code": info.get("code", 0),
            "size": APK.stat().st_size, "sha256": info.get("sha256", ""), "built": info.get("built", "")}


def new_code() -> dict[str, Any]:
    code = f"{secrets.randbelow(1_000_000):06d}"
    _pair.clear()
    _pair.update(code=code, expires=time.time() + PAIR_TTL, tries=0)
    return {"code": code, "expires_in": PAIR_TTL}


def check_code(code: str) -> bool:
    """Code à usage unique : valide une seule fois, annulé après 5 essais faux ou 10 minutes."""
    code = "".join(c for c in str(code) if c.isdigit())
    if not _pair or time.time() > _pair["expires"]:
        _pair.clear()
        return False
    if hmac.compare_digest(code, _pair["code"]):
        _pair.clear()
        return True
    _pair["tries"] += 1
    if _pair["tries"] >= MAX_TRIES:
        _pair.clear()
    return False


def _lan_ips() -> list[str]:
    ips: list[str] = []
    try:                             # adresse de la carte réseau qui sort vers internet (aucun paquet envoyé)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            ips.append(s.getsockname()[0])
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip not in ips and not ip.startswith(("127.", "169.254.")):
                ips.append(ip)
    except OSError:
        pass
    return ips


def server_urls(request_base: str) -> dict[str, Any]:
    """Adresses que le téléphone peut utiliser pour joindre ce serveur."""
    listen = os.environ.get("JARVIS_LISTEN") or f"{config.data.get('host', '0.0.0.0')}:{config.data.get('port', 8765)}"
    host, _, port = listen.rpartition(":")
    urls: list[str] = []
    public = str(config.data.get("public_url") or "").strip().rstrip("/")
    if public:
        urls.append(public)
    base = request_base.rstrip("/")
    if not any(h in base for h in ("://localhost", "://127.0.0.1", "://[::1]")) and base not in urls:
        urls.append(base)
    local_only = host in ("127.0.0.1", "localhost", "::1")
    if not local_only:
        for ip in _lan_ips():
            u = f"http://{ip}:{port}"
            if u not in urls:
                urls.append(u)
    return {"urls": urls, "local_only": local_only, "port": port}
