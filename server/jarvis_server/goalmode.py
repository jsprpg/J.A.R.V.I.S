"""Mode « objectif » : l'IA travaille en continu, cycle après cycle, jusqu'à atteindre l'objectif. Un même moteur
pour l'unité de code (un objectif par projet), l'unité 3D (identifiant « _3d ») et les tâches générales de Jarvis
(identifiants « t-… » : recherches, organisation, e-mails… avec validation des actions sensibles).

Chaque cycle repart d'une base solide plutôt que d'une conversation interminable :
- l'objectif fixé par l'utilisateur et ses remarques envoyées pendant le travail ;
- le plan de travail tenu par l'IA (étapes cochées / à faire, décisions, problèmes connus) ;
- le résumé des cycles précédents ;
- les outils de l'unité : fichiers, environnement clos et graphe pour le code ; Blender, recettes et fiches de
  savoir-faire (skills) pour la 3D, avec un aperçu de la scène à chaque modification.
L'IA s'arrête quand elle déclare l'objectif atteint (goal_done), quand l'utilisateur met en pause ou arrête,
ou si elle tourne en rond.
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
UNIT_3D = "_3d"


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


# ----- adaptateurs : ce qui change d'une unité à l'autre --------------------------------------------------------
class CodeUnit:
    passive = {"code_tree", "code_read", "code_graph", "code_search"}

    def __init__(self, slug: str):
        from . import codeunit
        self.cu, self.slug = codeunit, slug
        self.key = self.topic = "code:" + slug
        self.label = "de code"

    def plan_get(self) -> str:
        try:
            return (self.cu.ROOT / self.slug / PLAN).read_text(encoding="utf-8")
        except OSError:
            return ""

    def plan_set(self, text: str) -> None:
        self.cu.write(self.slug, PLAN, text, by="ai", animate=False)

    def system(self) -> str:
        return self.cu._system(self.cu.project(self.slug))

    def tools(self) -> list[dict]:
        return self.cu.agent_tools(bool(self.cu.project(self.slug).get("exec")), self.slug)

    def executor(self):
        return self.cu._executor(self.slug)

    def model(self) -> str:
        return self.cu.cfg().get("model") or ""

    def think(self) -> bool:
        return bool(self.cu.cfg().get("think", True))

    async def sees(self) -> bool:
        return await self.cu.sees_images()

    method = ("1) choisis la prochaine étape non faite du plan (au premier cycle : analyse et écris un plan détaillé "
              "et réaliste) ; 2) réalise-la complètement (code propre, fichiers complets) ; 3) vérifie-la (tests, "
              "exécution, capture d'écran si c'est visuel)")


class Unit3D:
    passive = {"blender_scene", "skill_list", "skill_read"}

    def __init__(self, slug: str = UNIT_3D):
        from . import studio3d
        self.s3, self.slug = studio3d, slug
        self.key, self.topic = studio3d.KEY, "3d"
        self.label = "3D"

    def plan_get(self) -> str:
        try:
            return (self.s3.ROOT / "plan.md").read_text(encoding="utf-8")
        except OSError:
            return ""

    def plan_set(self, text: str) -> None:
        self.s3.ROOT.mkdir(parents=True, exist_ok=True)
        (self.s3.ROOT / "plan.md").write_text(text, encoding="utf-8")

    def system(self) -> str:
        return self.s3.system_prompt()

    def tools(self) -> list[dict]:
        return self.s3.agent_tools()

    def executor(self):
        return self.s3._execute

    def model(self) -> str:
        return self.s3.cfg().get("model") or ""

    def think(self) -> bool:
        return bool(self.s3.cfg().get("think", False))

    async def sees(self) -> bool:
        return await self.s3.sees_images()

    method = ("1) choisis la prochaine étape non faite du plan (au premier cycle : lis les fiches de savoir-faire "
              "utiles avec skill_read, puis écris un plan pièce par pièce : formes, tailles en mètres, couleurs, "
              "recettes à utiliser) ; 2) construis-la (blender_recipe quand une recette existe, sinon blender_add / "
              "blender_edit) ; 3) regarde l'aperçu que tu reçois et corrige ce qui est mal placé, mal proportionné "
              "ou manquant")


class TaskUnit:
    """Tâche générale : Jarvis lui-même, avec ses outils (web, fichiers, e-mails, agenda, minuteurs, unités…).
    Les actions visibles par d'autres (envoyer, ajouter un événement, piloter la maison…) attendent la validation
    de l'utilisateur (approvals)."""
    passive = {"goal_plan", "memory_save", "get_datetime"}

    def __init__(self, slug: str):
        self.slug = slug
        self.key, self.topic = "task:" + slug, "tasks"
        self.label = "de fond"
        self.dir = DATA_DIR / "tasks" / slug

    def plan_get(self) -> str:
        try:
            return (self.dir / "plan.md").read_text(encoding="utf-8")
        except OSError:
            return ""

    def plan_set(self, text: str) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        (self.dir / "plan.md").write_text(text, encoding="utf-8")

    def system(self) -> str:
        from .assistant import assistant
        return (assistant.system_message(None, True, "task") + "\n\nTu travailles SEUL, en arrière-plan, sur un "
                "objectif confié par l'utilisateur : il ne lit pas tes réponses intermédiaires. Les actions visibles "
                "par d'autres (envoyer un message ou un e-mail, ajouter un événement, piloter la maison) sont mises "
                "en attente de sa validation : prépare-les soigneusement puis continue le reste du travail. Note tes "
                "trouvailles (chiffres, liens, sources) dans le plan pour ne pas les perdre d'un cycle à l'autre.")

    def tools(self) -> list[dict]:
        from .assistant import assistant
        return [t for t in assistant.tools("task") if not t["function"]["name"].startswith(("goal_", "task_goal"))]

    def executor(self):
        from . import approvals
        from .assistant import _builtin
        from .integrations import manager
        slug = self.slug

        async def run(name: str, args: dict) -> Any:
            if approvals.needs_approval(name):
                item = approvals.add(slug, name, args)
                return (f"Action mise en attente de la validation de l'utilisateur (n° {item['id']}) : "
                        f"{item['label']}. Ne la refais pas ; continue le reste de l'objectif. Le résultat te sera "
                        "transmis au cycle suivant.")
            out = await _builtin(name, args, f"task-{slug}", {"actions": [], "source": "task"})
            if out is None:
                out = await manager.call_tool(name, args)
            return out
        return run

    def model(self) -> str:
        return ""                                          # modèle principal de Jarvis

    def think(self) -> bool:
        return False

    async def sees(self) -> bool:
        return False

    method = ("1) choisis la prochaine étape non faite du plan (au premier cycle : écris un plan concret, étape par "
              "étape) ; 2) réalise-la avec tes outils (recherche web et lecture de pages, fichiers, e-mails, agenda, "
              "minuteurs, unité de code ou 3D…) ; 3) vérifie le résultat et note dans le plan ce que tu as trouvé")


