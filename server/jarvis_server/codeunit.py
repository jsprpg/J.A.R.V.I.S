"""Unité de code : des projets sur le serveur (data/code/<projet>/) où l'IA de code écrit pendant que l'utilisateur
regarde — et écrit lui aussi — en direct dans le Studio (logiciel PC ou panel).

- Chaque écriture (IA ou utilisateur) est diffusée sur le canal « code:<projet> » : les écrans ouverts se mettent à
  jour immédiatement, avec l'animation de frappe pour ce qu'écrit l'IA.
- Exécution du code : désactivée par défaut, activable projet par projet par l'utilisateur uniquement (jamais par
  l'IA). Commande lancée dans le dossier du projet, 60 s au plus, sortie diffusée en direct, bouton Arrêter.
- Suppression : les fichiers supprimés vont dans .jarvis-trash/ du projet ; un projet supprimé va dans
  data/code/.corbeille/. Rien n'est effacé définitivement par Jarvis.
"""
from __future__ import annotations

import asyncio
import io
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import unicodedata
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any

from . import agents
from .bus import bus
from .config import DATA_DIR, config
from .db import db

ROOT = DATA_DIR / "code"
META = ROOT / ".projects.json"
TRASH = ".jarvis-trash"
SKIP_DIRS = {".git", ".jarvis", "node_modules", "__pycache__", ".venv", "venv", TRASH, ".mypy_cache", ".pytest_cache",
             "dist", "build", ".idea", ".vscode"}
MAX_FILE = 1_000_000            # 1 Mo par fichier texte
MAX_TREE = 2000
MAX_OUTPUT = 200_000
_runs: dict[str, dict[str, Any]] = {}


class CodeError(ValueError):
    pass


def cfg() -> dict[str, Any]:
    return config.data.get("code", {})


# ----- projets ------------------------------------------------------------------------------------------
def _meta() -> dict[str, dict[str, Any]]:
    try:
        return json.loads(META.read_text(encoding="utf-8")) if META.exists() else {}
    except (OSError, ValueError):
        return {}


def _save_meta(m: dict[str, dict[str, Any]]) -> None:
    ROOT.mkdir(parents=True, exist_ok=True)
    META.write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")


def slugify(name: str) -> str:
    s = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-zA-Z0-9]+", "-", s).strip("-").lower()
    return s[:48] or "projet"


def projects() -> list[dict[str, Any]]:
    ROOT.mkdir(parents=True, exist_ok=True)
    m = _meta()
    out = []
    for d in sorted(ROOT.iterdir(), key=lambda p: p.name):
        if d.is_dir() and not d.name.startswith("."):
            info = {"slug": d.name, "name": d.name, "description": "", "exec": False, "created": "",
                    **m.get(d.name, {})}
            info["busy"] = agents.busy("code:" + d.name)
            info["running"] = d.name in _runs
            out.append(info)
    return out


def project(slug: str) -> dict[str, Any]:
    p = next((x for x in projects() if x["slug"] == slug), None)
    if not p:
        raise CodeError(f"Projet introuvable : {slug}")
    return p


def find_project(ref: str) -> dict[str, Any] | None:
    ref = str(ref or "").strip()
    items = projects()
    return next((p for p in items if p["slug"] == ref), None) or \
        next((p for p in items if p["name"].lower() == ref.lower() or p["slug"] == slugify(ref)), None)


def create_project(name: str, description: str = "") -> dict[str, Any]:
    name = " ".join(str(name or "").split())[:60]
    if not name:
        raise CodeError("Nom de projet manquant.")
    slug, n = slugify(name), 2
    while (ROOT / slug).exists():
        slug, n = f"{slugify(name)}-{n}", n + 1
    (ROOT / slug).mkdir(parents=True)
    m = _meta()
    m[slug] = {"name": name, "description": str(description or "")[:500], "exec": False,
               "created": datetime.now().isoformat(timespec="seconds")}
    _save_meta(m)
    bus.publish("code", {"type": "projects"})
    db.log("code", f"Projet créé : {name}")
    return project(slug)


