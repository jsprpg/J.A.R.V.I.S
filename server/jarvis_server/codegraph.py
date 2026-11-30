"""Graphe de connaissances d'un projet de code (Graphify) : pour un gros projet, l'IA de code demande au graphe
« où est quoi » (fonctions, classes, appels, modules les plus reliés) au lieu de lire tous les fichiers.

Construit localement à partir du code (analyse syntaxique tree-sitter, sans IA ni envoi de données), rangé hors du
projet dans data/code/.graphs/<projet>/, et mis à jour automatiquement quand des fichiers ont changé.
"""
from __future__ import annotations

import asyncio
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from .bus import bus
from .config import DATA_DIR

GRAPHS = DATA_DIR / "code" / ".graphs"
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_locks: dict[str, asyncio.Lock] = {}


class GraphError(RuntimeError):
    pass


def installed() -> bool:
    try:
        import graphify  # noqa: F401
        return True
    except ImportError:
        return False


def graph_file(slug: str) -> Path:
    return GRAPHS / slug / "graphify-out" / "graph.json"


def _cli(*args: str, timeout: float = 600, cwd: Path | None = None) -> str:
    env = {"PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
    import os
    try:
        r = subprocess.run([sys.executable, "-m", "graphify", *args], capture_output=True, timeout=timeout,
                           cwd=str(cwd) if cwd else None, env={**os.environ, **env}, creationflags=NOWIN)
    except subprocess.TimeoutExpired:
        raise GraphError("Graphify ne répond pas (délai dépassé).")
    out = r.stdout.decode("utf-8", "replace")
    if r.returncode not in (0, 3, 4):                # 3 = nom ambigu, 4 = rien trouvé : réponses normales
        err = r.stderr.decode("utf-8", "replace").strip().splitlines()
        raise GraphError("Graphify : " + (err[-1] if err else f"code {r.returncode}"))
    return out.strip() or r.stderr.decode("utf-8", "replace").strip()


def _newest_source(project: Path) -> float:
    from .codeunit import tree
    newest = 0.0
    for item in tree(project.name):
        if not item["dir"]:
            try:
                newest = max(newest, (project / item["path"]).stat().st_mtime)
            except OSError:
                pass
    return newest


def info(slug: str) -> dict[str, Any]:
    g = graph_file(slug)
    if not g.exists():
        return {"built": False, "installed": installed()}
    try:
        data = json.loads(g.read_text(encoding="utf-8"))
        comms = {n.get("community") for n in data.get("nodes", [])}
        return {"built": True, "installed": True, "nodes": len(data.get("nodes", [])),
                "links": len(data.get("links", [])), "communities": len(comms),
                "updated": time.strftime("%d/%m %H:%M", time.localtime(g.stat().st_mtime))}
    except (OSError, ValueError):
        return {"built": False, "installed": installed()}


async def ensure(slug: str, project: Path, force: bool = False) -> dict[str, Any]:
    """Construit ou met à jour le graphe si des fichiers ont changé depuis la dernière fois."""
    if not installed():
        raise GraphError("Graphify n'est pas installé sur le serveur (pip install graphifyy).")
    lock = _locks.setdefault(slug, asyncio.Lock())
    async with lock:
        g = graph_file(slug)
        stale = force or not g.exists() or await asyncio.to_thread(_newest_source, project) > g.stat().st_mtime
        if stale:
            bus.publish("code:" + slug, {"type": "graph", "state": "building"})
            out_dir = GRAPHS / slug
            out_dir.mkdir(parents=True, exist_ok=True)
            await asyncio.to_thread(_cli, "extract", str(project), "--code-only", "--out", str(out_dir))
            if not g.exists():
                raise GraphError("Graphe non produit (aucun fichier de code reconnu ?).")
        res = info(slug)
        if stale:
            bus.publish("code:" + slug, {"type": "graph", "state": "ready", **res})
        return res


async def ask(slug: str, project: Path, action: str, a: str = "", b: str = "") -> str:
    await ensure(slug, project)
    g = str(graph_file(slug))
    action = (action or "query").lower()
    if action in ("god-nodes", "god_nodes", "centres", "hubs"):
        return await asyncio.to_thread(_cli, "god-nodes", "--top", "15", "--graph", g, timeout=60)
    if action == "explain":
        return await asyncio.to_thread(_cli, "explain", a, "--graph", g, timeout=60)
    if action == "path":
        return await asyncio.to_thread(_cli, "path", a, b, "--graph", g, timeout=60)
    if action == "affected":
        return await asyncio.to_thread(_cli, "affected", a, "--graph", g, timeout=60)
    if action == "cycles":
        return await asyncio.to_thread(_cli, "cycles", "--graph", g, timeout=60)
    return await asyncio.to_thread(_cli, "query", a or "architecture du projet", "--budget", "1500", "--graph", g,
                                   timeout=60)


TOOL = {"type": "function", "function": {
    "name": "code_graph",
    "description": "Interroge le graphe de connaissances du projet (Graphify) : où se trouve quoi, qui appelle quoi, "
                   "modules centraux. À utiliser AVANT de lire les fichiers d'un gros projet. Actions : query "
                   "(question libre), explain (une fonction/classe et ses voisins), path (relation entre deux "
                   "éléments), god-nodes (éléments les plus reliés = architecture), affected (ce qui dépend d'un "
                   "élément), cycles (imports circulaires). Le graphe se met à jour tout seul.",
    "parameters": {"type": "object", "properties": {
        "action": {"type": "string", "enum": ["query", "explain", "path", "god-nodes", "affected", "cycles"]},
        "question": {"type": "string", "description": "Question (query) ou nom de l'élément (explain, affected) ou "
                                                        "point de départ (path)"},
        "vers": {"type": "string", "description": "Point d'arrivée (path)"},
    }, "required": ["action"]}}}