def unit(slug: str):
    if slug == UNIT_3D:
        return Unit3D(slug)
    if slug.startswith("t-"):
        return TaskUnit(slug)
    return CodeUnit(slug)


def tasks() -> list[dict[str, Any]]:
    """Tâches générales (les plus récentes d'abord)."""
    out = []
    if STATE_DIR.is_dir():
        for f in STATE_DIR.glob("t-*.json"):
            out.append({"slug": f.stem, **public(f.stem)})
    return sorted(out, key=lambda t: t.get("started") or "", reverse=True)


def new_task(goal: str) -> dict[str, Any]:
    import secrets
    slug = "t-" + secrets.token_hex(3)
    return {"slug": slug, **start(slug, goal)}


def stop_all() -> list[str]:
    """Bouton « tout arrêter » : tous les objectifs en pause et toutes les IA de fond arrêtées."""
    stopped = []
    if STATE_DIR.is_dir():
        for f in STATE_DIR.glob("*.json"):
            st = load(f.stem)
            if st.get("status") == "running":
                st["status"] = "paused"
                save(f.stem, st)
                stopped.append(f.stem)
                _publish(f.stem)
    stopped += agents.stop_all()
    db.log("agent", f"Tout arrêté par l'utilisateur ({len(stopped)} élément(s))", "warning")
    return stopped