def update_project(slug: str, **fields: Any) -> dict[str, Any]:
    project(slug)
    m = _meta()
    cur = m.setdefault(slug, {"name": slug})
    for k in ("name", "description"):
        if fields.get(k) is not None:
            cur[k] = str(fields[k])[:500 if k == "description" else 60]
    if fields.get("exec") is not None:
        cur["exec"] = bool(fields["exec"])
        db.log("code", f"Exécution {'activée' if cur['exec'] else 'désactivée'} pour le projet {cur.get('name', slug)}",
               "warning" if cur["exec"] else "info")
    _save_meta(m)
    bus.publish("code", {"type": "projects"})
    bus.publish("code:" + slug, {"type": "project"})
    return project(slug)


def trash_project(slug: str) -> None:
    project(slug)
    agents.stop("code:" + slug)
    dest = ROOT / ".corbeille"
    dest.mkdir(parents=True, exist_ok=True)
    shutil.move(str(ROOT / slug), str(dest / f"{slug}-{time.strftime('%Y%m%d-%H%M%S')}"))
    m = _meta()
    m.pop(slug, None)
    _save_meta(m)
    bus.publish("code", {"type": "projects"})
    db.log("code", f"Projet mis à la corbeille : {slug}")


# ----- fichiers ------------------------------------------------------------------------------------------
def _base(slug: str) -> Path:
    base = (ROOT / slug).resolve()
    if not base.is_dir() or base.parent != ROOT.resolve():
        raise CodeError(f"Projet introuvable : {slug}")
    return base


def _path(slug: str, rel: str, must_exist: bool = False) -> tuple[Path, str]:
    base = _base(slug)
    rel = str(rel or "").replace("\\", "/").strip().lstrip("/")
    if not rel or rel in (".", "..") or any(part == ".." for part in rel.split("/")):
        raise CodeError(f"Chemin invalide : « {rel} »")
    p = (base / rel).resolve()
    if p != base and base not in p.parents:
        raise CodeError("Chemin hors du projet refusé.")
    if must_exist and not p.exists():
        raise CodeError(f"Fichier introuvable : {rel}")
    return p, p.relative_to(base).as_posix()


def tree(slug: str) -> list[dict[str, Any]]:
    base = _base(slug)
    out: list[dict[str, Any]] = []
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        rel_dir = Path(dirpath).relative_to(base).as_posix()
        if rel_dir != ".":
            out.append({"path": rel_dir, "dir": True})
        for f in sorted(filenames):
            p = Path(dirpath) / f
            if p.is_symlink():               # un lien pourrait pointer hors du projet (zip, recherche)
                continue
            try:
                out.append({"path": (Path(rel_dir) / f).as_posix() if rel_dir != "." else f, "dir": False,
                            "size": p.stat().st_size})
            except OSError:
                continue
            if len(out) >= MAX_TREE:
                return out
    return out


def tree_text(slug: str) -> str:
    items = tree(slug)
    if not items:
        return "(projet vide)"
    return "\n".join(f"{i['path']}/" if i["dir"] else f"{i['path']} ({i['size']} o)" for i in items[:400])


def _is_binary(data: bytes) -> bool:
    return b"\x00" in data[:8000]


def read(slug: str, rel: str) -> tuple[str, str]:
    p, rel = _path(slug, rel, must_exist=True)
    if p.is_dir():
        raise CodeError(f"« {rel} » est un dossier.")
    data = p.read_bytes()
    if len(data) > MAX_FILE * 3:
        raise CodeError(f"Fichier trop gros ({len(data) // 1024} Ko).")
    if _is_binary(data):
        raise CodeError(f"« {rel} » est un fichier binaire (image, archive…).")
    return data.decode("utf-8", errors="replace"), rel


def write(slug: str, rel: str, content: str, by: str = "user", animate: bool = False) -> str:
    content = str(content or "")
    if len(content.encode("utf-8")) > MAX_FILE:
        raise CodeError("Fichier trop gros (1 Mo au plus).")
    p, rel = _path(slug, rel)
    if p.is_dir():
        raise CodeError(f"« {rel} » est un dossier.")
    existed = p.exists()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8", newline="")
    bus.publish("code:" + slug, {"type": "file", "action": "write", "path": rel, "content": content, "by": by,
                                 "animate": animate, "created": not existed})
    return rel


