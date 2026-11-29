"""Outils exécutés par le logiciel PC (Blender…) au milieu d'une réponse de Jarvis.

Le modèle tourne sur le serveur mais certains logiciels sont sur le PC de l'utilisateur. Le client annonce ses
outils dans sa requête /api/chat ; quand le modèle en appelle un, la requête HTTP se termine avec
{"pending": {"session", "call": {id, name, args}}}. Le client exécute l'outil puis envoie le résultat à
/api/chat/continue, qui renvoie l'appel suivant ou la réponse finale. Aucune connexion permanente n'est
nécessaire et le serveur reste joignable derrière n'importe quel proxy.
"""
from __future__ import annotations

import asyncio
import re
import secrets
import time
from typing import Any, Awaitable, Callable

CALL_TIMEOUT = 900          # un rendu 3D peut être long
SESSION_TTL = 3600
NAME_RE = re.compile(r"^[a-z][a-z0-9_]{2,40}$")
MAX_TOOLS = 24


class ClientGone(RuntimeError):
    pass


class Session:
    def __init__(self) -> None:
        self.id = secrets.token_urlsafe(16)
        self.events: asyncio.Queue[dict] = asyncio.Queue()
        self.waiting: dict[str, asyncio.Future] = {}
        self.task: asyncio.Task | None = None
        self.created = time.time()


SESSIONS: dict[str, Session] = {}


def clean_schemas(raw: list[Any], reserved: set[str]) -> list[dict]:
    """Garde des définitions d'outils valides, sans écraser un outil du serveur."""
    out, seen = [], set()
    for t in raw[:MAX_TOOLS]:
        fn = (t or {}).get("function") if isinstance(t, dict) else None
        if not isinstance(fn, dict):
            continue
        name = str(fn.get("name") or "")
        if not NAME_RE.match(name) or name in reserved or name in seen:
            continue
        params = fn.get("parameters") if isinstance(fn.get("parameters"), dict) else {"type": "object",
                                                                                        "properties": {}}
        seen.add(name)
        out.append({"type": "function", "function": {"name": name, "description": str(fn.get("description") or "")[:1500],
                                                     "parameters": params}})
    return out


def _reap() -> None:
    now = time.time()
    for sid, s in list(SESSIONS.items()):
        if now - s.created > SESSION_TTL and (not s.task or s.task.done()):
            SESSIONS.pop(sid, None)


async def _next(s: Session) -> dict:
    ev = await s.events.get()
    if ev["type"] == "call":
        return {"pending": {"session": s.id, "call": ev["call"]}}
    SESSIONS.pop(s.id, None)
    if ev["type"] == "error":
        raise ev["error"]
    return ev["result"]


async def start(run: Callable[[Callable[[str, dict], Awaitable[str]]], Awaitable[dict]]) -> dict:
    """Lance une réponse de Jarvis capable d'appeler des outils du logiciel PC ; renvoie le premier évènement."""
    _reap()
    s = Session()
    SESSIONS[s.id] = s

    async def call(name: str, args: dict) -> str | tuple[str, list[str]]:
        cid = secrets.token_hex(6)
        fut = asyncio.get_running_loop().create_future()
        s.waiting[cid] = fut
        await s.events.put({"type": "call", "call": {"id": cid, "name": name, "args": args}})
        try:
            return await asyncio.wait_for(fut, CALL_TIMEOUT)
        except asyncio.TimeoutError:
            return "Erreur : le logiciel PC n'a pas répondu (fermé ou bloqué)."
        finally:
            s.waiting.pop(cid, None)

    async def runner() -> None:
        try:
            await s.events.put({"type": "done", "result": await run(call)})
        except Exception as e:                       # remonté au client par la requête en cours
            await s.events.put({"type": "error", "error": e})

    s.task = asyncio.create_task(runner())
    return await _next(s)


async def resume(session_id: str, call_id: str, result: str, images: list[str] | None = None) -> dict:
    s = SESSIONS.get(session_id)
    if not s:
        raise ClientGone("Session expirée")
    fut = s.waiting.get(call_id)
    if not fut or fut.done():
        raise ClientGone("Appel inconnu ou déjà traité")
    fut.set_result((str(result)[:20000], list(images or [])))
    return await _next(s)
