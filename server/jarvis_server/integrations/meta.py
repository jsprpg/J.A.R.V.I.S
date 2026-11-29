"""Socle commun aux API Meta (WhatsApp Cloud API, Instagram, Messenger) : webhooks signés."""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import json

import httpx
from fastapi import Request, Response

from .base import INCOMING_FIELDS, Field, Integration

GRAPH_VERSION = "v21.0"

META_COMMON_FIELDS = [
    Field("verify_token", "Jeton de vérification du webhook", required=True,
          help="Chaîne de votre choix, à recopier dans la configuration du webhook Meta."),
    Field("app_secret", "App Secret (vérifie la signature des webhooks)", "password",
          help="Fortement recommandé : rejette les requêtes qui ne viennent pas de Meta."),
    *INCOMING_FIELDS,
]


class MetaIntegration(Integration):
    has_webhook = True
    can_notify = True

    async def graph_post(self, url: str, payload: dict, token: str) -> dict:
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.post(url, json=payload, headers={"Authorization": f"Bearer {token}"})
        if r.status_code >= 400:
            raise RuntimeError(f"Meta {r.status_code} : {r.text[:300]}")
        return r.json()

    async def graph_get(self, url: str, token: str, params: dict | None = None) -> dict:
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.get(url, params=params or {}, headers={"Authorization": f"Bearer {token}"})
        if r.status_code >= 400:
            raise RuntimeError(f"Meta {r.status_code} : {r.text[:300]}")
        return r.json()

    async def webhook(self, request: Request) -> Response:
        if request.method == "GET":
            q = request.query_params
            if q.get("hub.mode") == "subscribe" and q.get("hub.verify_token") == self.c("verify_token"):
                self.log("Webhook vérifié par Meta")
                return Response(q.get("hub.challenge", ""), media_type="text/plain")
            return Response("forbidden", status_code=403)

        body = await request.body()
        secret = self.c("app_secret")
        if secret:
            sig = request.headers.get("x-hub-signature-256", "")
            good = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
            if not hmac.compare_digest(sig, good):
                self.log("Webhook rejeté : signature invalide", "warning")
                return Response("bad signature", status_code=403)
        try:
            data = json.loads(body or b"{}")
        except ValueError:
            return Response("bad json", status_code=400)
        # Meta exige une réponse rapide : on traite en tâche de fond.
        for sender, text, name in self.parse_incoming(data):
            asyncio.create_task(self._process(sender, text, name))
        return Response("EVENT_RECEIVED", media_type="text/plain")

    async def _process(self, sender: str, text: str, name: str) -> None:
        try:
            reply = await self.handle_incoming(sender, text, name)
            if reply:
                await self.send_to(sender, reply)
        except Exception as e:
            self.log(f"Traitement du message entrant : {e}", "error")

    # à implémenter
    def parse_incoming(self, data: dict) -> list[tuple[str, str, str]]:
        return []

    async def send_to(self, recipient: str, text: str) -> None:
        raise NotImplementedError