def _fuzzy_window(text: str, old: str) -> tuple[int, int] | None:
    """Lignes du fichier égales à l'extrait, espaces de début/fin de ligne ignorés ; None si absent ou ambigu."""
    want = [ln.strip() for ln in old.strip("\n").split("\n")]
    while want and not want[0]:
        want.pop(0)
    while want and not want[-1]:
        want.pop()
    if not want:
        return None
    have = [ln.strip() for ln in text.split("\n")]
    hits = [i for i in range(len(have) - len(want) + 1) if have[i:i + len(want)] == want]
    return (hits[0], hits[0] + len(want)) if len(hits) == 1 else None


def edit(slug: str, rel: str, old: str, new: str, by: str = "ai") -> tuple[str, int]:
    text, rel = read(slug, rel)
    old = str(old or "")
    if not old:
        raise CodeError("Texte à remplacer vide : utilise code_write pour réécrire le fichier.")
    count = text.count(old)
    if count == 0:
        # tolérance : fins de ligne Windows / espaces de fin
        norm = text.replace("\r\n", "\n")
        if norm.count(old.replace("\r\n", "\n")) == 1:
            text, old = norm, old.replace("\r\n", "\n")
            count = 1
        else:
            # tolérance des petits modèles : mêmes lignes, indentation ou espaces différents (une seule place)
            window = _fuzzy_window(norm, old.replace("\r\n", "\n"))
            if window is None:
                raise CodeError("Texte à remplacer introuvable : relis le fichier (code_read) et copie l'extrait "
                                "exact (ou réécris le fichier entier avec code_write).")
            start, end = window
            lines = norm.split("\n")
            new_text = "\n".join(lines[:start] + str(new or "").replace("\r\n", "\n").split("\n") + lines[end:])
            write(slug, rel, new_text, by=by, animate=by == "ai")
            return rel, start + 1
    if count > 1:
        raise CodeError(f"Ce texte apparaît {count} fois : ajoute des lignes autour pour qu'il soit unique.")
    write(slug, rel, text.replace(old, str(new or ""), 1), by=by, animate=by == "ai")
    line = text[:text.index(old)].count("\n") + 1
    return rel, line


def remove(slug: str, rel: str, by: str = "user") -> str:
    p, rel = _path(slug, rel, must_exist=True)
    base = _base(slug)
    dest = base / TRASH / f"{time.strftime('%Y%m%d-%H%M%S')}" / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(p), str(dest))
    bus.publish("code:" + slug, {"type": "file", "action": "delete", "path": rel, "by": by})
    return rel


def move(slug: str, src: str, dst: str, by: str = "user") -> str:
    p, src = _path(slug, src, must_exist=True)
    q, dst = _path(slug, dst)
    if q.exists():
        raise CodeError(f"« {dst} » existe déjà.")
    q.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(p), str(q))
    bus.publish("code:" + slug, {"type": "file", "action": "move", "path": src, "to": dst, "by": by})
    return dst


def mkdir(slug: str, rel: str) -> str:
    p, rel = _path(slug, rel)
    p.mkdir(parents=True, exist_ok=True)
    bus.publish("code:" + slug, {"type": "file", "action": "mkdir", "path": rel, "by": "user"})
    return rel


def search(slug: str, query: str, limit: int = 60) -> list[str]:
    base = _base(slug)
    q = str(query or "")
    if not q:
        return []
    hits: list[str] = []
    for item in tree(slug):
        if item["dir"] or item["size"] > MAX_FILE:
            continue
        try:
            data = (base / item["path"]).read_bytes()
        except OSError:
            continue
        if _is_binary(data):
            continue
        for i, line in enumerate(data.decode("utf-8", errors="replace").splitlines(), 1):
            if q.lower() in line.lower():
                hits.append(f"{item['path']}:{i}: {line.strip()[:160]}")
                if len(hits) >= limit:
                    return hits
    return hits


def zip_bytes(slug: str) -> bytes:
    base = _base(slug)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for item in tree(slug):
            if not item["dir"]:
                z.write(base / item["path"], f"{slug}/{item['path']}")
    return buf.getvalue()


