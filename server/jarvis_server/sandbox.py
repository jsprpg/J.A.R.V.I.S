"""Environnement Linux clos de l'unité de code : un conteneur Docker par projet, sans réseau.

- Le dossier du projet y est monté dans /work ; l'IA y lance ses tests (code_run), des programmes en arrière-plan
  (serveur web, application graphique sur l'écran virtuel :99) et y prend des captures d'écran (« photos »).
- Clos : réseau interne propre au projet (--internal : aucune sortie), mémoire/processeurs/processus limités, aucune capacité Linux, pas d'élévation de droits.
  Internet n'est ouvert qu'un instant, et seulement par l'outil d'installation de paquets.
- Image : jarvis-sandbox:1, construite depuis sandbox/Dockerfile (installeur, ou bouton du Studio).
"""
from __future__ import annotations

import asyncio
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from .bus import bus
from .config import BASE_DIR, DATA_DIR, config
from .db import db

IMAGE = "jarvis-sandbox:1"
DOCKERFILE_DIR = BASE_DIR / "sandbox"
PHOTOS = DATA_DIR / "code" / ".photos"
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_status: dict[str, Any] = {"t": 0.0}
_building = False


class SandboxError(RuntimeError):
    pass


def cfg() -> dict[str, Any]:
    return config.data.get("code", {}).get("sandbox", {}) or {}


def docker_bin() -> str | None:
    return str(cfg().get("docker") or "") or shutil.which("docker")


def _docker(*args: str, timeout: float = 60, input_: bytes | None = None) -> subprocess.CompletedProcess:
    exe = docker_bin()
    if not exe:
        raise SandboxError("Docker n'est pas installé sur le serveur.")
    try:
        return subprocess.run([exe, *args], capture_output=True, timeout=timeout, input=input_,
                              creationflags=NOWIN)
    except subprocess.TimeoutExpired:
        raise SandboxError(f"Docker ne répond pas ({' '.join(args[:2])}).")
    except OSError as e:
        raise SandboxError(f"Docker inaccessible : {e}")


def status(force: bool = False) -> dict[str, Any]:
    """Docker présent et démarré ? image construite ? (mis en cache 20 s)."""
    if not force and time.time() - _status["t"] < 20:
        return _status
    out: dict[str, Any] = {"t": time.time(), "docker": False, "image": False, "building": _building, "error": ""}
    if not cfg().get("enabled", True):
        out["error"] = "Environnement clos désactivé dans les réglages."
    elif not docker_bin():
        out["error"] = ("Docker n'est pas installé sur le serveur (Linux : sudo bash /opt/jarvis/install.sh "
                        "--sandbox-only, puis sudo jarvis restart).")
    else:
        try:
            r = _docker("version", "--format", "{{.Server.Version}}", timeout=15)
            if r.returncode != 0:
                msg = r.stderr.decode("utf-8", "replace").strip().splitlines()
                out["error"] = "Docker ne répond pas : " + (msg[-1] if msg else "service arrêté ?") + \
                    (" (le service Jarvis doit être dans le groupe docker)" if "permission" in " ".join(msg) else "")
            else:
                out["docker"] = True
                out["version"] = r.stdout.decode().strip()
                out["image"] = _docker("image", "inspect", IMAGE, timeout=15).returncode == 0
                if not out["image"]:
                    out["error"] = "Image de l'environnement clos pas encore construite."
        except SandboxError as e:
            out["error"] = str(e)
    _status.clear()
    _status.update(out)
    return out


def ready() -> bool:
    s = status()
    return bool(s["docker"] and s["image"])


def cname(slug: str) -> str:
    return "jarvis-sb-" + re.sub(r"[^a-z0-9-]", "-", slug.lower())[:40]


def netname(slug: str) -> str:
    """Réseau interne propre au projet : aucune sortie (ni internet, ni la machine, ni les autres projets)."""
    return "jarvis-sbnet-" + re.sub(r"[^a-z0-9-]", "-", slug.lower())[:40]


def _ensure_net(slug: str) -> None:
    if _docker("network", "inspect", netname(slug), timeout=15).returncode != 0:
        r = _docker("network", "create", "--internal", "--label", "jarvis.sandbox=1", netname(slug), timeout=30)
        if r.returncode != 0:
            raise SandboxError("Réseau isolé impossible : " + r.stderr.decode("utf-8", "replace")[-200:])


def _state(slug: str) -> str:
    r = _docker("inspect", "-f", "{{.State.Status}}", cname(slug), timeout=15)
    return r.stdout.decode().strip() if r.returncode == 0 else "absent"


def container_status(slug: str) -> str:
    try:
        return _state(slug) if ready() else "indisponible"
    except SandboxError:
        return "indisponible"


