"""Compte WhatsApp via l'API officielle WhatsApp Business Cloud (Meta)."""
from __future__ import annotations

from .base import Field, ToolDef
from .meta import GRAPH_VERSION, META_COMMON_FIELDS, MetaIntegration


class WhatsAppIntegration(MetaIntegration):
    type = "whatsapp"
    label = "WhatsApp"
    icon = "whatsapp"
    description = "WhatsApp Business Cloud API : envoi de messages et réponses automatiques."
    doc = ("developers.facebook.com → Créer une app → WhatsApp. Récupérez l'ID du numéro et un jeton d'accès "
           "permanent (utilisateur système). Webhook : https://VOTRE-DOMAINE/webhooks/<id>, champ « messages ». "
           "Expéditeurs autorisés = numéros au format international sans + (ex. 33612345678).")
    fields = [
        Field("phone_number_id", "ID du numéro de téléphone", required=True),
        Field("access_token", "Jeton d'accès", "password", required=True),
        Field("default_recipient", "Destinataire par défaut (rapports)", help="Ex. 33612345678"),
        *META_COMMON_FIELDS,
    ]
    tools = [
        ToolDef("send_message", "Envoie un message WhatsApp à un numéro (format international sans +).",
                "send_message", {"to": {"type": "string"}, "text": {"type": "string"}}, ["to", "text"],
                sensitive=True),
    ]

    @property
    def _url(self) -> str:
        return f"https://graph.facebook.com/{GRAPH_VERSION}/{self.c('phone_number_id')}/messages"

    async def send_to(self, recipient: str, text: str) -> None:
        to = "".join(ch for ch in str(recipient) if ch.isdigit())
        for i in range(0, len(text), 4000):
            await self.graph_post(self._url, {
                "messaging_product": "whatsapp", "recipient_type": "individual", "to": to,
                "type": "text", "text": {"preview_url": False, "body": text[i:i + 4000]},
            }, self.c("access_token"))

    async def send_message(self, to: str, text: str) -> str:
        await self.send_to(to, text)
        return f"Message WhatsApp envoyé à {to}."

    async def notify(self, text: str) -> None:
        if not self.c("default_recipient"):
            raise RuntimeError("Aucun destinataire par défaut configuré")
        await self.send_to(self.c("default_recipient"), text)

    def parse_incoming(self, data: dict) -> list[tuple[str, str, str]]:
        out = []
        for entry in data.get("entry", []):
            for change in entry.get("changes", []):
                value = change.get("value", {})
                names = {c.get("wa_id"): c.get("profile", {}).get("name", "") for c in value.get("contacts", [])}
                for msg in value.get("messages", []):
                    if msg.get("type") == "text":
                        sender = msg.get("from", "")
                        out.append((sender, msg["text"].get("body", ""), names.get(sender, "")))
        return out

    async def test(self) -> str:
        info = await self.graph_get(f"https://graph.facebook.com/{GRAPH_VERSION}/{self.c('phone_number_id')}",
                                    self.c("access_token"))
        return f"Numéro connecté : {info.get('display_phone_number', info.get('id'))} ({info.get('verified_name', '')})"
