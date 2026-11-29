"""Compte Instagram professionnel via l'API Instagram (connexion Instagram) — messages privés."""
from __future__ import annotations

from .base import Field, ToolDef
from .meta import GRAPH_VERSION, META_COMMON_FIELDS, MetaIntegration


class InstagramIntegration(MetaIntegration):
    type = "instagram"
    label = "Instagram"
    icon = "instagram"
    description = "Messages privés Instagram (compte pro/créateur) : réponses automatiques et envoi."
    doc = ("developers.facebook.com → app « Instagram API with Instagram Login ». Générez un jeton d'accès "
           "(permissions instagram_business_basic, instagram_business_manage_messages). Webhook : "
           "https://VOTRE-DOMAINE/webhooks/<id>, champ « messages ». Expéditeurs autorisés = IGSID.")
    fields = [
        Field("access_token", "Jeton d'accès Instagram", "password", required=True),
        Field("default_recipient", "Destinataire par défaut (IGSID, pour les rapports)"),
        *META_COMMON_FIELDS,
    ]
    tools = [
        ToolDef("send_message", "Envoie un message privé Instagram à un utilisateur (IGSID).", "send_message",
                {"recipient_id": {"type": "string"}, "text": {"type": "string"}}, ["recipient_id", "text"],
                sensitive=True),
        ToolDef("profile", "Donne les infos du compte Instagram connecté (abonnés, publications).", "profile"),
    ]

    base = f"https://graph.instagram.com/{GRAPH_VERSION}"

    async def send_to(self, recipient: str, text: str) -> None:
        for i in range(0, len(text), 900):
            await self.graph_post(f"{self.base}/me/messages",
                                  {"recipient": {"id": str(recipient)}, "message": {"text": text[i:i + 900]}},
                                  self.c("access_token"))

    async def send_message(self, recipient_id: str, text: str) -> str:
        await self.send_to(recipient_id, text)
        return "Message Instagram envoyé."

    async def profile(self) -> str:
        info = await self.graph_get(f"{self.base}/me", self.c("access_token"),
                                    {"fields": "username,name,followers_count,follows_count,media_count"})
        return (f"@{info.get('username')} — {info.get('followers_count', '?')} abonnés, "
                f"{info.get('follows_count', '?')} abonnements, {info.get('media_count', '?')} publications.")

    async def notify(self, text: str) -> None:
        if not self.c("default_recipient"):
            raise RuntimeError("Aucun destinataire par défaut configuré")
        await self.send_to(self.c("default_recipient"), text)

    def parse_incoming(self, data: dict) -> list[tuple[str, str, str]]:
        out = []
        for entry in data.get("entry", []):
            me = str(entry.get("id", ""))
            for ev in entry.get("messaging", []):
                msg = ev.get("message", {})
                sender = str(ev.get("sender", {}).get("id", ""))
                if msg.get("is_echo") or sender == me or not msg.get("text"):
                    continue
                out.append((sender, msg["text"], ""))
        return out

    async def test(self) -> str:
        return await self.profile()
