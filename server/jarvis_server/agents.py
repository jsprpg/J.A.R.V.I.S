"""Agents spécialisés (unité de code, unité 3D) : un modèle au choix, des outils dédiés, et chaque étape diffusée en
direct (ce que l'IA lit, écrit, construit) pour que l'utilisateur la regarde travailler dans le Studio.

Une tâche tourne en arrière-plan : la conversation principale de Jarvis peut la lancer et répondre tout de suite.
Une seule tâche à la fois par espace (un projet de code, la scène 3D) ; elle peut être arrêtée depuis le Studio.
"""
from __future__ import annotations

import asyncio
import json
import time
from typing import Any, Awaitable, Callable

from . import llm
from .bus import bus
from .config import config
from .db import db

Executor = Callable[[str, dict], Awaitable[Any]]
_tasks: dict[str, asyncio.Task] = {}
_last_reply: dict[str, str] = {}
_last_tools: dict[str, list[str]] = {}


def busy(key: str) -> bool:
    t = _tasks.get(key)
    return bool(t and not t.done())


def stop(key: str) -> bool:
    t = _tasks.get(key)
    if t and not t.done():
        t.cancel()
        return True
    return False


def stop_all() -> list[str]:
    """Arrête toutes les IA de fond (code, 3D, tâches)."""
    return [k for k in list(_tasks) if stop(k)]


def _short(args: dict) -> str:
    """Résumé lisible des arguments d'un outil pour le fil d'activité (sans recopier un fichier entier)."""
    parts = []
    for k, v in (args or {}).items():
        if isinstance(v, str):
            v = v if len(v) <= 80 else f"{len(v.splitlines())} lignes"
        elif isinstance(v, (list, dict)):
            v = json.dumps(v, ensure_ascii=False)
            v = v if len(v) <= 80 else v[:77] + "…"
        parts.append(f"{k}={v}")
    return ", ".join(parts)[:200]


def _clean(text: str) -> str:
    from .assistant import _clean_reply
    return _clean_reply(text or "")


