"""Bot Telegram (long polling, aucun webhook ni domaine requis)."""
from __future__ import annotations

import asyncio

import httpx

from .base import INCOMING_FIELDS, Field, Integration, ToolDef


class TelegramIntegration(Integration):
    type = "telegram"
    label = "Telegram"
    icon = "telegram"
    description = "Bot Telegram : discutez avec Jarvis depuis votre téléphone, recevez vos rapports."
    doc = ("Parlez à @BotFather → /newbot → copiez le jeton. Envoyez un message à votre bot puis utilisez "
           "« Tester » pour voir votre chat_id. Expéditeurs autorisés = chat_id ou @username.")
    can_notify = True
    has_listener = True
    fields = [
        Field("bot_token", "Jeton du bot", "password", required=True),
        Field("default_chat_id", "chat_id par défaut (rapports)"),
        *INCOMING_FIELDS,
    ]
    tools = [
        ToolDef("send_message", "Envoie un message Telegram à un chat_id.", "send_message",
                {"text": {"type": "string"}, "chat_id": {"type": "string", "description": "Défaut : chat configuré"}},
                ["text"], sensitive=True),
    ]

    def __init__(self, instance, manager):
        super().__init__(instance, manager)
        self._task: asyncio.Task | None = None

    @property
    def _api(self) -> str:
        return f"https://api.telegram.org/bot{self.c('bot_token')}"

    async def _call(self, method: str, http_timeout: float = 20, **params):
        async with httpx.AsyncClient(timeout=http_timeout) as client:
            r = await client.post(f"{self._api}/{method}", json=params)
        data = r.json()
        if not data.get("ok"):
            raise RuntimeError(data.get("description", r.text[:200]))
        return data["result"]

    async def send_message(self, text: str, chat_id: str | None = None) -> str:
        cid = chat_id or self.c("default_chat_id")
        if not cid:
            return "Aucun chat_id indiqué ni configuré."
        for i in range(0, max(len(text), 1), 4000):
            await self._call("sendMessage", chat_id=cid, text=text[i:i + 4000])
        return "Message Telegram envoyé."

    async def notify(self, text: str) -> None:
        if not self.c("default_chat_id"):
            raise RuntimeError("Aucun chat_id par défaut configuré")
        await self.send_message(text)

    async def test(self) -> str:
        me = await self._call("getMe")
        msg = f"Bot @{me['username']} opérationnel."
        if not self.c("auto_reply"):
            try:
                ups = await self._call("getUpdates", limit=5)
                chats = {str(u["message"]["chat"]["id"]): u["message"]["chat"].get("username", "")
                         for u in ups if "message" in u}
                if chats:
                    msg += " Chats récents : " + ", ".join(f"{k} (@{v})" for k, v in chats.items())
            except Exception:
                pass
        return msg

    async def start(self) -> None:
        if self.c("auto_reply"):
            self._task = asyncio.create_task(self._poll())
            self.status = "à l'écoute"
        else:
            self.status = "actif (envoi uniquement)"

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
        self.status = "arrêté"

    async def _poll(self) -> None:
        offset = 0
        while True:
            try:
                updates = await self._call("getUpdates", http_timeout=45, offset=offset, timeout=30)
                for u in updates:
                    offset = u["update_id"] + 1
                    msg = u.get("message") or {}
                    text = msg.get("text")
                    if not text:
                        continue
                    chat = msg["chat"]
                    user = msg.get("from", {})
                    sender_ids = [str(chat["id"])]
                    if user.get("username"):
                        sender_ids.append("@" + user["username"])
                    sender = next((s for s in sender_ids if self.trusted(s)),
                                  next((s for s in sender_ids if self.allowed(s)), sender_ids[0]))
                    asyncio.create_task(self._answer(chat["id"], sender, text, user.get("first_name", "")))
                self.status = "à l'écoute"
            except asyncio.CancelledError:
                raise
            except Exception as e:
                self.status = f"erreur : {e}"
                await asyncio.sleep(10)

    async def _answer(self, chat_id, sender: str, text: str, name: str) -> None:
        try:
            await self._call("sendChatAction", chat_id=chat_id, action="typing")
            reply = await self.handle_incoming(sender, text, name)
            if reply:
                await self.send_message(reply, str(chat_id))
        except Exception as e:
            self.log(f"Réponse Telegram : {e}", "error")
