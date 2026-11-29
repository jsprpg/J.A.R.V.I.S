"""Domotique via Home Assistant (lumières, prises, volets, scènes...)."""
from __future__ import annotations

import httpx

from .base import Field, Integration, ToolDef


class HomeAssistantIntegration(Integration):
    type = "homeassistant"
    label = "Home Assistant"
    icon = "home"
    description = "Contrôle de la maison : « Jarvis, allume la lumière du salon »."
    doc = "Profil Home Assistant → Sécurité → Jetons d'accès longue durée."
    fields = [
        Field("url", "URL de Home Assistant", required=True, default="http://homeassistant.local:8123"),
        Field("token", "Jeton d'accès longue durée", "password", required=True),
        Field("domains", "Domaines exposés", default="light,switch,cover,climate,scene,script,media_player,fan",
              help="Limite les entités visibles par Jarvis."),
    ]
    tools = [
        ToolDef("list_entities", "Liste les appareils domotiques disponibles et leur état.", "list_entities",
                {"domain": {"type": "string", "description": "Filtre optionnel (light, switch...)"}}),
        ToolDef("get_state", "Donne l'état d'une entité Home Assistant.", "get_state",
                {"entity_id": {"type": "string"}}, ["entity_id"]),
        ToolDef("call_service", "Exécute une action domotique (ex. domain=light service=turn_on).",
                "call_service",
                {"domain": {"type": "string"}, "service": {"type": "string"}, "entity_id": {"type": "string"},
                 "data": {"type": "object", "description": "Paramètres supplémentaires (brightness_pct...)"}},
                ["domain", "service", "entity_id"], sensitive=True),
    ]

    async def _req(self, method: str, path: str, **kw):
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.request(method, self.c("url").rstrip("/") + path,
                                     headers={"Authorization": f"Bearer {self.c('token')}"}, **kw)
        if r.status_code >= 400:
            raise RuntimeError(f"Home Assistant {r.status_code} : {r.text[:200]}")
        return r.json()

    def _domains(self) -> set[str]:
        return {d.strip() for d in str(self.c("domains", "")).split(",") if d.strip()}

    async def list_entities(self, domain: str | None = None) -> str:
        states = await self._req("GET", "/api/states")
        allowed = self._domains()
        lines = []
        for s in states:
            d = s["entity_id"].split(".")[0]
            if (allowed and d not in allowed) or (domain and d != domain):
                continue
            name = s.get("attributes", {}).get("friendly_name", "")
            lines.append(f"{s['entity_id']} ({name}) : {s['state']}")
        return "\n".join(lines[:150]) or "Aucune entité."

    async def get_state(self, entity_id: str) -> str:
        s = await self._req("GET", f"/api/states/{entity_id}")
        return f"{entity_id} : {s['state']} {s.get('attributes', {})}"

    async def call_service(self, domain: str, service: str, entity_id: str, data: dict | None = None) -> str:
        allowed = self._domains()
        if allowed and domain not in allowed and entity_id.split(".")[0] not in allowed:
            return f"Le domaine {domain} n'est pas autorisé."
        await self._req("POST", f"/api/services/{domain}/{service}", json={"entity_id": entity_id, **(data or {})})
        return f"Action {domain}.{service} exécutée sur {entity_id}."

    async def test(self) -> str:
        data = await self._req("GET", "/api/config")
        return f"Connecté à Home Assistant « {data.get('location_name')} » (version {data.get('version')})."
