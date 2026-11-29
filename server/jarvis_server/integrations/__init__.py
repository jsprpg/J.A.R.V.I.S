"""Gestionnaire des intégrations : chargement, démarrage, outils LLM, notifications."""
from __future__ import annotations

import secrets
from typing import Any

from ..config import config
from ..db import db
from .base import Integration, ToolDef
from .discord import DiscordIntegration
from .google import GoogleIntegration
from .mail import EmailIntegration
from .microsoft import MicrosoftIntegration
from .homeassistant import HomeAssistantIntegration
from .instagram import InstagramIntegration
from .messenger import MessengerIntegration
from .slack import SlackIntegration
from .telegram import TelegramIntegration
from .webhook import WebhookIntegration
from .whatsapp import WhatsAppIntegration

TYPES: dict[str, type[Integration]] = {cls.type: cls for cls in [
    GoogleIntegration, MicrosoftIntegration, EmailIntegration, DiscordIntegration, WhatsAppIntegration, InstagramIntegration, MessengerIntegration,
    TelegramIntegration, SlackIntegration, HomeAssistantIntegration, WebhookIntegration,
]}


class IntegrationManager:
    def __init__(self):
        self.instances: dict[str, Integration] = {}

    # -- cycle de vie -------------------------------------------------------------
    async def load(self) -> None:
        await self.stop_all()
        self.instances = {}
        for inst in config.get("integrations", []):
            cls = TYPES.get(inst.get("type"))
            if not cls:
                continue
            obj = cls(inst, self)
            self.instances[obj.id] = obj
            if obj.enabled:
                try:
                    await obj.start()
                except Exception as e:  # une intégration cassée ne doit pas bloquer le serveur
                    obj.status = f"erreur : {e}"
                    obj.log(f"Démarrage impossible : {e}", "error")

    async def stop_all(self) -> None:
        for obj in self.instances.values():
            try:
                await obj.stop()
            except Exception:
                pass

    # -- CRUD -----------------------------------------------------------------------
    def public_list(self) -> list[dict[str, Any]]:
        out = []
        for inst in config.get("integrations", []):
            cls = TYPES.get(inst.get("type"))
            if not cls:
                continue
            masked = {}
            for f in cls.fields:
                v = inst.get("config", {}).get(f.key, f.default)
                masked[f.key] = ("••••••••" if v else "") if f.secret else v
            obj = self.instances.get(inst["id"])
            out.append({
                "id": inst["id"], "type": inst["type"], "name": inst.get("name") or cls.label,
                "enabled": inst.get("enabled", True), "config": masked,
                "status": obj.status if obj else "inactif",
                "links": obj.links if obj and obj.enabled else {},
                "oauth": cls.oauth,
                "account": (inst.get("config", {}).get("oauth") or {}).get("account", ""),
                "webhook_path": f"/webhooks/{inst['id']}" if cls.has_webhook else None,
            })
        return out

    async def create(self, type_: str, name: str, cfg: dict[str, Any], enabled: bool = True) -> str:
        if type_ not in TYPES:
            raise ValueError(f"Type d'intégration inconnu : {type_}")
        inst_id = f"{type_}-{secrets.token_hex(3)}"
        items = config.get("integrations", [])
        items.append({"id": inst_id, "type": type_, "name": name or TYPES[type_].label,
                      "enabled": enabled, "config": self._clean(type_, cfg, {})})
        config.set("integrations", items)
        await self.load()
        db.log("integrations", f"Intégration ajoutée : {name} ({type_})")
        return inst_id

    async def update(self, inst_id: str, name: str | None, cfg: dict[str, Any] | None, enabled: bool | None) -> None:
        items = config.get("integrations", [])
        for inst in items:
            if inst["id"] == inst_id:
                if name is not None:
                    inst["name"] = name
                if enabled is not None:
                    inst["enabled"] = enabled
                if cfg is not None:
                    inst["config"] = self._clean(inst["type"], cfg, inst.get("config", {}))
                break
        else:
            raise KeyError(inst_id)
        config.set("integrations", items)
        await self.load()

    async def delete(self, inst_id: str) -> None:
        items = [i for i in config.get("integrations", []) if i["id"] != inst_id]
        config.set("integrations", items)
        rep = config.get("reports")
        rep["send_to"] = [x for x in rep.get("send_to", []) if x != inst_id]
        config.set("reports", rep)
        await self.load()

    # -- comptes connectés par fenêtre (OAuth) --------------------------------------------
    async def save_oauth_account(self, type_: str, tokens: dict[str, Any], inst_id: str | None = None) -> str:
        """Crée l'intégration (ou met à jour ses jetons si on se reconnecte)."""
        items = config.get("integrations", [])
        target = next((i for i in items if i["id"] == inst_id), None) if inst_id else None
        if target is None and tokens.get("account"):     # même compte déjà connecté : on le réutilise
            target = next((i for i in items if i["type"] == type_
                           and (i.get("config", {}).get("oauth") or {}).get("account") == tokens["account"]), None)
        if target is None:
            inst_id = f"{type_}-{secrets.token_hex(3)}"
            cfg = self._clean(type_, {}, {})
            cfg["oauth"] = tokens
            name = tokens.get("account") or TYPES[type_].label
            items.append({"id": inst_id, "type": type_, "name": name, "enabled": True, "config": cfg})
        else:
            inst_id = target["id"]
            target.setdefault("config", {})["oauth"] = tokens
            target["enabled"] = True
        config.set("integrations", items)
        await self.load()
        return inst_id

    def persist_oauth(self, inst_id: str, tokens: dict[str, Any]) -> None:
        """Enregistre des jetons renouvelés sans redémarrer les intégrations."""
        items = config.get("integrations", [])
        for inst in items:
            if inst["id"] == inst_id:
                inst.setdefault("config", {})["oauth"] = tokens
        config.set("integrations", items)
        if inst_id in self.instances:
            self.instances[inst_id].cfg["oauth"] = tokens

    @staticmethod
    def _clean(type_: str, cfg: dict[str, Any], previous: dict[str, Any]) -> dict[str, Any]:
        out = {}
        if previous.get("oauth"):
            out["oauth"] = previous["oauth"]               # jetons OAuth : jamais modifiés par le formulaire
        for f in TYPES[type_].fields:
            v = cfg.get(f.key, previous.get(f.key, f.default))
            if f.secret and v == "••••••••":          # champ secret non modifié
                v = previous.get(f.key, "")
            if f.type == "bool":
                v = bool(v)
            elif f.type == "number" and v not in (None, ""):
                v = float(v) if "." in str(v) else int(v)
            out[f.key] = v
        return out

    async def test(self, inst_id: str) -> str:
        obj = self.instances.get(inst_id)
        if not obj:
            raise KeyError(inst_id)
        return await obj.test()

    # -- outils pour le LLM -----------------------------------------------------------
    def _active_by_type(self) -> dict[str, list[Integration]]:
        groups: dict[str, list[Integration]] = {}
        for obj in self.instances.values():
            if obj.enabled:
                groups.setdefault(obj.type, []).append(obj)
        return groups

    def tool_schemas(self) -> list[dict[str, Any]]:
        schemas = []
        for type_, objs in self._active_by_type().items():
            cls = TYPES[type_]
            for t in cls.tools:
                props = dict(t.properties)
                if len(objs) > 1:
                    props["account"] = {"type": "string", "enum": [o.name for o in objs],
                                        "description": "Compte à utiliser"}
                schemas.append({"type": "function", "function": {
                    "name": f"{type_}_{t.action}",
                    "description": f"[{cls.label}] {t.description}",
                    "parameters": {"type": "object", "properties": props, "required": t.required},
                }})
        return schemas

    async def call_tool(self, name: str, args: dict[str, Any]) -> str:
        for type_, objs in self._active_by_type().items():
            prefix = f"{type_}_"
            if not name.startswith(prefix):
                continue
            action = name[len(prefix):]
            tool: ToolDef | None = next((t for t in TYPES[type_].tools if t.action == action), None)
            if not tool:
                continue
            account = args.pop("account", None)
            obj = next((o for o in objs if o.name == account), objs[0])
            try:
                result = await getattr(obj, tool.handler)(**args)
                obj.log(f"Outil {name} exécuté")
                return str(result)
            except TypeError as e:
                return f"Paramètres invalides pour {name} : {e}"
            except Exception as e:
                obj.log(f"Erreur outil {name} : {e}", "error")
                return f"Erreur : {e}"
        return f"Outil inconnu : {name}"

    # -- notifications ---------------------------------------------------------------
    async def notify(self, inst_ids: list[str], text: str) -> list[str]:
        errors = []
        for inst_id in inst_ids:
            obj = self.instances.get(inst_id)
            if not obj or not obj.enabled or not obj.can_notify:
                continue
            try:
                await obj.notify(text)
            except Exception as e:
                errors.append(f"{obj.name} : {e}")
                obj.log(f"Notification impossible : {e}", "error")
        return errors

    def notifiers(self) -> list[dict[str, str]]:
        return [{"id": o.id, "name": o.name, "type": o.type} for o in self.instances.values() if o.can_notify]


manager = IntegrationManager()

__all__ = ["manager", "TYPES", "IntegrationManager"]