# ----- image ------------------------------------------------------------------------------------------------
async def build_image(topic: str = "code") -> bool:
    """Construit l'image (plusieurs minutes la première fois : Debian + Python + Node + Chromium)."""
    global _building
    if _building:
        return False
    _building = True
    bus.publish(topic, {"type": "sandbox", "state": "build-start"})
    loop = asyncio.get_running_loop()

    def work() -> int:
        exe = docker_bin()
        proc = subprocess.Popen([exe, "build", "-t", IMAGE, str(DOCKERFILE_DIR)], stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, creationflags=NOWIN)
        assert proc.stdout
        for line in iter(proc.stdout.readline, b""):
            bus.publish_threadsafe(loop, topic, {"type": "sandbox", "state": "build-log",
                                                 "text": line.decode("utf-8", "replace")})
        return proc.wait()
    try:
        code = await asyncio.to_thread(work)
    finally:
        _building = False
    status(force=True)
    ok = code == 0
    db.log("sandbox", "Image de l'environnement clos construite" if ok else "Construction de l'image échouée",
           "info" if ok else "error")
    bus.publish(topic, {"type": "sandbox", "state": "build-end", "ok": ok})
    return ok


# ----- conteneur du projet ---------------------------------------------------------------------------------------
def _require() -> None:
    s = status()
    if not s["docker"] or not s["image"]:
        raise SandboxError(s["error"] or "Environnement clos indisponible.")


def start(slug: str, project_dir: Path) -> str:
    _require()
    name = cname(slug)
    st = _state(slug)
    if st == "running":
        return "L'environnement Linux clos est déjà démarré."
    if st in ("exited", "created", "paused"):
        r = _docker("start", name, timeout=60)
        if r.returncode != 0:
            raise SandboxError(r.stderr.decode("utf-8", "replace").strip()[-300:])
    else:
        mem = str(cfg().get("memory") or "2g")
        _ensure_net(slug)
        args = ["run", "-d", "--name", name, "--hostname", "sandbox", "--network", netname(slug),
                "--memory", mem, "--memory-swap", mem, "--cpus", str(cfg().get("cpus") or 2), "--pids-limit", "512",
                "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--shm-size", "256m",
                "-e", "DISPLAY=:99", "-e", "HOME=/tmp/home", "-v", f"{project_dir}:/work", "-w", "/work",
                "--label", "jarvis.sandbox=1"]
        if hasattr(os, "getuid"):                       # Linux : mêmes droits que le service sur les fichiers
            args += ["--user", f"{os.getuid()}:{os.getgid()}"]
        tz = _timezone()
        if tz:                                          # même heure que le serveur (pages, journaux, tests)
            args += ["-e", f"TZ={tz}"]
        r = _docker(*args, IMAGE, "sleep", "infinity", timeout=120)
        if r.returncode != 0:
            raise SandboxError("Démarrage du conteneur impossible : " + r.stderr.decode("utf-8", "replace")[-300:])
    # écran virtuel pour les applications graphiques (captures de l'écran)
    _docker("exec", "-d", name, "Xvfb", ":99", "-screen", "0", "1280x800x24", "-nolisten", "tcp", timeout=20)
    db.log("sandbox", f"Environnement clos démarré : {name}")
    bus.publish("code:" + slug, {"type": "sandbox", "state": "status", "status": "running"})
    return "Environnement Linux clos démarré (Debian, Python 3, Node.js, Chromium, écran virtuel :99, sans internet)."


def stop(slug: str) -> bool:
    try:
        r = _docker("stop", "-t", "2", cname(slug), timeout=30)
    except SandboxError:
        return False
    bus.publish("code:" + slug, {"type": "sandbox", "state": "status", "status": "exited"})
    return r.returncode == 0


def reset(slug: str) -> bool:
    try:
        r = _docker("rm", "-f", cname(slug), timeout=30)
        _docker("network", "rm", netname(slug), timeout=30)
    except SandboxError:
        return False
    bus.publish("code:" + slug, {"type": "sandbox", "state": "status", "status": "absent"})
    return r.returncode == 0


def kill_jobs(slug: str) -> None:
    """Bouton Arrêter : termine tout ce qui tourne dans le conteneur, sauf le conteneur et l'écran virtuel."""
    script = "for p in $(ps -eo pid=,comm= | awk '$1!=1 && $2!=\"Xvfb\" && $2!=\"ps\" && $2!=\"awk\" " \
             "&& $2!=\"sh\" {print $1}'); do kill -9 $p 2>/dev/null; done"
    try:
        _docker("exec", cname(slug), "sh", "-c", script, timeout=15)
    except SandboxError:
        pass


