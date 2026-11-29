"""Connexion de comptes par fenêtre de connexion (OAuth 2.0 + PKCE).

Le panel ouvre une fenêtre sur la page de connexion officielle (Google, Microsoft). Vous vous connectez,
acceptez les autorisations, et Jarvis reçoit un jeton d'accès renouvelé automatiquement : il ne voit
jamais votre mot de passe. Vous pouvez révoquer l'accès à tout moment depuis votre compte.
"""
from __future__ import annotations

import base64
import hashlib
import secrets
import time
from typing import Any
from urllib.parse import parse_qs, urlencode, urlparse

import httpx

from .config import config
from .db import db

PROVIDERS: dict[str, dict[str, Any]] = {
    "google": {
        "label": "Google",
        "auth_url": "https://accounts.google.com/o/oauth2/v2/auth",
        "token_url": "https://oauth2.googleapis.com/token",
        "userinfo_url": "https://openidconnect.googleapis.com/v1/userinfo",
        "scopes": ["openid", "email", "profile",
                   "https://www.googleapis.com/auth/gmail.modify",
                   "https://www.googleapis.com/auth/calendar.events"],
        "extra": {"access_type": "offline", "prompt": "consent select_account", "include_granted_scopes": "true"},
        "console": "https://console.cloud.google.com/apis/credentials",
        "steps": [
            "Ouvrez console.cloud.google.com, créez un projet (ex. « Jarvis »).",
            "API et services → Bibliothèque : activez « Gmail API » et « Google Calendar API ».",
            "Écran de consentement OAuth : type « Externe », ajoutez votre adresse Gmail dans « Utilisateurs test ».",
            "Identifiants → Créer → ID client OAuth → « Application Web ». Dans « URI de redirection autorisés », "
            "collez l'adresse ci-dessous.",
            "Copiez l'ID client et le code secret ici.",
        ],
        "note": "En mode « Test », Google demande de se reconnecter tous les 7 jours (bouton « Reconnecter »).",
    },
    "microsoft": {
        "label": "Microsoft",
        "auth_url": "https://login.microsoftonline.com/common/oauth2/v2.0/authorize",
        "token_url": "https://login.microsoftonline.com/common/oauth2/v2.0/token",
        "userinfo_url": "https://graph.microsoft.com/v1.0/me",
        "scopes": ["openid", "email", "profile", "offline_access", "User.Read",
                   "Mail.ReadWrite", "Mail.Send", "Calendars.ReadWrite"],
        "extra": {"prompt": "select_account"},
        "console": "https://entra.microsoft.com/#view/Microsoft_AAD_RegisteredApps/ApplicationsListBlade",
        "steps": [
            "Ouvrez entra.microsoft.com → Inscriptions d'applications → Nouvelle inscription.",
            "Types de comptes : « Comptes dans un annuaire organisationnel et comptes Microsoft personnels ».",
            "URI de redirection : plateforme « Web », collez l'adresse ci-dessous.",
            "Certificats et secrets → Nouveau secret client : copiez la « Valeur ».",
            "Copiez l'« ID d'application (client) » et le secret ici.",
        ],
        "note": "Fonctionne avec Outlook.com, Hotmail, Live et Microsoft 365.",
    },
}

PENDING_TTL = 900
_pending: dict[str, dict[str, Any]] = {}


class OAuthError(RuntimeError):
    pass


# ----- configuration des applications OAuth ------------------------------------------------------
def app_credentials(provider: str) -> dict[str, str]:
    return (config.data.get("oauth_apps") or {}).get(provider) or {}


def set_app_credentials(provider: str, client_id: str, client_secret: str | None) -> None:
    if provider not in PROVIDERS:
        raise OAuthError(f"Fournisseur inconnu : {provider}")
    apps = config.get("oauth_apps") or {}
    current = apps.get(provider, {})
    apps[provider] = {"client_id": client_id.strip(),
                      "client_secret": (client_secret or "").strip() or current.get("client_secret", "")}
    config.set("oauth_apps", apps)


def providers_public(redirect_uri: str) -> dict[str, Any]:
    out = {}
    for key, p in PROVIDERS.items():
        creds = app_credentials(key)
        out[key] = {"label": p["label"], "configured": bool(creds.get("client_id") and creds.get("client_secret")),
                    "client_id": creds.get("client_id", ""), "console": p["console"], "steps": p["steps"],
                    "note": p["note"], "redirect_uri": redirect_uri, "scopes": p["scopes"]}
    return out


# ----- déroulé de la connexion ---------------------------------------------------------------------
def _cleanup() -> None:
    now = time.time()
    for state in [s for s, v in _pending.items() if now - v["created"] > PENDING_TTL]:
        _pending.pop(state, None)


