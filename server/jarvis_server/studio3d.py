"""Unité 3D du serveur : Blender tourne sans écran SUR LE SERVEUR, piloté par une IA 3D dédiée (modèle réglable).
Rien n'est calculé sur le PC ou le téléphone : ils affichent seulement ce que l'IA construit, en direct.

Après chaque modification de la scène, un aperçu (image + modèle glb orientable) est diffusé sur le canal « 3d ».
Les projets (.blend), rendus et exports sont rangés dans data/studio3d/.
"""
from __future__ import annotations

import asyncio
import base64
import glob
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

from . import agents, blender_tools
from .bus import bus
from .config import BASE_DIR, DATA_DIR, config
from .db import db

ROOT = DATA_DIR / "studio3d"
LIVE = ROOT / "live"
BRIDGE = BASE_DIR / "blender_bridge.py"
KEY = "3d"
TIMEOUTS = {"render": 900, "export": 300, "import": 300, "file": 120, "preview": 180}
MODIFY = {"blender_add", "blender_edit", "blender_import", "blender_python", "blender_file"}


class Studio3DError(RuntimeError):
    pass


def cfg() -> dict[str, Any]:
    return config.data.get("studio3d", {})


def _version_key(path: str) -> tuple:
    nums = re.findall(r"(\d+)\.(\d+)(?:\.(\d+))?", path)
    return tuple(int(x or 0) for x in nums[-1]) if nums else (0,)


def find_blender() -> str | None:
    """Blender du serveur : réglage, sinon /opt/blender (installeur Linux), installations Windows, PATH."""
    configured = str(cfg().get("blender_path") or "").strip()
    if configured and Path(configured).is_file():
        return configured
    local = os.environ.get("LOCALAPPDATA", "")
    patterns = ["/opt/blender/blender", "/opt/blender*/blender", "/usr/local/blender*/blender",
                os.path.join(local, "Programs", "Blender", "*", "blender.exe"),
                os.path.join(local, "Programs", "Blender*", "blender.exe"),
                r"C:\Program Files\Blender Foundation\*\blender.exe"]
    found = [p for pat in patterns for p in glob.glob(pat) if os.path.isfile(p)]
    if found:
        return max(found, key=_version_key)
    return shutil.which("blender") or (shutil.which("blender", path="/snap/bin") if sys.platform != "win32" else None)


