"""Minuteurs côté PC : écoute le canal en direct du serveur (GET /api/live, sujet « timer ») et fait sonner le
logiciel — bandeau avec Arrêter / +5 min, carillon répété, puis la phrase dite par la voix de Jarvis."""
from __future__ import annotations

import logging
import threading
import time
from typing import TYPE_CHECKING

import httpx

if TYPE_CHECKING:
    from .voice import UI, VoiceEngine

log = logging.getLogger("jarvis.timers")
RING_MAX = 120                    # carillon pendant 2 minutes au plus (la sonnerie reste visible)


class TimerWatch(threading.Thread):
    def __init__(self, engine: "VoiceEngine", ui: "UI"):
        super().__init__(daemon=True, name="jarvis-timers")
        self.engine = engine
        self.ui = ui
        self.ringing: dict[str, threading.Event] = {}
        self.stop_flag = threading.Event()

    def _conn(self) -> tuple[str, str]:
        s = self.engine.settings
        return (s.get("server_url") or "").rstrip("/"), s.get("token") or ""

    def run(self) -> None:
        seq: int | None = None
        boot = None
        while not self.stop_flag.is_set():
            url, token = self._conn()
            if not url or not token:
                time.sleep(5)
                continue
            try:
                with httpx.Client(timeout=httpx.Timeout(40, connect=8),
                                  headers={"Authorization": f"Bearer {token}"}) as c:
                    if seq is None:
                        seq = c.get(f"{url}/api/live", params={"since": 999999999, "timeout": 0}).json()["seq"]
                    r = c.get(f"{url}/api/live", params={"since": seq, "topics": "timer", "timeout": 25})
                    if r.status_code == 401:
                        time.sleep(30)
                        continue
                    d = r.json()
                if boot is not None and d.get("boot") != boot:    # serveur redémarré : numérotation repartie
                    seq = None
                boot = d.get("boot")
                if seq is not None:
                    seq = d["seq"]
                for ev in d.get("events", []):
                    self._handle(ev)
            except Exception as e:                                 # serveur absent : on réessaie calmement
                log.debug("canal en direct : %s", e)
                time.sleep(5)

    # ----- évènements ------------------------------------------------------------------------------
    def _handle(self, ev: dict) -> None:
        kind = ev.get("type")
        if kind == "ring":
            stop = threading.Event()
            self.ringing[ev["id"]] = stop
            self.ui.js("timerRing", ev)
            threading.Thread(target=self._chime_loop, args=(ev, stop), daemon=True).start()
        elif kind == "result":
            self.ui.js("timerResult", ev)
            self._say(ev.get("say", ""))
        elif kind == "stopped":
            stop = self.ringing.pop(ev.get("id", ""), None)
            if stop:
                stop.set()
            self.ui.js("timerStopped", ev.get("id", ""))

    def _chime_loop(self, ev: dict, stop: threading.Event) -> None:
        said = False
        t0 = time.time()
        while not stop.is_set() and time.time() - t0 < RING_MAX:
            if not self.engine.busy and not self.engine.speaking:
                self.engine._chime()
                if not said and ev.get("say"):
                    said = True
                    self._say(ev["say"])
            stop.wait(2.5)

    def _say(self, text: str) -> None:
        if text and not self.engine.busy:
            try:
                self.engine.speak(text)
            except Exception as e:
                log.warning("Minuteur : voix impossible : %s", e)

    def action(self, tid: str, what: str) -> dict:
        """Bouton du bandeau : arrêter la sonnerie ou la repousser de 5 minutes."""
        stop = self.ringing.pop(tid, None)
        if stop:
            stop.set()
        url, token = self._conn()
        try:
            with httpx.Client(timeout=10, headers={"Authorization": f"Bearer {token}"}) as c:
                if what == "snooze":
                    c.post(f"{url}/api/timers/{tid}/snooze", json={"minutes": 5})
                else:
                    c.post(f"{url}/api/timers/{tid}/stop", json={})
            return {"ok": True}
        except httpx.HTTPError as e:
            return {"ok": False, "message": str(e)}
