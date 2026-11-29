"""Socle commun des intégrations (e-mail, Discord, WhatsApp, Instagram, ...)."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Callable, TYPE_CHECKING

if TYPE_CHECKING:
    from fastapi import Request, Response


@dataclass
class Field:
    key: str
    label: str
    type: str = "text"          # text | password | number | bool | textarea | select
    required: bool = False
    default: Any = None
    help: str = ""
    options: list[str] = field(default_factory=list)

    @property
    def secret(self) -> bool:
        return self.type == "password"

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["secret"] = self.secret
        return d


@dataclass
class ToolDef:
    """Outil exposé au LLM. `handler` est le nom d'une méthode async de l'intégration."""
    action: str
    description: str
    handler: str
    properties: dict[str, Any] = field(default_factory=dict)
    required: list[str] = field(default_factory=list)
    sensitive: bool = False     # action qui écrit/envoie quelque chose vers l'extérieur


# Champs communs aux intégrations qui reçoivent des messages
INCOMING_FIELDS = [
    Field("auto_reply", "Répondre automatiquement aux messages reçus", "bool", default=False),
    Field("allowed_senders", "Expéditeurs autorisés", "text",
          help="Identifiants séparés par des virgules. Vide = tout le monde peut discuter (sans outils)."),
    Field("allow_tools", "Autoriser les outils pour les expéditeurs autorisés", "bool", default=False,
          help="Permet à un expéditeur de confiance de déclencher des actions (envoi d'e-mails, domotique...)."),
]


class Integration:
    type: str = ""
    label: str = ""
    icon: str = "plug"
    description: str = ""
    doc: str = ""
    fields: list[Field] = []
    tools: list[ToolDef] = []
    can_notify: bool = False
    has_webhook: bool = False
    has_listener: bool = False
    oauth: str | None = None        # fournisseur OAuth (connexion par fenêtre) : "google", "microsoft"

    def __init__(self, instance: dict[str, Any], manager):
        self.id: str = instance["id"]
        self.name: str = instance.get("name") or self.label
        self.enabled: bool = bool(instance.get("enabled", True))
        self.cfg: dict[str, Any] = {f.key: f.default for f in self.fields}
        self.cfg.update(instance.get("config", {}))
        self.manager = manager
        self.status: str = "inactif"
        self.links: dict[str, str] = {}      # liens utiles affichés dans le panel (installation, etc.)

    # -- utilitaires ------------------------------------------------------------
    def c(self, key: str, default: Any = None) -> Any:
        v = self.cfg.get(key)
        return default if v in (None, "") else v

    def log(self, message: str, level: str = "info") -> None:
        from ..db import db
        db.log(f"{self.type}:{self.name}", message, level)

    def allowed(self, sender: str) -> bool:
        allow = [s.strip().lower() for s in str(self.c("allowed_senders", "")).split(",") if s.strip()]
        return not allow or sender.strip().lower() in allow

    def trusted(self, sender: str) -> bool:
        allow = [s.strip().lower() for s in str(self.c("allowed_senders", "")).split(",") if s.strip()]
        return bool(allow) and sender.strip().lower() in allow and bool(self.c("allow_tools", False))

    async def handle_incoming(self, sender: str, text: str, sender_name: str = "") -> str | None:
        """Fait répondre Jarvis à un message entrant. Renvoie la réponse ou None si ignoré."""
        if not self.c("auto_reply", False) or not text.strip():
            return None
        if not self.allowed(sender):
            self.log(f"Message ignoré de {sender} (non autorisé)")
            return None
        from ..assistant import assistant
        who = sender_name or sender
        result = await assistant.ask(
            text,
            source=self.type,
            conversation_id=f"{self.id}:{sender}",
            allow_tools=self.trusted(sender),
            extra_context=f"Message reçu via {self.label} de « {who} ».",
        )
        self.log(f"Réponse envoyée à {who}")
        return result["reply"]

    # -- à surcharger -------------------------------------------------------------
    async def test(self) -> str:
        return "OK"

    async def start(self) -> None:
        self.status = "actif"

    async def stop(self) -> None:
        self.status = "arrêté"

    async def notify(self, text: str) -> None:
        raise NotImplementedError

    async def webhook(self, request: "Request") -> "Response":
        from fastapi import Response
        return Response(status_code=404)

    @classmethod
    def describe(cls) -> dict[str, Any]:
        return {
            "type": cls.type, "label": cls.label, "icon": cls.icon, "description": cls.description,
            "doc": cls.doc, "fields": [f.to_dict() for f in cls.fields],
            "tools": [{"name": f"{cls.type}_{t.action}", "description": t.description} for t in cls.tools],
            "can_notify": cls.can_notify, "has_webhook": cls.has_webhook, "has_listener": cls.has_listener,
            "oauth": cls.oauth,
        }


def split_list(value: Any) -> list[str]:
    return [s.strip() for s in str(value or "").split(",") if s.strip()]


Handler = Callable[..., Any]