class Studio:
    def __init__(self) -> None:
        self.proc: subprocess.Popen | None = None
        self.port = 0
        self.token = ""
        self.version = ""
        self.lock = threading.Lock()
        self.frame = 0
        self.last: dict[str, Any] = {}           # dernier aperçu diffusé (pour un écran qui s'ouvre)

    def alive(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def _start(self) -> str:
        exe = find_blender()
        if not exe:
            raise Studio3DError("Blender n'est pas installé sur le serveur. Sous Linux : sudo bash "
                                "/opt/jarvis/install.sh --blender-only (télécharge Blender dans /opt/blender), puis "
                                "sudo jarvis restart. Sinon, indiquez son chemin dans le panel (Paramètres > Unités "
                                "Code & 3D).")
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.token = secrets.token_urlsafe(24)
        ROOT.mkdir(parents=True, exist_ok=True)
        LIVE.mkdir(parents=True, exist_ok=True)
        env = {**os.environ, "JARVIS_BLENDER_PORT": str(self.port), "JARVIS_BLENDER_TOKEN": self.token,
               "JARVIS_3D_DIR": str(ROOT), "JARVIS_BLENDER_PYTHON": "1" if cfg().get("allow_python") else "0",
               "BLENDER_USER_RESOURCES": str(ROOT / "blender-user")}     # réglages Blender dans data (service)
        log = open(ROOT / "blender.log", "ab")
        self.proc = subprocess.Popen([exe, "-b", "--factory-startup", "--python", str(BRIDGE)], env=env,
                                     cwd=str(ROOT), stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        deadline = time.time() + 120
        while time.time() < deadline:
            if self.proc.poll() is not None:
                raise Studio3DError("Blender s'est arrêté au démarrage (voir data/studio3d/blender.log).")
            try:
                self.version = self._send("ping", {}, 5)["result"]
                db.log("studio3d", f"{self.version} démarré sur le serveur (sans écran)")
                return self.version
            except OSError:
                time.sleep(0.5)
        raise Studio3DError("Blender ne répond pas (démarrage trop long).")

    def _send(self, op: str, args: dict, timeout: float) -> dict:
        with socket.create_connection(("127.0.0.1", self.port), timeout=5) as s:
            s.settimeout(timeout)
            s.sendall(json.dumps({"token": self.token, "op": op, "args": args}).encode("utf-8") + b"\n")
            buf = b""
            while not buf.endswith(b"\n"):
                chunk = s.recv(65536)
                if not chunk:
                    break
                buf += chunk
        if not buf:
            raise OSError("réponse vide")
        return json.loads(buf)

    def call_sync(self, op: str, args: dict) -> dict:
        with self.lock:
            prefix = ""
            if not self.alive():
                prefix = self._start() + " (Blender vient de démarrer sur le serveur : nouvelle scène vide).\n"
            try:
                resp = self._send(op, args, TIMEOUTS.get(op, 120))
            except OSError as e:
                raise Studio3DError(f"Blender ne répond plus : {e}")
        resp["prefix"] = prefix
        return resp

    async def call(self, op: str, args: dict) -> dict:
        return await asyncio.to_thread(self.call_sync, op, args)

    def stop(self) -> bool:
        if self.alive():
            self.proc.terminate()
            try:
                self.proc.wait(10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
            self.proc = None
            bus.publish("3d", {"type": "status", "running": False})
            return True
        return False

    async def preview(self) -> dict[str, Any]:
        """Aperçu après une modification : image + glb, diffusés aux écrans ouverts."""
        self.frame += 1
        n = self.frame
        img, glb = LIVE / f"frame-{n}.jpg", LIVE / f"scene-{n}.glb"
        try:
            resp = await self.call("preview", {"image": str(img), "glb": str(glb),
                                               "engine": cfg().get("preview_engine") or "workbench",
                                               "resolution": [960, 540]})
            scene = await self.call("scene", {})
        except Studio3DError as e:
            return {"error": str(e)}
        for old in LIVE.glob("*"):                      # on garde les 6 derniers aperçus
            m = re.search(r"-(\d+)\.", old.name)
            if m and int(m.group(1)) < n - 5:
                old.unlink(missing_ok=True)
        files = resp.get("files") or []
        ev = {"type": "frame", "n": n,
              "image": f"/api/3d/files/live/{img.name}" if str(img) in files else "",
              "glb": f"/api/3d/files/live/{glb.name}" if str(glb) in files else "",
              "scene": scene.get("result", "") if scene.get("ok") else "", "note": resp.get("result", "")}
        self.last = ev
        bus.publish("3d", ev)
        return ev


studio = Studio()


# ----- fichiers de l'unité 3D servis aux écrans ------------------------------------------------------------
def file_path(sub: str, name: str) -> Path:
    folders = {"live": LIVE, "rendus": ROOT / "Rendus", "exports": ROOT / "Exports"}
    base = folders.get(sub)
    if not base:
        raise Studio3DError("Dossier inconnu.")
    p = (base / name).resolve()
    if p.parent != base.resolve() or not p.is_file():
        raise Studio3DError("Fichier introuvable.")
    return p


def _url_for(path: str) -> str:
    p = Path(path)
    sub = {"Rendus": "rendus", "Exports": "exports", "live": "live"}.get(p.parent.name, "")
    return f"/api/3d/files/{sub}/{p.name}" if sub else ""


def projects() -> list[dict[str, Any]]:
    ROOT.mkdir(parents=True, exist_ok=True)
    out = []
    for f in sorted(ROOT.glob("*.blend"), key=lambda p: -p.stat().st_mtime):
        out.append({"name": f.stem, "size": f.stat().st_size,
                    "modified": time.strftime("%Y-%m-%d %H:%M", time.localtime(f.stat().st_mtime))})
    return out


def exports() -> list[dict[str, Any]]:
    out = []
    for sub, folder in (("exports", ROOT / "Exports"), ("rendus", ROOT / "Rendus")):
        if folder.is_dir():
            for f in sorted(folder.iterdir(), key=lambda p: -p.stat().st_mtime)[:40]:
                if f.is_file():
                    out.append({"name": f.name, "kind": sub, "url": f"/api/3d/files/{sub}/{f.name}",
                                "size": f.stat().st_size})
    return out


# ----- IA 3D (agent dédié) ------------------------------------------------------------------------------------
GUIDE = (
    "Tu es l'unité 3D de {name} : une IA spécialisée qui construit des scènes 3D dans Blender, qui tourne sur le "
    "serveur. L'utilisateur regarde la scène se construire en direct : après chaque modification, un aperçu est mis "
    "à jour automatiquement (inutile d'appeler blender_render pour ça ; blender_render sert au rendu final de "
    "qualité). Unités : mètres, Z vers le haut. Pour une nouvelle création, commence par blender_file action new ; "
    "sinon lis la scène avec blender_scene. Ne calcule pas les hauteurs toi-même : un objet sans location est posé "
    "au sol ; « on » pose un objet sur un autre (empiler) ; « stick_to » le colle à la surface d'un autre, du côté "
    "front, back, left, right ou top, avec offset [horizontal, vertical]. Formes : anneau = torus ; chapeau = "
    "cylindre large et plat puis cylindre étroit posé dessus ; donne toujours une taille à chaque pièce. Construis un "
    "objet complexe en pièces simples, en un seul blender_add avec une liste, dans l'ordre (le support avant ce qui "
    "est posé dessus), avec des noms clairs en français et des couleurs. Corrige avec blender_edit. Enregistre le "
    "projet (blender_file save avec un nom) quand une création est terminée. Termine par un résumé court en "
    "français. N'invente jamais le contenu d'une scène : lis-la.")


def agent_tools() -> list[dict]:
    return blender_tools.TOOLS + ([blender_tools.PYTHON_TOOL] if cfg().get("allow_python") else [])


OPS = {"blender_scene": "scene", "blender_add": "add", "blender_edit": "edit", "blender_render": "render",
       "blender_export": "export", "blender_import": "import", "blender_file": "file", "blender_python": "python"}


async def _execute(name: str, args: dict) -> Any:
    op = OPS.get(name)
    if not op or (op == "python" and not cfg().get("allow_python")):
        return f"Outil inconnu : {name}"
    if op == "import":
        from . import files as fileslib
        from .db import db as _db
        row = _db.file(str(args.get("file_id") or ""))
        path = fileslib.original(row) if row else None
        if not path:
            return "Erreur : fichier introuvable ou original non conservé (voir files_list)."
        args = {"path": str(path)}
    try:
        resp = await studio.call(op, args)
    except Studio3DError as e:
        return f"Erreur : {e}"
    if not resp.get("ok"):
        return resp.get("prefix", "") + f"Erreur Blender : {resp.get('error')}"
    text = resp.get("prefix", "") + str(resp.get("result", ""))
    files = [f for f in resp.get("files") or [] if os.path.isfile(f)]
    images: list[str] = []
    if op == "render" and files:
        bus.publish("3d", {"type": "render", "image": _url_for(files[0]), "text": text})
        try:
            from PIL import Image
            import io
            im = Image.open(files[0]).convert("RGB")
            im.thumbnail((768, 768))
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=85)
            images = [base64.b64encode(buf.getvalue()).decode()]
        except Exception:
            pass
    elif op == "export" and files:
        bus.publish("3d", {"type": "export", "url": _url_for(files[0]), "name": Path(files[0]).name})
    if name in MODIFY:
        ev = await studio.preview()
        if ev.get("error"):
            text += f"\n(aperçu indisponible : {ev['error']})"
        elif ev.get("image") and not images and name != "blender_file":   # l'IA ne revoit que ce qu'elle a construit
            try:
                from PIL import Image
                import io
                im = Image.open(LIVE / Path(ev["image"]).name).convert("RGB")
                buf = io.BytesIO()
                im.save(buf, "JPEG", quality=80)
                images = [base64.b64encode(buf.getvalue()).decode()]
            except Exception:
                pass
    return (text, images) if images else text


async def ask_agent(text: str, source: str = "studio3d") -> str:
    from .files import capabilities
    model = cfg().get("model") or config.data["model"]
    try:
        sees = "vision" in await capabilities(model)
    except Exception:
        sees = False
    system = GUIDE.format(name=config.data.get("assistant_name", "Jarvis"))
    return await agents.run(KEY, topic="3d", model=model, system=system, tools=agent_tools(), execute=_execute,
                            text=text, conv_id="studio3d", source=source,
                            max_rounds=int(cfg().get("max_rounds", 30)), sees_images=sees,
                            think=bool(cfg().get("think", False)))


def start_agent(text: str, source: str = "studio3d") -> bool:
    return agents.start(KEY, ask_agent(text, source))


# ----- outils pour Jarvis (conversation principale) ---------------------------------------------------------------
TOOLS = [
    {"type": "function", "function": {
        "name": "studio3d_task",
        "description": "Confie une création 3D à l'unité 3D du serveur (Blender sans écran, IA 3D dédiée) : "
                       "l'utilisateur la regarde construire en direct dans le Studio, sans charger son PC. À "
                       "utiliser pour « modélise », « crée une scène 3D », « fais-moi un objet 3D ».",
        "parameters": {"type": "object", "properties": {
            "consigne": {"type": "string", "description": "Ce qu'il faut créer ou modifier, avec tous les détails"},
        }, "required": ["consigne"]}}},
]
TOOL_NAMES = {t["function"]["name"] for t in TOOLS}


def available() -> bool:
    return bool(cfg().get("enabled", True)) and bool(find_blender())


async def call_tool(name: str, args: dict[str, Any], ctx: dict | None = None, source: str = "api") -> str:
    if name != "studio3d_task":
        return "Outil inconnu."
    if not find_blender():
        return "Erreur : Blender n'est pas installé sur le serveur (l'unité 3D en a besoin)."
    if not start_agent(str(args.get("consigne") or ""), source=source):
        return "L'unité 3D travaille déjà sur une création : attends qu'elle ait fini (ou arrête-la dans le Studio)."
    if ctx is not None and source in ("client", "mobile"):
        ctx.setdefault("actions", []).append({"type": "open", "studio": "3d", "title": "Studio 3D"})
    return ("Création confiée à l'unité 3D du serveur : elle construit la scène maintenant et l'utilisateur peut la "
            "suivre en direct dans le Studio (onglet 3D). Dis-le-lui en une phrase.")