def start(provider: str, integration_type: str, redirect_uri: str, integration_id: str | None = None) -> str:
    """Renvoie l'URL de la page de connexion à ouvrir dans la fenêtre."""
    if provider not in PROVIDERS:
        raise OAuthError(f"Fournisseur inconnu : {provider}")
    creds = app_credentials(provider)
    if not creds.get("client_id"):
        raise OAuthError(f"Configurez d'abord l'application {PROVIDERS[provider]['label']} (ID client).")
    _cleanup()
    p = PROVIDERS[provider]
    state = secrets.token_urlsafe(24)
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    _pending[state] = {"provider": provider, "type": integration_type, "verifier": verifier,
                       "redirect_uri": redirect_uri, "integration_id": integration_id, "created": time.time()}
    params = {"client_id": creds["client_id"], "response_type": "code", "redirect_uri": redirect_uri,
              "scope": " ".join(p["scopes"]), "state": state, "code_challenge": challenge,
              "code_challenge_method": "S256", **p["extra"]}
    return f"{p['auth_url']}?{urlencode(params)}"


async def _token_request(provider: str, data: dict[str, str]) -> dict[str, Any]:
    creds = app_credentials(provider)
    payload = {"client_id": creds.get("client_id", ""), "client_secret": creds.get("client_secret", ""), **data}
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(PROVIDERS[provider]["token_url"], data=payload,
                              headers={"Accept": "application/json"})
    body = r.json() if r.content else {}
    if r.status_code >= 400 or "access_token" not in body:
        raise OAuthError(body.get("error_description") or body.get("error") or r.text[:300])
    return body


def _store(tokens: dict[str, Any], previous: dict[str, Any] | None = None) -> dict[str, Any]:
    previous = previous or {}
    return {
        "access_token": tokens["access_token"],
        "refresh_token": tokens.get("refresh_token") or previous.get("refresh_token", ""),
        "expires_at": int(time.time()) + int(tokens.get("expires_in", 3600)),
        "scope": tokens.get("scope", previous.get("scope", "")),
        "account": previous.get("account", ""),
        "name": previous.get("name", ""),
    }


async def finish(state: str, code: str | None, error: str | None = None) -> dict[str, Any]:
    """Appelé par la page de retour : échange le code contre des jetons et crée/maj l'intégration."""
    pending = _pending.pop(state or "", None)
    if not pending:
        raise OAuthError("Session de connexion expirée ou inconnue : recommencez depuis le panel.")
    if error:
        raise OAuthError(f"Connexion refusée : {error}")
    if not code:
        raise OAuthError("Aucun code d'autorisation reçu.")
    provider = pending["provider"]
    tokens = _store(await _token_request(provider, {
        "grant_type": "authorization_code", "code": code,
        "redirect_uri": pending["redirect_uri"], "code_verifier": pending["verifier"]}))
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.get(PROVIDERS[provider]["userinfo_url"],
                                 headers={"Authorization": f"Bearer {tokens['access_token']}"})
        info = r.json()
        tokens["account"] = info.get("email") or info.get("mail") or info.get("userPrincipalName") or ""
        tokens["name"] = info.get("name") or info.get("displayName") or ""
    except Exception:
        pass
    from .integrations import manager
    inst_id = await manager.save_oauth_account(pending["type"], tokens, pending.get("integration_id"))
    db.log("oauth", f"Compte {PROVIDERS[provider]['label']} connecté : {tokens['account'] or '?'}")
    return {"integration_id": inst_id, "account": tokens["account"], "provider": provider}


def parse_pasted_url(url: str) -> tuple[str, str | None, str | None]:
    """Repli quand la page de retour n'est pas joignable (serveur distant) : l'utilisateur colle l'URL."""
    q = parse_qs(urlparse(url.strip()).query)
    return (q.get("state", [""])[0], q.get("code", [None])[0], q.get("error", [None])[0])


async def access_token(integ) -> str:
    """Jeton valide pour une intégration OAuth (renouvelé automatiquement s'il expire)."""
    tok = integ.cfg.get("oauth") or {}
    if not tok.get("access_token"):
        raise OAuthError("Compte non connecté : cliquez sur « Se connecter » dans le panel.")
    if tok.get("expires_at", 0) - 60 > time.time():
        return tok["access_token"]
    if not tok.get("refresh_token"):
        raise OAuthError("Session expirée : cliquez sur « Reconnecter » dans le panel.")
    try:
        fresh = _store(await _token_request(integ.oauth, {
            "grant_type": "refresh_token", "refresh_token": tok["refresh_token"]}), tok)
    except OAuthError as e:
        integ.status = "reconnexion nécessaire"
        raise OAuthError(f"Session expirée ({e}) : cliquez sur « Reconnecter » dans le panel.") from e
    integ.manager.persist_oauth(integ.id, fresh)
    return fresh["access_token"]