# ----- exécution (si l'utilisateur l'a activée pour ce projet) ----------------------------------------------------
def _kill(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    try:
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        else:
            os.killpg(proc.pid, signal.SIGKILL)
    except (OSError, ProcessLookupError):
        pass


async def run(slug: str, command: str, by: str = "user", install: bool = False) -> dict[str, Any]:
    """Lance la commande dans un fil à part (indépendant de la boucle asyncio : fonctionne sous Windows et Linux).
    Dans l'environnement Linux clos (conteneur sans réseau) quand Docker est disponible, sinon sur le serveur.
    install=True : installation de paquets, en administrateur du conteneur et avec internet le temps de la commande."""
    from . import sandbox
    p = project(slug)
    if not p.get("exec"):
        raise CodeError("L'exécution est désactivée pour ce projet : l'utilisateur peut l'activer dans le Studio "
                        "(bouton « Exécution »).")
    command = str(command or "").strip()
    if not command:
        raise CodeError("Commande vide.")
    if slug in _runs:
        raise CodeError("Une commande tourne déjà dans ce projet (attendez ou arrêtez-la).")
    timeout = max(5, min(600, int(cfg().get("exec_timeout", 60))))
    boxed = sandbox.ready()
    if install and not boxed:
        raise CodeError("L'installation de paquets se fait dans l'environnement Linux clos, indisponible ici.")
    if install:
        timeout = 600
    topic = "code:" + slug
    env = {k: v for k, v in os.environ.items() if not k.startswith(("JARVIS_", "OLLAMA_"))}
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUNBUFFERED"] = "1"
    kw: dict[str, Any] = {"cwd": str(_base(slug)), "env": env, "stdout": subprocess.PIPE,
                          "stderr": subprocess.STDOUT, "stdin": subprocess.DEVNULL, "shell": True}
    if sys.platform == "win32":
        kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    else:
        kw["start_new_session"] = True
    _runs[slug] = state = {"proc": None, "command": command, "by": by, "started": time.time(), "stopped": False,
                           "boxed": boxed}
    try:
        if boxed:
            await asyncio.to_thread(sandbox.start, slug, _base(slug))
            if install:
                await asyncio.to_thread(sandbox.network, slug, True)
            argv = sandbox.exec_argv(slug, command, timeout, root=install)
            kw = {k: v for k, v in kw.items() if k in ("stdout", "stderr", "stdin", "creationflags")}
            proc = subprocess.Popen(argv, **kw)
        else:
            proc = subprocess.Popen(command, **kw)
    except (OSError, sandbox.SandboxError) as e:
        _runs.pop(slug, None)
        if boxed and install:
            await asyncio.to_thread(sandbox.network, slug, False)
        raise CodeError(f"Lancement impossible : {e}")
    state["proc"] = proc
    bus.publish(topic, {"type": "run", "state": "start", "command": command, "by": by, "timeout": timeout,
                        "where": "conteneur" if boxed else "serveur", "install": install})
    db.log("code", f"Exécution dans {slug} ({by}) : {command[:200]}")
    loop = asyncio.get_running_loop()
    out: list[str] = []
    size = 0

    def pump() -> None:
        nonlocal size
        assert proc.stdout
        while True:
            chunk = proc.stdout.read1(4096) if hasattr(proc.stdout, "read1") else proc.stdout.read(4096)
            if not chunk:
                break
            text = chunk.decode("utf-8", errors="replace")
            size += len(text)
            if size <= MAX_OUTPUT:
                out.append(text)
                bus.publish_threadsafe(loop, topic, {"type": "run", "state": "out", "text": text})
        proc.wait()

    timed_out = False
    try:
        await asyncio.wait_for(asyncio.to_thread(pump), timeout + (10 if boxed else 0))
    except asyncio.TimeoutError:
        timed_out = True
        _kill(proc)
        if boxed:
            await asyncio.to_thread(sandbox.kill_jobs, slug)
    except asyncio.CancelledError:
        _kill(proc)
        if boxed:
            await asyncio.to_thread(sandbox.kill_jobs, slug)
        raise
    finally:
        _runs.pop(slug, None)
        if boxed and install:
            await asyncio.to_thread(sandbox.network, slug, False)      # internet refermé aussitôt
    try:
        code = proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        code = None
    if boxed and code == 124:                     # « timeout » du conteneur : durée maximale dépassée
        timed_out = True
    note = (f"\n[arrêté : {timeout} s dépassées]" if timed_out else
            "\n[arrêté par l'utilisateur]" if state["stopped"] else "") + \
           ("\n[sortie tronquée]" if size > MAX_OUTPUT else "")
    bus.publish(topic, {"type": "run", "state": "end", "code": code, "note": note.strip(),
                        "seconds": round(time.time() - state["started"], 1)})
    return {"code": code, "output": "".join(out)[-MAX_OUTPUT:] + note, "timed_out": timed_out}


def stop_run(slug: str) -> bool:
    st = _runs.get(slug)
    if not st:
        return False
    st["stopped"] = True
    if st.get("proc") is not None:
        _kill(st["proc"])
    if st.get("boxed"):
        from . import sandbox
        sandbox.kill_jobs(slug)
    return True


# ----- IA de code (agent dédié) --------------------------------------------------------------------------------
def agent_tools(exec_on: bool, slug: str = "") -> list[dict]:
    from . import codegraph, sandbox
    tools = [
        {"type": "function", "function": {
            "name": "code_tree", "description": "Liste les fichiers et dossiers du projet (avec leur taille).",
            "parameters": {"type": "object", "properties": {}, "required": []}}},
        {"type": "function", "function": {
            "name": "code_read", "description": "Lit un fichier du projet (numéros de ligne inclus).",
            "parameters": {"type": "object", "properties": {
                "chemin": {"type": "string"},
                "debut": {"type": "integer", "description": "Première ligne (optionnel)"},
                "fin": {"type": "integer", "description": "Dernière ligne (optionnel)"}}, "required": ["chemin"]}}},
        {"type": "function", "function": {
            "name": "code_write",
            "description": "Crée ou réécrit entièrement un fichier (contenu complet, jamais d'abréviation « … »). "
                           "L'utilisateur voit l'écriture en direct.",
            "parameters": {"type": "object", "properties": {
                "chemin": {"type": "string", "description": "Chemin relatif, ex. src/main.py"},
                "contenu": {"type": "string"}}, "required": ["chemin", "contenu"]}}},
        {"type": "function", "function": {
            "name": "code_edit",
            "description": "Modifie une partie d'un fichier : remplace un extrait EXACT et unique par un nouveau "
                           "texte. Préférable à code_write pour une petite modification d'un gros fichier.",
            "parameters": {"type": "object", "properties": {
                "chemin": {"type": "string"},
                "ancien": {"type": "string", "description": "Extrait exact à remplacer (copié du fichier)"},
                "nouveau": {"type": "string"}}, "required": ["chemin", "ancien", "nouveau"]}}},
        {"type": "function", "function": {
            "name": "code_delete", "description": "Supprime un fichier ou dossier (il va dans la corbeille du projet).",
            "parameters": {"type": "object", "properties": {"chemin": {"type": "string"}}, "required": ["chemin"]}}},
        {"type": "function", "function": {
            "name": "code_move", "description": "Renomme ou déplace un fichier ou dossier.",
            "parameters": {"type": "object", "properties": {"de": {"type": "string"}, "vers": {"type": "string"}},
                           "required": ["de", "vers"]}}},
        {"type": "function", "function": {
            "name": "code_search", "description": "Cherche un texte dans tous les fichiers du projet.",
            "parameters": {"type": "object", "properties": {"texte": {"type": "string"}}, "required": ["texte"]}}},
    ]
    if codegraph.installed():
        tools.append(codegraph.TOOL)
    boxed = exec_on and sandbox.ready()
    if exec_on:
        where = ("dans l'environnement Linux clos du projet (conteneur Debian sans internet, dossier /work = le "
                 "projet)" if boxed else "dans le dossier du projet sur le serveur")
        tools.append({"type": "function", "function": {
            "name": "code_run",
            "description": f"Exécute une commande {where} (ex. « python main.py », « python -m pytest », "
                           "« node app.js »), 60 s au plus, et renvoie la sortie. L'utilisateur la voit en direct.",
            "parameters": {"type": "object", "properties": {"commande": {"type": "string"}}, "required": ["commande"]}}})
    if boxed:
        tools += [
            {"type": "function", "function": {
                "name": "sandbox_background",
                "description": "Lance dans l'environnement clos un programme qui reste allumé : serveur web (ex. "
                               "« python -m http.server 8000 »), application graphique (affichée sur l'écran virtuel "
                               ":99). Ensuite, prends une photo avec sandbox_photo.",
                "parameters": {"type": "object", "properties": {"commande": {"type": "string"}},
                               "required": ["commande"]}}},
            {"type": "function", "function": {
                "name": "sandbox_photo",
                "description": "Prend une capture d'écran dans l'environnement clos et te la montre : une page web "
                               "(url, ex. http://localhost:8000) ou, sans url, l'écran virtuel (appli graphique). "
                               "L'utilisateur la voit aussi. Sert à vérifier un résultat visuel.",
                "parameters": {"type": "object", "properties": {
                    "url": {"type": "string"}, "largeur": {"type": "integer"}, "hauteur": {"type": "integer"}},
                    "required": []}}},
            {"type": "function", "function": {
                "name": "sandbox_install",
                "description": "Installe des paquets dans l'environnement clos, avec internet ouvert le temps de la "
                               "commande (ex. « pip install flask », « npm install », « apt-get install -y sqlite3 »).",
                "parameters": {"type": "object", "properties": {"commande": {"type": "string"}},
                               "required": ["commande"]}}},
            {"type": "function", "function": {
                "name": "sandbox_reset",
                "description": "Recrée l'environnement clos à neuf (efface ce qui a été installé ; le projet reste).",
                "parameters": {"type": "object", "properties": {}, "required": []}}},
        ]
    return tools


def _numbered(text: str, start: int = 1, end: int | None = None) -> str:
    lines = text.splitlines()
    end = min(len(lines), end or len(lines))
    start = max(1, start)
    width = len(str(end))
    out = "\n".join(f"{i:>{width}}| {lines[i - 1]}" for i in range(start, end + 1))
    return out if len(out) < 60000 else out[:60000] + "\n[… tronqué : lis la suite avec debut/fin]"


def _executor(slug: str):
    async def execute(name: str, args: dict) -> str:
        try:
            if name == "code_tree":
                return tree_text(slug)
            if name == "code_read":
                text, rel = read(slug, args.get("chemin", ""))
                bus.publish("code:" + slug, {"type": "focus", "path": rel, "by": "ai"})
                if not text:
                    return f"{rel} : fichier vide."
                return f"{rel} ({len(text.splitlines())} lignes) :\n" + _numbered(
                    text, int(args.get("debut") or 1), int(args["fin"]) if args.get("fin") else None)
            if name == "code_write":
                rel = write(slug, args.get("chemin", ""), args.get("contenu", ""), by="ai", animate=True)
                return f"Écrit : {rel} ({len(str(args.get('contenu') or '').splitlines())} lignes)."
            if name == "code_edit":
                rel, line = edit(slug, args.get("chemin", ""), args.get("ancien", ""), args.get("nouveau", ""))
                return f"Modifié : {rel} (vers la ligne {line})."
            if name == "code_delete":
                return f"Mis à la corbeille du projet : {remove(slug, args.get('chemin', ''), by='ai')}"
            if name == "code_move":
                return f"Déplacé vers {move(slug, args.get('de', ''), args.get('vers', ''), by='ai')}"
            if name == "code_search":
                hits = search(slug, args.get("texte", ""))
                return "\n".join(hits) or "Aucun résultat."
            if name in ("code_run", "sandbox_install"):
                res = await run(slug, args.get("commande", ""), by="ai", install=name == "sandbox_install")
                return f"Code de sortie {res['code']}" + (" (délai dépassé)" if res["timed_out"] else "") + \
                    f" :\n{res['output'][-8000:] or '(aucune sortie)'}"
            if name == "code_graph":
                from . import codegraph
                out = await codegraph.ask(slug, _base(slug), str(args.get("action") or "query"),
                                          str(args.get("question") or ""), str(args.get("vers") or ""))
                return out[:12000] or "Rien trouvé dans le graphe."
            if name.startswith("sandbox_"):
                from . import sandbox
                if not project(slug).get("exec"):
                    return "Erreur : l'exécution est désactivée pour ce projet."
                if name == "sandbox_reset":
                    await asyncio.to_thread(sandbox.reset, slug)
                    return await asyncio.to_thread(sandbox.start, slug, _base(slug))
                await asyncio.to_thread(sandbox.start, slug, _base(slug))
                if name == "sandbox_background":
                    out = await asyncio.to_thread(sandbox.background, slug, str(args.get("commande") or ""))
                    bus.publish("code:" + slug, {"type": "run", "state": "bg", "command": args.get("commande", "")})
                    return out
                if name == "sandbox_photo":
                    shot = await asyncio.to_thread(sandbox.photo, slug, str(args.get("url") or ""),
                                                   int(args.get("largeur") or 1280), int(args.get("hauteur") or 800))
                    bus.publish("code:" + slug, {"type": "photo", "url": f"/api/code/{slug}/photos/{shot.name}",
                                                 "what": args.get("url") or "écran"})
                    import base64
                    import io
                    from PIL import Image
                    im = Image.open(shot).convert("RGB")
                    im.thumbnail((1024, 1024))
                    buf = io.BytesIO()
                    im.save(buf, "JPEG", quality=82)
                    return (f"Capture prise ({args.get('url') or 'écran virtuel'}) : regarde-la et vérifie le "
                            "résultat.", [base64.b64encode(buf.getvalue()).decode()])
        except CodeError as e:
            return f"Erreur : {e}"
        except Exception as e:                       # environnement clos, graphe : erreur expliquée à l'IA
            return f"Erreur : {e}"
        return f"Outil inconnu : {name}"
    return execute


def _tools_available() -> str:
    """Interpréteurs présents sur le serveur (ex. Debian n'a que « python3 », pas « python »)."""
    found = [n for n in ("python3", "python", "node", "npm", "go", "cargo", "java", "gcc", "php", "ruby", "bash")
             if shutil.which(n)]
    system = {"win32": "Windows (cmd)", "darwin": "macOS"}.get(sys.platform, "Linux (sh)")
    return f"Système du serveur : {system}. Commandes disponibles : {', '.join(found) or 'aucune trouvée'}."


def _system(p: dict[str, Any], open_file: str = "") -> str:
    from . import codegraph, sandbox
    boxed = p.get("exec") and sandbox.ready()
    n_files = sum(1 for i in tree(p["slug"]) if not i["dir"])
    exec_line = ("Tu as un environnement Linux clos pour tester (conteneur Debian sans internet : python3/python, "
                 "pip, pytest, node, npm, chromium, écran virtuel :99). code_run y exécute des commandes (60 s au "
                 "plus, dossier /work = le projet) ; sandbox_background y lance un serveur ou une appli graphique ; "
                 "sandbox_photo prend une capture d'écran (page web ou écran) que tu peux regarder pour vérifier un "
                 "résultat visuel ; sandbox_install installe des paquets. Teste toujours ce que tu écris."
                 if boxed else
                 "Tu peux exécuter des commandes avec code_run (dans le dossier du projet, 60 s au plus) pour "
                 "tester ton code ; lis la sortie et corrige. " + _tools_available() if p.get("exec") else
                 "L'exécution est désactivée pour ce projet : tu ne peux pas lancer le code ; si c'est utile, dis à "
                 "l'utilisateur qu'il peut l'activer (bouton « Exécution » du Studio).")
    return "\n\n".join(filter(None, [
        f"Tu es l'unité de code de {config.data.get('assistant_name', 'Jarvis')} : un développeur expert qui écrit "
        "du code propre, complet et commenté en français, directement dans les fichiers du projet. L'utilisateur "
        "regarde ton écriture en direct et peut modifier les fichiers en même temps : relis un fichier (code_read) "
        "avant de le modifier.",
        f"Projet : {p['name']}" + (f" — {p['description']}" if p.get("description") else ""),
        "Fichiers actuels :\n" + tree_text(p["slug"]),
        f"Fichier ouvert par l'utilisateur : {open_file}" if open_file else "",
        "Méthode : pour un nouveau fichier, code_write avec le contenu COMPLET ; pour changer quelques lignes, "
        "code_edit avec un extrait exact et unique. Organise le projet (dossiers, README si utile). " + exec_line,
        (f"Gros projet ({n_files} fichiers) : commence par code_graph (god-nodes pour l'architecture, query pour "
         "trouver où agir) au lieu de lire tous les fichiers." if n_files >= 12 and codegraph.installed() else ""),
        "Réponds en français. Termine par un résumé court de ce que tu as fait (fichiers créés ou modifiés) et de "
        "comment lancer le résultat. N'invente pas le contenu d'un fichier : lis-le.",
    ]))


async def sees_images() -> bool:
    from .files import capabilities
    try:
        return "vision" in await capabilities(cfg().get("model") or config.data["model"])
    except Exception:
        return False


async def ask_agent(slug: str, text: str, open_file: str = "", source: str = "code") -> str:
    p = project(slug)
    return await agents.run(
        "code:" + slug, topic="code:" + slug, model=cfg().get("model") or "", system=_system(p, open_file),
        tools=agent_tools(bool(p.get("exec")), slug), execute=_executor(slug), text=text, conv_id=f"code-{slug}",
        source=source, max_rounds=int(cfg().get("max_rounds", 40)), think=bool(cfg().get("think", True)),
        sees_images=await sees_images())


def start_agent(slug: str, text: str, open_file: str = "", source: str = "code") -> bool:
    project(slug)
    return agents.start("code:" + slug, ask_agent(slug, text, open_file, source))


# ----- outils pour Jarvis (conversation principale) : délégation à l'unité de code ----------------------------------
TOOLS = [
    {"type": "function", "function": {
        "name": "code_projects",
        "description": "Liste les projets de code du serveur (unité de code du Studio).",
        "parameters": {"type": "object", "properties": {}, "required": []}}},
    {"type": "function", "function": {
        "name": "code_task",
        "description": "Confie une tâche de programmation à l'unité de code : elle écrit le code dans un projet sur "
                       "le serveur et l'utilisateur la regarde travailler en direct dans le Studio. Crée le projet "
                       "s'il n'existe pas. À utiliser pour « code-moi », « crée un programme / un site / un script », "
                       "« corrige le projet X ».",
        "parameters": {"type": "object", "properties": {
            "projet": {"type": "string", "description": "Nom du projet (existant ou à créer)"},
            "consigne": {"type": "string", "description": "Ce qu'il faut programmer, avec tous les détails donnés"},
            "description": {"type": "string", "description": "Description courte si le projet est nouveau"},
            "continu": {"type": "boolean", "description": "true = mode objectif : l'IA de code travaille en continu, "
                                                          "cycle après cycle (plan, code, tests), jusqu'à ce que tout "
                                                          "soit fait (gros projet)"},
        }, "required": ["projet", "consigne"]}}},
]
TOOL_NAMES = {t["function"]["name"] for t in TOOLS}


async def call_tool(name: str, args: dict[str, Any], ctx: dict | None = None, source: str = "api") -> str:
    try:
        if name == "code_projects":
            items = projects()
            return "\n".join(f"- {p['name']} (id {p['slug']}){' — ' + p['description'] if p['description'] else ''}"
                             f"{' · exécution activée' if p['exec'] else ''}{' · tâche en cours' if p['busy'] else ''}"
                             for p in items) or "Aucun projet de code."
        if name == "code_task":
            ref = str(args.get("projet") or "").strip() or "nouveau projet"
            p = find_project(ref) or create_project(ref, str(args.get("description") or ""))
            if args.get("continu"):
                from . import goalmode
                try:
                    goalmode.start(p["slug"], str(args.get("consigne") or ""))
                except ValueError as e:
                    return f"Erreur : {e}"
            elif not start_agent(p["slug"], str(args.get("consigne") or ""), source=source):
                return f"L'unité de code travaille déjà sur « {p['name']} » : attends qu'elle ait fini."
            if ctx is not None and source in ("client", "mobile"):
                ctx.setdefault("actions", []).append({"type": "open", "studio": "code", "project": p["slug"],
                                                      "title": f"Code · {p['name']}"})
            return (f"Tâche confiée à l'unité de code dans le projet « {p['name']} » : elle écrit le code maintenant "
                    "et l'utilisateur peut la suivre en direct dans le Studio (onglet Code). Dis-le-lui en une phrase.")
    except CodeError as e:
        return f"Erreur : {e}"
    return "Outil inconnu."
