"""Mode « objectif » de l'unité de code : l'IA travaille en continu, cycle après cycle, jusqu'à atteindre l'objectif.

Chaque cycle repart d'une base solide plutôt que d'une conversation interminable :
- l'objectif et ses critères de réussite (fixés par l'utilisateur) ;
- le plan de travail tenu par l'IA dans le projet (.jarvis/plan.md : étapes cochées / à faire) ;
- le résumé des cycles précédents et les remarques envoyées par l'utilisateur pendant le travail ;
- le graphe Graphify du projet (gros projets) et l'environnement Linux clos pour tester.
Un cycle = l'IA choisit la prochaine étape du plan, la réalise, la teste, met le plan à jour. Elle s'arrête quand
elle déclare l'objectif atteint (goal_done), quand l'utilisateur met en pause ou arrête, ou si elle tourne en rond.
"""
from __future__ import annotations

import asyncio
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from . import agents
from .bus import bus
from .config import DATA_DIR
from .db import db

STATE_DIR = DATA_DIR / "code" / ".goals"
PLAN = ".jarvis/plan.md"


def _path(slug: str) -> Path:
    return STATE_DIR / f"{slug}.json"


def load(slug: str) -> dict[str, Any]:
    try:
        return json.loads(_path(slug).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save(slug: str, st: dict[str, Any]) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    st["updated"] = datetime.now().isoformat(timespec="seconds")
    _path(slug).write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")


def plan_text(slug: str) -> str:
    from .codeunit import ROOT
    p = ROOT / slug / PLAN
    try:
        return p.read_text(encoding="utf-8")
    except OSError:
        return ""


def public(slug: str) -> dict[str, Any]:
    st = load(slug)
    if not st:
        return {"active": False}
    return {"active": True, "goal": st.get("goal", ""), "status": st.get("status"), "cycle": st.get("cycle", 0),
            "started": st.get("started"), "history": st.get("history", [])[-30:], "notes": st.get("notes", []),
            "plan": plan_text(slug), "running": agents.busy("code:" + slug) and st.get("status") == "running"}


def _publish(slug: str) -> None:
    bus.publish("code:" + slug, {"type": "goal", **public(slug)})


GOAL_TOOLS = [
    {"type": "function", "function": {
        "name": "goal_plan",
        "description": "Écrit le plan de travail de l'objectif (Markdown) : étapes « - [x] fait » / « - [ ] à faire », "
                       "décisions importantes, problèmes connus. À tenir à jour à chaque cycle : c'est ta mémoire "
                       "d'un cycle à l'autre.",
        "parameters": {"type": "object", "properties": {"contenu": {"type": "string"}}, "required": ["contenu"]}}},
    {"type": "function", "function": {
        "name": "goal_done",
        "description": "Déclare l'objectif ATTEINT, seulement quand tout est fait ET vérifié (tests passés, captures "
                       "conformes). Donne un résumé de ce qui a été livré et comment l'utiliser.",
        "parameters": {"type": "object", "properties": {"resume": {"type": "string"}}, "required": ["resume"]}}},
]


def _goal_block(st: dict[str, Any], slug: str) -> str:
    hist = st.get("history", [])[-6:]
    past = "\n".join(f"- Cycle {h['cycle']} : {h['summary'][:600]}" for h in hist) or "(premier cycle)"
    plan = plan_text(slug) or "(aucun plan : commence par en écrire un avec goal_plan)"
    return (
        "MODE OBJECTIF — tu travailles en continu, cycle après cycle, jusqu'à ce que l'objectif soit atteint.\n"
        f"OBJECTIF : {st['goal']}\n\n"
        f"PLAN ACTUEL ({PLAN}) :\n{plan[:6000]}\n\n"
        f"CYCLES PRÉCÉDENTS :\n{past}\n\n"
        "Méthode pour CE cycle : 1) choisis la prochaine étape non faite du plan (au premier cycle : analyse et "
        "écris un plan détaillé et réaliste) ; 2) réalise-la complètement (code propre, fichiers complets) ; "
        "3) vérifie-la (tests, exécution, capture d'écran si c'est visuel) ; 4) mets le plan à jour avec goal_plan "
        "(coche ce qui est fait, note les problèmes) ; 5) termine le cycle par un résumé court. N'appelle goal_done "
        "que lorsque l'objectif ENTIER est livré et vérifié.")


async def _loop(slug: str) -> None:
    from . import codeunit
    st = load(slug)
    idle = errors = 0
    while st.get("status") == "running":
        st["cycle"] = int(st.get("cycle", 0)) + 1
        notes = st.get("notes", [])
        st["notes"] = []
        save(slug, st)
        _publish(slug)
        p = codeunit.project(slug)
        system = codeunit._system(p) + "\n\n" + _goal_block(st, slug)
        text = f"Cycle {st['cycle']} : avance vers l'objectif."
        if notes:
            text += "\nRemarques de l'utilisateur à prendre en compte :\n" + "\n".join(f"- {n}" for n in notes)
        done_box: dict[str, str] = {}
        base_exec = codeunit._executor(slug)

        async def execute(name: str, args: dict, _box=done_box) -> Any:
            if name == "goal_plan":
                codeunit.write(slug, PLAN, str(args.get("contenu") or ""), by="ai", animate=False)
                _publish(slug)
                return "Plan enregistré."
            if name == "goal_done":
                _box["resume"] = str(args.get("resume") or "Objectif atteint.")
                return "Objectif marqué comme atteint. Termine par ton résumé."
            return await base_exec(name, args)

        t0 = time.time()
        try:
            reply = await agents.run(
                "code:" + slug, topic="code:" + slug, model=codeunit.cfg().get("model") or "", system=system,
                tools=codeunit.agent_tools(bool(p.get("exec")), slug) + GOAL_TOOLS, execute=execute, text=text,
                sees_images=await codeunit.sees_images(),
                conv_id=f"goal-{slug}-{st['cycle']}", source="code",
                max_rounds=int(codeunit.cfg().get("max_rounds", 40)),
                think=bool(codeunit.cfg().get("think", True)))
            errors = 0
        except asyncio.CancelledError:
            raise
        except Exception as e:
            reply = f"Erreur pendant le cycle : {e}"
            errors += 1
        st = load(slug)                                   # l'utilisateur a pu mettre en pause pendant le cycle
        tools_used = agents.last_tools("code:" + slug)
        st.setdefault("history", []).append({"cycle": st.get("cycle"), "summary": (reply or "")[:2000],
                                             "seconds": round(time.time() - t0), "tools": tools_used[:40],
                                             "at": datetime.now().isoformat(timespec="seconds")})
        idle = idle + 1 if not [t for t in tools_used if t not in ("code_tree", "code_read", "code_graph")] else 0
        if done_box:
            st["status"] = "done"
            st["result"] = done_box["resume"]
            db.log("code", f"Objectif atteint ({slug}) en {st['cycle']} cycle(s)")
        elif errors >= 3:
            st["status"] = "blocked"
            st["result"] = "Trois cycles de suite en erreur : objectif mis en pause."
        elif idle >= 3:
            st["status"] = "blocked"
            st["result"] = "Trois cycles sans rien produire : l'IA tourne en rond, objectif mis en pause."
        save(slug, st)
        _publish(slug)
        if st.get("status") == "running":
            await asyncio.sleep(2)


def start(slug: str, goal: str = "") -> dict[str, Any]:
    st = load(slug)
    if goal.strip():
        st = {"goal": goal.strip()[:4000], "status": "running", "cycle": 0, "history": [], "notes": [],
              "started": datetime.now().isoformat(timespec="seconds")}
    elif not st:
        raise ValueError("Objectif manquant.")
    else:
        st["status"] = "running"
    save(slug, st)
    if not agents.start("code:" + slug, _loop(slug)):
        st["status"] = "paused"
        save(slug, st)
        raise ValueError("L'IA de code est déjà occupée sur ce projet : arrêtez la tâche en cours d'abord.")
    _publish(slug)
    db.log("code", f"Objectif lancé ({slug}) : {st['goal'][:120]}")
    return public(slug)


def pause(slug: str, final: bool = False) -> dict[str, Any]:
    st = load(slug)
    if st:
        st["status"] = "stopped" if final else "paused"
        save(slug, st)
        agents.stop("code:" + slug)
        _publish(slug)
    return public(slug)


def note(slug: str, text: str) -> dict[str, Any]:
    st = load(slug)
    if not st:
        raise ValueError("Aucun objectif.")
    st.setdefault("notes", []).append(text.strip()[:1000])
    save(slug, st)
    _publish(slug)
    return public(slug)


def clear(slug: str) -> None:
    pause(slug, final=True)
    _path(slug).unlink(missing_ok=True)
    _publish(slug)


async def resume_on_boot() -> None:
    """Après un redémarrage du serveur, les objectifs en cours reprennent tout seuls."""
    await asyncio.sleep(15)
    if not STATE_DIR.is_dir():
        return
    for f in STATE_DIR.glob("*.json"):
        try:
            st = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if st.get("status") == "running" and not agents.busy("code:" + f.stem):
            try:
                agents.start("code:" + f.stem, _loop(f.stem))
                db.log("code", f"Objectif repris après redémarrage : {f.stem}")
            except Exception as e:
                db.log("code", f"Reprise de l'objectif {f.stem} impossible : {e}", "warning")