async def run(key: str, *, topic: str, model: str, system: str, tools: list[dict], execute: Executor, text: str,
              conv_id: str, source: str, max_rounds: int = 30, num_ctx: int = 16384,
              sees_images: bool = False, think: bool = False) -> str:
    """Boucle modèle ↔ outils. execute() renvoie du texte, ou (texte, [images base64]) pour un rendu à vérifier."""
    model = model or config.data["model"]
    bus.publish(topic, {"type": "agent", "state": "start", "text": text, "model": model})
    history = db.history(conv_id, limit=16)
    messages: list[dict[str, Any]] = [{"role": "system", "content": system}]
    messages += [{"role": h["role"], "content": h["content"]} for h in history]
    messages.append({"role": "user", "content": text})
    db.add_message(conv_id, source, "user", text)
    reply, nudged, looks = "", 0, 0
    used: list[str] = []
    last_err, same_err = "", 0
    try:
        for step in range(max_rounds):
            t0 = time.perf_counter()
            # Flux : la réflexion et le texte de l'IA s'affichent dans le Studio pendant qu'elle les écrit
            bus.publish(topic, {"type": "agent", "state": "step", "n": step + 1})
            pending: dict[str, list[str]] = {"think": [], "text": []}
            last_flush = [time.monotonic()]

            def flush() -> None:
                for kind, parts in pending.items():
                    if parts:
                        bus.publish(topic, {"type": "agent", "state": kind, "text": "".join(parts)})
                        parts.clear()
                last_flush[0] = time.monotonic()

            async def on_delta(kind: str, piece: str) -> None:
                pending[kind].append(piece)
                if time.monotonic() - last_flush[0] > 0.25:
                    flush()

            res = await llm.chat_stream(messages, tools=tools, model=model, options={"num_ctx": num_ctx},
                                        think=think, on_delta=on_delta)
            flush()
            pt, ct = res.get("prompt_eval_count", 0) or 0, res.get("eval_count", 0) or 0
            db.record_usage(source, res.get("model", model), pt, ct, int((time.perf_counter() - t0) * 1000), conv_id)
            msg = res.get("message", {})
            calls = msg.get("tool_calls") or []
            said = _clean(msg.get("content", ""))
            if not calls:
                reply = said
                if not reply and nudged < 2:
                    nudged += 1
                    messages.append({"role": "user", "content":
                                     f"Tu n'as pas terminé. Demande initiale : « {text[:600]} ». Appelle maintenant "
                                     "les outils nécessaires pour la réaliser entièrement, puis termine par un court "
                                     "résumé de ce que tu as fait."})
                    continue
                break
            messages.append({"role": "assistant", "content": msg.get("content", ""), "tool_calls": calls})
            for call in calls:
                fn = call.get("function", {})
                name = fn.get("name", "")
                args = fn.get("arguments") or {}
                if isinstance(args, str):
                    try:
                        args = json.loads(args)
                    except ValueError:
                        args = {}
                used.append(name)
                bus.publish(topic, {"type": "agent", "state": "tool", "name": name, "args": _short(args)})
                images: list[str] = []
                try:
                    out = await execute(name, dict(args))
                    if isinstance(out, tuple):
                        out, images = out
                except asyncio.CancelledError:
                    raise
                except Exception as e:
                    out = f"Erreur : {e}"
                out = str(out)
                bus.publish(topic, {"type": "agent", "state": "result", "name": name, "text": out[:400],
                                    "error": out.startswith("Erreur")})
                # journal des actions de l'agent (page Agent du panel) : quoi, quand, avec quel résultat
                db.log("agent", f"[{key}] {name}({_short(args)[:140]}) → {out[:180]}",
                       "warning" if out.startswith("Erreur") else "info")
                if out.startswith("Erreur"):
                    same_err = same_err + 1 if out == last_err else 1
                    last_err = out
                    if same_err >= 3:
                        out += ("\nATTENTION : c'est la 3e fois que cet appel échoue exactement de la même façon. "
                                "Ne le refais pas à l'identique : change d'approche (autres paramètres, autre outil, "
                                "ou construis à la main avec des formes simples).")
                    if same_err >= 6:
                        messages.append({"role": "tool", "content": out[:12000], "tool_name": name})
                        raise RuntimeError("l'IA répète la même erreur en boucle : tâche interrompue")
                else:
                    same_err, last_err = 0, ""
                messages.append({"role": "tool", "content": out[:12000], "tool_name": name})
                if images and sees_images and looks < 4:
                    looks += 1
                    messages.append({"role": "user", "images": images[:1], "content":
                                     f"Aperçu de la scène après ton action. Rappel de la demande : « {text[:400]} ». "
                                     "Si des éléments manquent ou sont mal placés, continue avec les outils ; "
                                     "seulement quand TOUT est construit et correct, termine par un court résumé."})
        else:
            reply = reply or "J'ai atteint le nombre maximal d'étapes : dites-moi si je dois continuer."
    except asyncio.CancelledError:
        bus.publish(topic, {"type": "agent", "state": "stopped"})
        db.add_message(conv_id, source, "assistant", "(tâche arrêtée par l'utilisateur)")
        raise
    except llm.OllamaError as e:
        reply = f"Erreur du modèle ({model}) : {e}"
    except RuntimeError as e:
        reply = f"Tâche interrompue : {e}."
    reply = reply or "Terminé (le modèle n'a pas donné de résumé)."
    db.add_message(conv_id, source, "assistant", reply)
    _last_reply[key] = reply
    _last_tools[key] = list(used)
    bus.publish(topic, {"type": "agent", "state": "done", "text": reply, "tools": used})
    return reply


def start(key: str, coro: Awaitable[str]) -> bool:
    """Lance une tâche en arrière-plan (refusé si une tâche tourne déjà dans cet espace)."""
    if busy(key):
        coro.close()                     # type: ignore[attr-defined]
        return False

    async def _wrap() -> None:
        try:
            await coro
        except asyncio.CancelledError:
            pass
        except Exception as e:
            db.log("agents", f"Tâche {key} : {e}", "error")
    _tasks[key] = asyncio.get_running_loop().create_task(_wrap())
    return True


def last_reply(key: str) -> str:
    return _last_reply.get(key, "")


def last_tools(key: str) -> list[str]:
    return _last_tools.get(key, [])
