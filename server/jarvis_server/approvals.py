"""Validations : quand l'agent travaille seul (mode objectif), il n'exécute jamais lui-même une action visible par
d'autres personnes ou difficile à annuler (envoyer un message ou un e-mail, ajouter un événement, piloter la maison,
déclencher un webhook, marquer des e-mails lus). Il la met en attente ; l'utilisateur la valide ou la refuse dans le
panel (page Agent). Le résultat est transmis à l'objectif pour le cycle suivant.
"""
from __future__ import annotations

import json
import re
import secrets
from datetime import datetime
from typing import Any

from .bus import bus
from .config import DATA_DIR
from .db import db

PATH = DATA_DIR / "approvals.json"
SENSITIVE = re.compile(r"_(send|send_dm|send_message|add_event|call_service|mark_read|trigger|submit)$")


def needs_approval(name: str) -> bool:
    return bool(SENSITIVE.search(name or ""))


def _load() -> list[dict[str, Any]]:
    try:
        return json.loads(PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def _save(items: list[dict[str, Any]]) -> None:
    PATH.write_text(json.dumps(items[-300:], ensure_ascii=False, indent=1), encoding="utf-8")


def items(status: str | None = None) -> list[dict[str, Any]]:
    out = _load()
    return [a for a in out if not status or a["status"] == status][::-1]


def describe(name: str, args: dict) -> str:
    """Phrase lisible : ce que l'agent veut faire."""
    who = args.get("to") or args.get("destinataire") or args.get("channel") or args.get("chat_id") or \
        args.get("entity_id") or args.get("user") or ""
    what = args.get("subject") or args.get("title") or args.get("text") or args.get("message") or \
        args.get("content") or args.get("service") or ""
    base = name.replace("_", " ")
    return (f"{base}" + (f" → {who}" if who else "") + (f" : {str(what)[:160]}" if what else ""))[:300]


def add(goal: str, name: str, args: dict) -> dict[str, Any]:
    if name == "browser_submit":        # navigateur : l'action réelle (site, bouton) relevée sur la page, pas
        from . import browser           # ce qu'affirme le modèle ; un jeton permet de la rejouer à l'identique
        args = browser.approval_args(goal, args)
    item = {"id": secrets.token_hex(4), "goal": goal, "tool": name, "args": args, "label": describe(name, args),
            "status": "pending", "asked": datetime.now().isoformat(timespec="seconds"), "result": ""}
    allx = _load()
    allx.append(item)
    _save(allx)
    db.log("approvals", f"Validation demandée ({goal}) : {item['label']}", "warning")
    bus.publish("tasks", {"type": "approval", **item})
    # sur le PC et le téléphone : annonce comme une consigne programmée (affichée et dite)
    bus.publish("timer", {"type": "result", "id": "approval-" + item["id"], "label": "Validation demandée",
                          "say": f"J'ai besoin de votre accord avant de continuer : {item['label']}. "
                                 "Ouvrez la page Agent du panel pour valider ou refuser."})
    return item


async def decide(aid: str, approve: bool) -> dict[str, Any]:
    allx = _load()
    item = next((a for a in allx if a["id"] == aid), None)
    if not item:
        raise ValueError("Validation introuvable.")
    if item["status"] != "pending":
        raise ValueError("Cette action a déjà été traitée.")
    item["decided"] = datetime.now().isoformat(timespec="seconds")
    if approve:
        from .assistant import _builtin
        from .integrations import manager
        try:
            out = await _builtin(item["tool"], dict(item["args"]), None, {"actions": [], "source": "task"})
            if out is None:
                out = await manager.call_tool(item["tool"], dict(item["args"]))
        except Exception as e:
            out = f"Erreur : {e}"
        item["status"], item["result"] = "done", str(out)[:2000]
    else:
        item["status"], item["result"] = "refused", "Refusée par l'utilisateur."
    _save(allx)
    db.log("approvals", f"{'Validée' if approve else 'Refusée'} : {item['label']}" +
           (f" → {item['result'][:160]}" if approve else ""))
    bus.publish("tasks", {"type": "approval", **item})
    from . import goalmode                              # l'objectif en tient compte au cycle suivant
    try:
        goalmode.note(item["goal"], f"Action « {item['label']} » {'VALIDÉE et exécutée' if approve else 'REFUSÉE'}"
                                    f" par l'utilisateur." + (f" Résultat : {item['result'][:500]}" if approve else ""))
    except ValueError:
        pass
    return item