def public(slug: str) -> dict[str, Any]:
    st = load(slug)
    if not st:
        return {"active": False}
    u = unit(slug)
    return {"active": True, "goal": st.get("goal", ""), "status": st.get("status"), "cycle": st.get("cycle", 0),
            "started": st.get("started"), "history": st.get("history", [])[-30:], "notes": st.get("notes", []),
            "plan": u.plan_get(), "result": st.get("result", ""),
            "running": agents.busy(u.key) and st.get("status") == "running"}


def _publish(slug: str) -> None:
    bus.publish(unit(slug).topic, {"type": "goal", **public(slug)})


GOAL_TOOLS = [
    {"type": "function", "function": {
        "name": "goal_plan",
        "description": "Écrit le plan de travail de l'objectif (Markdown) : étapes « - [x] fait » / « - [ ] à faire », "
                       "décisions importantes, problèmes connus. À tenir à jour à chaque cycle : c'est ta mémoire "
                       "d'un cycle à l'autre.",
        "parameters": {"type": "object", "properties": {"contenu": {"type": "string"}}, "required": ["contenu"]}}},
    {"type": "function", "function": {
        "name": "goal_done",
        "description": "Déclare l'objectif ATTEINT, seulement quand tout est fait ET vérifié (tests passés, aperçu "
                       "conforme). Donne un résumé de ce qui a été livré et comment l'utiliser.",
        "parameters": {"type": "object", "properties": {"resume": {"type": "string"}}, "required": ["resume"]}}},
]


def _goal_block(st: dict[str, Any], u) -> str:
    hist = st.get("history", [])[-6:]
    past = "\n".join(f"- Cycle {h['cycle']} : {h['summary'][:600]}" for h in hist) or "(premier cycle)"
    plan = u.plan_get() or "(aucun plan : commence par en écrire un avec goal_plan)"
    return (
        "MODE OBJECTIF — tu travailles en continu, cycle après cycle, jusqu'à ce que l'objectif soit atteint.\n"
        f"OBJECTIF : {st['goal']}\n\n"
        f"PLAN ACTUEL :\n{plan[:6000]}\n\n"
        f"CYCLES PRÉCÉDENTS :\n{past}\n\n"
        f"Méthode pour CE cycle : {u.method} ; 4) mets le plan à jour avec goal_plan (coche ce qui est fait, note "
        "les problèmes) ; 5) termine le cycle par un résumé court. N'appelle goal_done que lorsque l'objectif ENTIER "
        "est livré et vérifié.")


