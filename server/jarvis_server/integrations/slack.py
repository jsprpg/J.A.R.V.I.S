"""Espace de travail Slack (bot) : envoi, lecture, réponses aux mentions via l'Events API."""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import time

import httpx
from fastapi import Request, Response

from .base import INCOMING_FIELDS, Field, Integration, ToolDef


class SlackIntegration(Integration):
    type = "slack"
    label = "Slack"
    icon = "slack"
    description = "Bot Slack : publie des messages, lit des canaux et répond aux mentions."
    doc = ("api.slack.com/apps → Create App → OAuth : chat:write, channels:history, app_mentions:read, im:history. "
           "Event Subscriptions : https://VOTRE-DOMAINE/webhooks/<id> (app_mention, message.im).")
    can_notify = True
    has_webhook = True
    fields = [
        Field("bot_token", "Bot User OAuth Token (xoxb-...)", "password", required=True),
        Field("signing_secret", "Signing Secret", "password"),
        Field("default_channel", "Canal par défaut (ID ou #nom)"),
        *INCOMING_FIELDS,
    ]
    tools = [
        ToolDef("send_message", "Publie un message dans un canal Slack.", "send_message",
                {"text": {"type": "string"}, "channel": {"type": "string"}}, ["text"], sensitive=True),
        ToolDef("read_channel", "Lit les derniers messages d'un canal Slack (ID).", "read_channel",
                {"channel": {"type": "string"}, "limit": {"type": "integer"}}),
    ]

    async def _api(self, method: str, http: str = "POST", **params):
        async with httpx.AsyncClient(timeout=20) as client:
            headers = {"Authorization": f"Bearer {self.c('bot_token')}"}
            if http == "POST":
                r = await client.post(f"https://slack.com/api/{method}", json=params, headers=headers)
            else:
                r = await client.get(f"https://slack.com/api/{method}", params=params, headers=headers)
        data = r.json()
        if not data.get("ok"):
            raise RuntimeError(data.get("error", "erreur Slack"))
        return data

    async def send_message(self, text: str, channel: str | None = None, thread_ts: str | None = None) -> str:
        ch = channel or self.c("default_channel")
        if not ch:
            return "Aucun canal indiqué ni configuré."
        params = {"channel": ch, "text": text}
        if thread_ts:
            params["thread_ts"] = thread_ts
        await self._api("chat.postMessage", **params)
        return f"Message publié dans {ch}."

    async def read_channel(self, channel: str | None = None, limit: int = 10) -> str:
        ch = channel or self.c("default_channel")
        data = await self._api("conversations.history", http="GET", channel=ch, limit=min(int(limit or 10), 50))
        return "\n".join(f"{m.get('user', 'bot')} : {m.get('text', '')}"
                         for m in reversed(data.get("messages", []))) or "Canal vide."

    async def notify(self, text: str) -> None:
        await self.send_message(text)

    async def test(self) -> str:
        data = await self._api("auth.test")
        return f"Connecté à {data.get('team')} en tant que {data.get('user')}."

    async def webhook(self, request: Request) -> Response:
        body = await request.body()
        secret = self.c("signing_secret")
        if secret:
            ts = request.headers.get("x-slack-request-timestamp", "0")
            if abs(time.time() - int(ts or 0)) > 300:
                return Response("stale", status_code=403)
            base = f"v0:{ts}:{body.decode()}".encode()
            good = "v0=" + hmac.new(secret.encode(), base, hashlib.sha256).hexdigest()
            if not hmac.compare_digest(good, request.headers.get("x-slack-signature", "")):
                return Response("bad signature", status_code=403)
        data = json.loads(body or b"{}")
        if data.get("type") == "url_verification":
            return Response(data.get("challenge", ""), media_type="text/plain")
        if request.headers.get("x-slack-retry-num"):
            return Response("ok")
        ev = data.get("event", {})
        if ev.get("type") in ("app_mention", "message") and not ev.get("bot_id") and ev.get("text"):
            if ev["type"] == "message" and ev.get("channel_type") != "im":
                return Response("ok")
            asyncio.create_task(self._answer(ev))
        return Response("ok")

    async def _answer(self, ev: dict) -> None:
        import re
        text = re.sub(r"<@[A-Z0-9]+>", "", ev["text"]).strip()
        try:
            reply = await self.handle_incoming(ev.get("user", ""), text)
            if reply:
                await self.send_message(reply, ev["channel"], ev.get("thread_ts") or ev.get("ts"))
        except Exception as e:
            self.log(f"Réponse Slack : {e}", "error")