def exec_argv(slug: str, command: str, timeout: int, root: bool = False) -> list[str]:
    """Commande « docker exec » : la durée maximale est appliquée DANS le conteneur (timeout de coreutils)."""
    argv = [docker_bin() or "docker", "exec", "-i"]
    if root:
        argv += ["-u", "0"]
    return argv + [cname(slug), "timeout", "-k", "5", str(timeout), "bash", "-lc", command]


def _timezone() -> str:
    """Fuseau horaire IANA du serveur (ex. Europe/Paris) : réglage, TZ, /etc/timezone ou /etc/localtime."""
    tz = str(cfg().get("timezone") or os.environ.get("TZ") or "")
    if tz:
        return tz
    try:
        tz = Path("/etc/timezone").read_text(encoding="utf-8").strip()
        if tz:
            return tz
    except OSError:
        pass
    try:
        target = os.path.realpath("/etc/localtime")
        if "zoneinfo/" in target:
            return target.split("zoneinfo/", 1)[1]
    except OSError:
        pass
    if sys.platform == "win32":                         # Windows : correspondance des fuseaux les plus courants
        try:
            import time as _t
            name = _t.tzname[0].lower()
            return {"paris": "Europe/Paris", "europe de l": "Europe/Paris", "romance": "Europe/Paris",
                    "w. europe": "Europe/Paris", "gmt standard": "Europe/London"}.get(
                next((k for k in ("romance", "w. europe", "europe de l", "paris", "gmt standard") if k in name), ""), "")
        except Exception:
            return ""
    return ""


def background(slug: str, command: str) -> str:
    """Lance un programme qui reste allumé (serveur web, appli graphique) ; sa sortie va dans un journal."""
    _require()
    if _state(slug) != "running":
        raise SandboxError("Environnement non démarré.")
    n = int(time.time()) % 100000
    log = f"/tmp/bg-{n}.log"
    r = _docker("exec", "-d", cname(slug), "bash", "-lc", f"nohup bash -lc {_q(command)} > {log} 2>&1 &", timeout=30)
    if r.returncode != 0:
        raise SandboxError(r.stderr.decode("utf-8", "replace")[-300:])
    time.sleep(2)
    tail = _docker("exec", cname(slug), "tail", "-n", "20", log, timeout=15).stdout.decode("utf-8", "replace")
    return f"Lancé en arrière-plan (journal {log}). Début de la sortie :\n{tail or '(rien pour l’instant)'}"


def _q(s: str) -> str:
    return "'" + s.replace("'", "'\"'\"'") + "'"


def network(slug: str, on: bool) -> None:
    """Ouvre (ou referme) internet pour le conteneur : uniquement le temps d'une installation."""
    _docker("network", "connect" if on else "disconnect", "bridge", cname(slug), timeout=30)


def photo(slug: str, url: str = "", width: int = 1280, height: int = 800) -> Path:
    """Capture : une page web (Chromium sans écran) ou l'écran virtuel :99 (applications graphiques)."""
    _require()
    if _state(slug) != "running":
        raise SandboxError("Environnement non démarré.")
    width, height = max(320, min(int(width), 2560)), max(240, min(int(height), 1600))
    inner = f"/tmp/photo-{int(time.time() * 1000)}.png"
    if url:
        if not re.match(r"^(https?://|file:///)", url):
            url = "http://" + url
        cmd = ["chromium", "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
               "--disable-dev-shm-usage", f"--window-size={width},{height}", f"--screenshot={inner}",
               "--virtual-time-budget=3000", url]
    else:
        cmd = ["import", "-display", ":99", "-window", "root", inner]
    r = _docker("exec", cname(slug), "timeout", "40", *cmd, timeout=60)
    PHOTOS.mkdir(parents=True, exist_ok=True)
    dest = PHOTOS / f"{slug}-{int(time.time() * 1000)}.png"
    cp = _docker("cp", f"{cname(slug)}:{inner}", str(dest), timeout=30)
    if cp.returncode != 0 or not dest.exists():
        err = (r.stderr or b"").decode("utf-8", "replace").strip().splitlines()
        raise SandboxError("Capture impossible" + (f" : {err[-1]}" if err else "") +
                           (" (la page répond-elle ? lancez d'abord le serveur avec sandbox_background)" if url else
                            " (aucune application graphique ouverte sur l'écran :99 ?)"))
    for old in sorted(PHOTOS.glob(f"{slug}-*.png"))[:-30]:     # on garde les 30 dernières captures du projet
        old.unlink(missing_ok=True)
    return dest


def photo_path(slug: str, name: str) -> Path:
    p = (PHOTOS / name).resolve()
    if p.parent != PHOTOS.resolve() or not p.name.startswith(slug + "-") or not p.is_file():
        raise SandboxError("Capture introuvable.")
    return p