async def _loop(slug: str) -> None:
    u = unit(slug)
    st = load(slug)
    idle = errors = 0
    while st.get("status") == "running":
        st["cycle"] = int(st.get("cycle", 0)) + 1
        notes = st.get("notes", [])
        st["notes"] = []
        save(slug, st)
        _publish(slug)
        system = u.system() + "\n\n" + _goal_block(st, u)
        text = f"Cycle {st['cycle']} : avance vers l'objectif."
        if notes:
            text += "\nRemarques de l'utilisateur à prendre en compte :\n" + "\n".join(f"- {n}" for n in notes)
        done_box: dict[str, str] = {}
        base_exec = u.executor()

        async def execute(name: str, args: dict, _box=done_box) -> Any:
            if name == "goal_plan":
                u.plan_set(str(args.get("contenu") or ""))
                _publish(slug)
                return "Plan enregistré."
            if name == "goal_done":
                _box["resume"] = str(args.get("resume") or "Objectif atteint.")
                return "Objectif marqué comme atteint. Termine par ton résumé."
            return await base_exec(name, args)

        t0 = time.time()
        try:
            reply = await agents.run(
                u.key, topic=u.topic, model=u.model(), system=system, tools=u.tools() + GOAL_TOOLS, execute=execute,
                text=text, sees_images=await u.sees(), conv_id=f"goal-{slug}-{st['cycle']}", source=u.topic.split(":")[0],
                max_rounds=40, think=u.think())
            # le modèle n'a pas répondu (Ollama arrêté, saturé, délai dépassé) : c'est une panne, pas un cycle vide
            model_down = (reply or "").startswith("Erreur du modèle")
            errors = errors + 1 if model_down else 0
        except asyncio.CancelledError:
            raise
        except Exception as e:
            reply = f"Erreur pendant le cycle : {e}"
            model_down = False
            errors += 1
        st = load(slug)                                   # l'utilisateur a pu mettre en pause pendant le cycle
        tools_used = agents.last_tools(u.key)
        st.setdefault("history", []).append({"cycle": st.get("cycle"), "summary": (reply or "")[:2000],
                                             "seconds": round(time.time() - t0), "tools": tools_used[:40],
                                             "at": datetime.now().isoformat(timespec="seconds")})
        if not model_down:
            idle = idle + 1 if not [t for t in tools_used if t not in u.passive] else 0
        if done_box:
            st["status"] = "done"
            st["result"] = done_box["resume"]
            db.log("goals", f"Objectif {u.label} atteint ({slug}) en {st['cycle']} cycle(s)")
            if isinstance(u, TaskUnit):                    # annoncé sur le PC et le téléphone
                bus.publish("timer", {"type": "result", "id": "task-" + slug, "label": "Tâche terminée",
                                      "say": done_box["resume"][:600]})
        elif errors >= 3:
            st["status"] = "blocked"
            st["result"] = ("Le modèle n'a pas répondu trois fois de suite (Ollama arrêté ou surchargé) : objectif mis "
                            "en pause, reprenez-le quand le serveur est disponible." if model_down else
                            "Trois cycles de suite en erreur : objectif mis en pause.")
        elif idle >= 3:
            st["status"] = "blocked"
            st["result"] = "Trois cycles sans rien produire : l'IA tourne en rond, objectif mis en pause."
        if st.get("status") == "blocked" and isinstance(u, TaskUnit):
            bus.publish("timer", {"type": "result", "id": "task-" + slug, "label": "Tâche bloquée",
                                  "say": f"La tâche « {st['goal'][:120]} » est en pause : {st['result']}"})
        save(slug, st)
        _publish(slug)
        if st.get("status") == "running":
            await asyncio.sleep(60 * errors if errors else 2)   # panne : on laisse le serveur souffler


def start(slug: str, goal: str = "") -> dict[str, Any]:
    u = unit(slug)
    st = load(slug)
    if goal.strip():
        st = {"goal": goal.strip()[:4000], "status": "running", "cycle": 0, "history": [], "notes": [],
              "started": datetime.now().isoformat(timespec="seconds")}
        if slug == UNIT_3D or slug.startswith("t-"):
            u.plan_set("")                                 # nouvel objectif : nouveau plan
    elif not st:
        raise ValueError("Objectif manquant.")
    else:
        st["status"] = "running"
    save(slug, st)
    if not agents.start(u.key, _loop(slug)):
        st["status"] = "paused"
        save(slug, st)
        raise ValueError(f"L'IA {u.label} est déjà occupée : arrêtez la tâche en cours d'abord.")
    _publish(slug)
    db.log("goals", f"Objectif {u.label} lancé ({slug}) : {st['goal'][:120]}")
    return public(slug)


def pause(slug: str, final: bool = False) -> dict[str, Any]:
    st = load(slug)
    if st:
        st["status"] = "stopped" if final else "paused"
        save(slug, st)
        agents.stop(unit(slug).key)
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
        if st.get("status") == "running" and not agents.busy(unit(f.stem).key):
            try:
                agents.start(unit(f.stem).key, _loop(f.stem))
                db.log("goals", f"Objectif repris après redémarrage : {f.stem}")
            except Exception as e:
                db.log("goals", f"Reprise de l'objectif {f.stem} impossible : {e}", "warning")
