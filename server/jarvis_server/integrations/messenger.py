"""Page Facebook / Messenger via la Graph API."""
from __future__ import annotations

from .base import Field, ToolDef
from .meta import GRAPH_VERSION, META_COMMON_FIELDS, MetaIntegration


class MessengerIntegration(MetaIntegration):
    type = "messenger"
    label = "Facebook Messenger"
    icon = "messenger"
    description = "Messages de votre Page Facebook : réponses automatiques et envoi."
    doc = ("App Meta avec le produit Messenger, jeton d'accès de Page (pages_messaging). Webhook : "
           "https://VOTRE-DOMAINE/webhooks/<id>, champ « messages ». Expéditeurs autorisés = PSID.")
    fields = [
        Field("page_id", "ID de la Page", required=True),
        Field("page_token", "Jeton d'accès de la Page", "password", required=True),
        Field("default_recipient", "Destinataire par défaut (PSID, pour les rapports)"),
        *META_COMMON_FIELDS,
    ]
    tools = [
        ToolDef("send_message", "Envoie un message Messenger à un utilisateur (PSID).", "send_message",
                {"recipient_id": {"type": "string"}, "text": {"type": "string"}}, ["recipient_id", "text"],
                sensitive=True),
    ]

    async def send_to(self, recipient: str, text: str) -> None:
        for i in range(0, len(text), 1900):
            await self.graph_post(
                f"https://graph.facebook.com/{GRAPH_VERSION}/{self.c('page_id')}/messages",
                {"recipient": {"id": str(recipient)}, "messaging_type": "RESPONSE",
                 "message": {"text": text[i:i + 1900]}},
                self.c("page_token"))

    async def send_message(self, recipient_id: str, text: str) -> str:
        await self.send_to(recipient_id, text)
        return "Message Messenger envoyé."

    async def notify(self, text: str) -> None:
        if not self.c("default_recipient"):
            raise RuntimeError("Aucun destinataire par défaut configuré")
        await self.send_to(self.c("default_recipient"), text)

    def parse_incoming(self, data: dict) -> list[tuple[str, str, str]]:
        out = []
        for entry in data.get("entry", []):
            for ev in entry.get("messaging", []):
                msg = ev.get("message", {})
                if msg.get("is_echo") or not msg.get("text"):
                    continue
                out.append((str(ev.get("sender", {}).get("id", "")), msg["text"], ""))
        return out

    async def test(self) -> str:
        info = await self.graph_get(f"https://graph.facebook.com/{GRAPH_VERSION}/{self.c('page_id')}",
                                    self.c("page_token"), {"fields": "name,followers_count"})
        return f"Page connectée : {info.get('name')} ({info.get('followers_count', '?')} abonnés)"
