"""Canal en direct : le serveur publie des événements (minuteurs, écriture de code, scène 3D…), les écrans
(logiciel PC, panel, studio, appli mobile) les reçoivent par longue attente sur GET /api/live.

Chaque événement porte un numéro croissant ; un client demande « tout ce qui suit le n° X » pour les sujets qui
l'intéressent (préfixes : « timer », « code:monprojet », « 3d »…). Rien n'est conservé sur disque : les 3 000
derniers événements restent en mémoire.
"""
from __future__ import annotations

import asyncio
import time
from collections import deque
from typing import Any

MAX_EVENTS = 3000
MAX_PAYLOAD = 300_000            # au-delà, l'événement dit seulement « à recharger » (ex. gros fichier)


class Bus:
    def __init__(self) -> None:
        self.events: deque[dict[str, Any]] = deque(maxlen=MAX_EVENTS)
        self.seq = 0
        self.boot = int(time.time())         # change à chaque démarrage : le client sait qu'il doit tout recharger
        self._cond: asyncio.Condition | None = None

    def _condition(self) -> asyncio.Condition:
        if self._cond is None:
            self._cond = asyncio.Condition()
        return self._cond

    def publish(self, topic: str, data: dict[str, Any]) -> int:
        """Publie depuis la boucle asyncio (ou un fil : passer par publish_threadsafe)."""
        self.seq += 1
        ev = {"seq": self.seq, "topic": topic, "t": time.time(), **data}
        if len(repr(data)) > MAX_PAYLOAD:
            ev = {"seq": self.seq, "topic": topic, "t": ev["t"], "type": data.get("type", ""),
                  "path": data.get("path"), "reload": True}
        self.events.append(ev)
        cond = self._condition()

        async def _wake() -> None:
            async with cond:
                cond.notify_all()
        try:
            asyncio.get_running_loop().create_task(_wake())
        except RuntimeError:
            pass
        return self.seq

    def publish_threadsafe(self, loop: asyncio.AbstractEventLoop, topic: str, data: dict[str, Any]) -> None:
        loop.call_soon_threadsafe(self.publish, topic, data)

    def _after(self, since: int, topics: list[str]) -> list[dict[str, Any]]:
        return [e for e in self.events if e["seq"] > since and (not topics or any(
            e["topic"] == t or e["topic"].startswith(t.rstrip("*")) for t in topics))]

    async def wait(self, since: int, topics: list[str], timeout: float = 25.0) -> dict[str, Any]:
        if since > self.seq:                 # le serveur a redémarré : on repart du numéro actuel
            since = self.seq
        found = self._after(since, topics)
        if not found:
            cond = self._condition()
            try:
                async with cond:
                    await asyncio.wait_for(cond.wait_for(lambda: bool(self._after(since, topics))), timeout)
            except asyncio.TimeoutError:
                pass
            found = self._after(since, topics)
        return {"seq": self.seq, "boot": self.boot, "events": found[-500:]}


bus = Bus()
