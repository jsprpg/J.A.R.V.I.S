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
MODIFY = {"blender_add", "blender_edit", "blender_import", "blender_python", "blender_file", "blender_recipe"}
BLENDER_HOME = DATA_DIR / "blender"             # Blender téléchargé automatiquement (sans droits administrateur)
_install: dict[str, Any] = {"state": "idle", "progress": 0.0, "error": "", "version": ""}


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
                str(BLENDER_HOME / "blender-*" / "blender"), str(BLENDER_HOME / "blender-*" / "blender.exe"),
                os.path.join(local, "Programs", "Blender", "*", "blender.exe"),
                os.path.join(local, "Programs", "Blender*", "blender.exe"),
                r"C:\Program Files\Blender Foundation\*\blender.exe"]
    found = [p for pat in patterns for p in glob.glob(pat) if os.path.isfile(p)]
    if found:
        return max(found, key=_version_key)
    return shutil.which("blender") or (shutil.which("blender", path="/snap/bin") if sys.platform != "win32" else None)


# ----- installation automatique de Blender (dernière version officielle) ------------------------------------------
def _latest_archive() -> tuple[str, str]:
    """URL et version de la dernière archive officielle pour ce système (Linux x64 ou Windows x64)."""
    import platform
    import urllib.request
    base = "https://download.blender.org/release/"
    machine = platform.machine().lower()
    if machine not in ("x86_64", "amd64"):
        raise Studio3DError(f"Blender officiel n'existe pas pour ce processeur ({machine}).")
    suffix = "windows-x64.zip" if sys.platform == "win32" else "linux-x64.tar.xz"
    req = urllib.request.Request(base, headers={"User-Agent": "Jarvis-Studio3D/1.0"})
    index = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
    dirs = sorted(set(re.findall(r"Blender(\d+)\.(\d+)/", index)), key=lambda t: (int(t[0]), int(t[1])))
    for major, minor in reversed(dirs[-4:]):
        sub = f"{base}Blender{major}.{minor}/"
        page = urllib.request.urlopen(urllib.request.Request(sub, headers={"User-Agent": "Jarvis-Studio3D/1.0"}),
                                      timeout=30).read().decode("utf-8", "replace")
        files = sorted(set(re.findall(r"blender-(\d+\.\d+\.\d+)-" + re.escape(suffix), page)),
                       key=lambda v: tuple(int(x) for x in v.split(".")))
        if files:
            return f"{sub}blender-{files[-1]}-{suffix}", files[-1]
    raise Studio3DError("Aucune archive Blender trouvée sur download.blender.org.")


