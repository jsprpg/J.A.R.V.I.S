"""Réponse en continu : Jarvis commence à parler dès sa première phrase écrite.

POST /api/chat/stream renvoie une suite de lignes JSON (NDJSON) :
  {"type": "sentence", "text": "…"}     phrase prête à être lue à voix haute (sans markdown ni liens)
  {"type": "call", "session": "…", "call": {id, name, args}}   outil à exécuter par l'appareil (PC, téléphone)
  {"type": "done", "result": {…}}        réponse complète, même forme que /api/chat
  {"type": "error", "detail": "…"}
Le résultat d'un outil de l'appareil est renvoyé à POST /api/chat/result ; le flux continue tout seul.
"""
from __future__ import annotations

import asyncio
import re
import secrets
import time
from typing import Any, Callable

CALL_TIMEOUT = 900
_STREAMS: dict[str, dict[str, Any]] = {}

_END = re.compile(r"([.!?…]+[»\")]*|:)(\s+)|\n+")
_SOFT = re.compile(r"[,;]\s+")
_MD = re.compile(r"[*_`#>|]+")
_URL = re.compile(r"https?://\S+|www\.\S+")


def speakable(text: str) -> str:
    """Texte à lire : sans liens ni symboles de mise en forme."""
    t = _URL.sub("", text)
    t = _MD.sub(" ", t)
    t = re.sub(r"^\s*[-•]\s+", "", t, flags=re.M)
    return re.sub(r"\s+", " ", t).strip()


class SentenceSplitter:
    """Reçoit le texte au fil de l'écriture et rend des phrases complètes. La première phrase part dès qu'elle est
    finie (même courte) ; les suivantes sont regroupées jusqu'à ~60 caractères pour une voix plus naturelle."""

    def __init__(self, emit: Callable[[str], None]) -> None:
        self.emit = emit
        self.buf = ""
        self.sent = 0

    def feed(self, delta: str) -> None:
        self.buf += delta
        while True:
            cut = None
            for m in _END.finditer(self.buf):
                piece = self.buf[:m.end()]
                if len(piece.strip()) >= (8 if self.sent == 0 else 60) and not re.search(r"\b(M|Mme|Dr|St|etc)\.\s*$",
                                                                                          piece.strip()):
                    cut = m.end()
                    break
            if cut is None and self.sent == 0:
                # début de réponse long : on part dès la première virgule (la voix démarre bien plus tôt)
                m = _SOFT.search(self.buf, 40)
                if m and m.start() <= 140:
                    cut = m.end()
            if cut is None:
                return
            self._out(self.buf[:cut])
            self.buf = self.buf[cut:]

    def flush(self) -> None:
        if self.buf.strip():
            self._out(self.buf)
        self.buf = ""

    def _out(self, piece: str) -> None:
        text = speakable(piece)
        if re.search(r"[\w\d]", text):
            self.sent += 1
            self.emit(text)


def open_session(push: Callable[[dict], None]) -> tuple[str, Callable]:
    """Session pour les outils de l'appareil : l'appel part dans le flux, la réponse arrive par deliver()."""
    sid = secrets.token_urlsafe(16)
    st = {"waiting": {}, "created": time.time()}
    _STREAMS[sid] = st
    for old, v in list(_STREAMS.items()):            # ménage des sessions abandonnées
        if time.time() - v["created"] > 3 * 3600:
            _STREAMS.pop(old, None)

    async def call(name: str, args: dict) -> Any:
        cid = secrets.token_hex(6)
        fut = asyncio.get_running_loop().create_future()
        st["waiting"][cid] = fut
        push({"type": "call", "session": sid, "call": {"id": cid, "name": name, "args": args}})
        try:
            out, images = await asyncio.wait_for(fut, CALL_TIMEOUT)
        except asyncio.TimeoutError:
            return "Erreur : l'appareil n'a pas répondu (fermé ou bloqué)."
        finally:
            st["waiting"].pop(cid, None)
        return (out, images) if images else out

    return sid, call


def close_session(sid: str) -> None:
    st = _STREAMS.pop(sid, None)
    for fut in (st or {}).get("waiting", {}).values():
        if not fut.done():
            fut.set_result(("Erreur : la conversation a été interrompue.", []))


def deliver(sid: str, call_id: str, result: str, images: list[str] | None = None) -> bool:
    fut = (_STREAMS.get(sid) or {}).get("waiting", {}).get(call_id)
    if not fut or fut.done():
        return False
    fut.set_result((str(result)[:20000], list(images or [])))
    return True
