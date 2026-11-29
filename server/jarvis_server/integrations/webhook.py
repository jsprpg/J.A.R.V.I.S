"""Webhook générique : n8n, Zapier, Make, IFTTT, Gotify, ntfy... (sortant + entrant)."""
from __future__ import annotations

import asyncio
import hmac

import httpx
from fastapi import Request, Response
from fastapi.responses import JSONResponse

from .base import Field, Integration, ToolDef


class WebhookIntegration(Integration):
    type = "webhook"
    label = "Webhook / Automatisation"
    icon = "webhook"
    description = "Connecte Jarvis à n8n, Zapier, Make, ntfy... Envoi de rapports et requêtes entrantes."
    doc = ("Sortant : Jarvis envoie un POST JSON {\"text\": ...} à l'URL. Entrant : POST "
           "https://VOTRE-DOMAINE/webhooks/<id> avec l'en-tête X-Jarvis-Secret et {\"message\": \"...\"} — "
           "la réponse de Jarvis est renvoyée en JSON.")
    can_notify = True
    has_webhook = True
    fields = [
        Field("url", "URL sortante (POST JSON)"),
        Field("headers", "En-têtes supplémentaires (JSON)", "textarea", default="{}"),
        Field("incoming_secret", "Secret pour les requêtes entrantes", "password",
              help="Obligatoire pour accepter les requêtes entrantes."),
        Field("allow_tools", "Autoriser les outils pour les requêtes entrantes", "bool", default=False),
    ]
    tools = [
        ToolDef("trigger", "Déclenche l'automatisation externe (n8n, Zapier...) avec un message.", "trigger",
                {"text": {"type": "string"}, "event": {"type": "string"}}, ["text"], sensitive=True),
    ]

    def _headers(self) -> dict:
        import json
        try:
            return json.loads(self.c("headers", "{}") or "{}")
        except ValueError:
            return {}

    async def _post(self, payload: dict) -> int:
        if not self.c("url"):
            raise RuntimeError("Aucune URL sortante configurée")
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.post(self.c("url"), json=payload, headers=self._headers())
        r.raise_for_status()
        return r.status_code

    async def trigger(self, text: str, event: str = "jarvis") -> str:
        code = await self._post({"event": event, "text": text, "source": "jarvis"})
        return f"Automatisation déclenchée (HTTP {code})."

    async def notify(self, text: str) -> None:
        await self._post({"event": "daily_report", "text": text, "source": "jarvis"})

    async def test(self) -> str:
        if self.c("url"):
            code = await self._post({"event": "test", "text": "Test de connexion depuis Jarvis", "source": "jarvis"})
            return f"Webhook sortant OK (HTTP {code})."
        return "Aucune URL sortante — seul le webhook entrant est actif."

    async def webhook(self, request: Request) -> Response:
        secret = self.c("incoming_secret")
        if not secret or not hmac.compare_digest(request.headers.get("x-jarvis-secret", ""), secret):
            return JSONResponse({"error": "unauthorized"}, status_code=401)
        data = await request.json()
        text = str(data.get("message") or data.get("text") or "").strip()
        if not text:
            return JSONResponse({"error": "message manquant"}, status_code=400)
        from ..assistant import assistant
        result = await asyncio.wait_for(assistant.ask(
            text, source="webhook", conversation_id=str(data.get("conversation_id") or self.id),
            allow_tools=bool(self.c("allow_tools"))), timeout=600)
        return JSONResponse({"reply": result["reply"], "usage": result["usage"]})