def _download_and_extract(loop: asyncio.AbstractEventLoop) -> str:
    import tarfile
    import urllib.request
    import zipfile
    url, version = _latest_archive()
    _install.update(state="downloading", version=version, progress=0.0)
    BLENDER_HOME.mkdir(parents=True, exist_ok=True)
    archive = BLENDER_HOME / url.rsplit("/", 1)[1]
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Jarvis-Studio3D/1.0"}),
                                timeout=60) as r, open(archive, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done, last = 0, -1
        while chunk := r.read(1 << 20):
            f.write(chunk)
            done += len(chunk)
            pct = int(done * 100 / total) if total else 0
            if pct != last and pct % 2 == 0:
                last = pct
                _install["progress"] = pct / 100
                bus.publish_threadsafe(loop, "3d", {"type": "install", "state": "downloading", "progress": pct,
                                                    "version": version})
    _install["state"] = "extracting"
    bus.publish_threadsafe(loop, "3d", {"type": "install", "state": "extracting", "version": version})
    if archive.suffix == ".zip":
        with zipfile.ZipFile(archive) as z:
            z.extractall(BLENDER_HOME)
    else:
        with tarfile.open(archive, "r:xz") as t:
            try:
                t.extractall(BLENDER_HOME, filter="data")
            except TypeError:                            # Python < 3.12
                t.extractall(BLENDER_HOME)
    archive.unlink(missing_ok=True)
    exe = find_blender()
    if not exe:
        raise Studio3DError("Archive extraite mais Blender introuvable.")
    if sys.platform != "win32":
        os.chmod(exe, 0o755)
    r = subprocess.run([exe, "-b", "--factory-startup", "--version"], capture_output=True, timeout=120,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode != 0:
        raise Studio3DError("Blender téléchargé mais il ne démarre pas (bibliothèques système manquantes ?). Sous "
                            "Linux : sudo jarvis update les installe. Détail : " +
                            r.stderr.decode("utf-8", "replace").strip()[-200:])
    return exe


async def ensure_blender() -> str:
    """Blender présent ? Sinon, téléchargement automatique de la dernière version dans data/blender."""
    exe = find_blender()
    if exe:
        return exe
    if not cfg().get("auto_install", True):
        raise Studio3DError("Blender n'est pas installé sur le serveur (installation automatique désactivée).")
    if _install["state"] in ("downloading", "extracting"):
        raise Studio3DError(f"Blender est en cours d'installation ({int(_install['progress'] * 100)} %) : "
                            "réessaie dans un moment.")
    _install.update(state="downloading", progress=0.0, error="")
    db.log("studio3d", "Blender absent : téléchargement automatique de la dernière version")
    try:
        exe = await asyncio.to_thread(_download_and_extract, asyncio.get_running_loop())
    except Exception as e:
        _install.update(state="error", error=str(e))
        bus.publish("3d", {"type": "install", "state": "error", "error": str(e)})
        db.log("studio3d", f"Installation automatique de Blender impossible : {e}", "error")
        raise Studio3DError(f"Installation automatique de Blender impossible : {e}")
    _install.update(state="ready", progress=1.0)
    bus.publish("3d", {"type": "install", "state": "ready", "version": _install["version"]})
    db.log("studio3d", f"Blender {_install['version']} installé automatiquement : {exe}")
    return exe


async def auto_install_on_boot() -> None:
    """Au démarrage du serveur : si l'unité 3D est activée et que Blender manque, on l'installe tout seul."""
    await asyncio.sleep(30)
    if cfg().get("enabled", True) and cfg().get("auto_install", True) and not find_blender():
        try:
            await ensure_blender()
        except Studio3DError:
            pass


def install_state() -> dict[str, Any]:
    return dict(_install)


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
        if not self.alive() and not find_blender():
            await ensure_blender()                       # premier usage sans Blender : installation automatique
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

SKILLS_GUIDE = (
    "TES SKILLS (pour faire de beaux modèles) :\n"
    "1) RECETTES avec blender_recipe : objets courants construits d'un coup, aux bonnes proportions. Utilise-les "
    "dès que l'objet (ou une partie de la scène) en fait partie, puis personnalise (options, couleurs) et retouche "
    "les pièces avec blender_edit. Recettes :\n{recipes}\n"
    "2) FICHES DE SAVOIR-FAIRE avec skill_read (lis celles qui concernent ta création AVANT de construire) :\n"
    "{skills}\n"
    "Repères : X droite, Y profondeur, DEVANT = -Y (face à la caméra), Z haut, sol z = 0 ; location = centre de la "
    "pièce ; cylindre vertical par défaut, cône pointe en haut (nez vers l'avant : rotation [90, 0, 0]).")


def system_prompt() -> str:
    from . import skills3d
    skills = "\n".join(f"- {s['name']} : {s['description']}" for s in skills3d.skills())
    return (GUIDE.format(name=config.data.get("assistant_name", "Jarvis")) + "\n\n" +
            SKILLS_GUIDE.format(recipes=skills3d.recipe_lines(), skills=skills))


async def sees_images() -> bool:
    from .files import capabilities
    try:
        return "vision" in await capabilities(cfg().get("model") or config.data["model"])
    except Exception:
        return False


def agent_tools() -> list[dict]:
    from . import skills3d
    return blender_tools.TOOLS + skills3d.TOOLS + ([blender_tools.PYTHON_TOOL] if cfg().get("allow_python") else [])


OPS = {"blender_scene": "scene", "blender_add": "add", "blender_edit": "edit", "blender_render": "render",
       "blender_export": "export", "blender_import": "import", "blender_file": "file", "blender_python": "python"}


async def _execute(name: str, args: dict) -> Any:
    from . import skills3d
    if name == "skill_list":
        return "\n".join(f"- {s['name']} : {s['title']} — {s['description']}" for s in skills3d.skills())
    if name == "skill_read":
        text = skills3d.skill_text(str(args.get("nom") or ""))
        if text is None:
            return "Fiche inconnue. Fiches : " + ", ".join(s["name"] for s in skills3d.skills())
        bus.publish("3d", {"type": "skill", "name": str(args.get("nom"))})
        return text
    if name == "blender_recipe":
        try:
            objs = skills3d.build(args.get("recette", ""), args.get("options") or {}, args.get("position"),
                                  args.get("orientation") or 0, args.get("echelle") or 1, str(args.get("nom") or ""))
        except KeyError as e:
            return f"Erreur : {e.args[0]}"
        made = []
        for k in range(0, len(objs), 60):               # le pont crée au plus 60 pièces par appel
            try:
                resp = await studio.call("add", {"objects": objs[k:k + 60]})
            except Studio3DError as e:
                return f"Erreur : {e}"
            if not resp.get("ok"):
                return resp.get("prefix", "") + f"Erreur Blender : {resp.get('error')}"
            made.append(resp.get("prefix", "") + str(resp.get("result", "")))
        text = f"Recette « {objs and objs[0]['name'].rsplit(' ', 1)[0]} » construite ({len(objs)} pièces). " + \
            " ".join(made)[:3000]
        ev = await studio.preview()
        if ev.get("error"):
            return text + f"\n(aperçu indisponible : {ev['error']})"
        return _with_image(text, ev)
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
            return _with_image(text, ev)
    return (text, images) if images else text


def _with_image(text: str, ev: dict) -> Any:
    """Joint l'aperçu à la réponse de l'outil : l'IA voit ce qu'elle vient de construire."""
    try:
        from PIL import Image
        import io
        im = Image.open(LIVE / Path(ev["image"]).name).convert("RGB")
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=80)
        return text, [base64.b64encode(buf.getvalue()).decode()]
    except Exception:
        return text


async def ask_agent(text: str, source: str = "studio3d") -> str:
    model = cfg().get("model") or config.data["model"]
    return await agents.run(KEY, topic="3d", model=model, system=system_prompt(), tools=agent_tools(),
                            execute=_execute, text=text, conv_id="studio3d", source=source,
                            max_rounds=int(cfg().get("max_rounds", 30)), sees_images=await sees_images(),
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
            "continu": {"type": "boolean", "description": "true = mode objectif : l'IA 3D travaille en continu, cycle "
                                                          "après cycle, jusqu'à un résultat abouti (grosse scène)"},
        }, "required": ["consigne"]}}},
]
TOOL_NAMES = {t["function"]["name"] for t in TOOLS}


def available() -> bool:
    """Unité 3D proposée si Blender est là, ou s'il peut s'installer tout seul (Linux/Windows x64)."""
    if not cfg().get("enabled", True):
        return False
    if find_blender():
        return True
    import platform
    return bool(cfg().get("auto_install", True)) and platform.machine().lower() in ("x86_64", "amd64")


async def call_tool(name: str, args: dict[str, Any], ctx: dict | None = None, source: str = "api") -> str:
    if name != "studio3d_task":
        return "Outil inconnu."
    if not available():
        return "Erreur : Blender n'est pas installé sur le serveur (l'unité 3D en a besoin)."
    if args.get("continu"):
        from . import goalmode
        try:
            goalmode.start(goalmode.UNIT_3D, str(args.get("consigne") or ""))
        except ValueError as e:
            return f"Erreur : {e}"
    elif not start_agent(str(args.get("consigne") or ""), source=source):
        return "L'unité 3D travaille déjà sur une création : attends qu'elle ait fini (ou arrête-la dans le Studio)."
    if ctx is not None and source in ("client", "mobile"):
        ctx.setdefault("actions", []).append({"type": "open", "studio": "3d", "title": "Studio 3D"})
    return ("Création confiée à l'unité 3D du serveur : elle construit la scène maintenant et l'utilisateur peut la "
            "suivre en direct dans le Studio (onglet 3D). Dis-le-lui en une phrase.")
