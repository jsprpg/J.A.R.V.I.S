"""Mise à jour du logiciel PC en un clic : il compare sa version à celle proposée par le serveur Jarvis
(data/downloads/Jarvis.exe + Jarvis.exe.json), télécharge le nouvel exe, vérifie son empreinte SHA-256, prend sa
place et se relance. Windows permet de renommer un exe en cours d'exécution : l'ancien devient Jarvis.old.exe,
supprimé au démarrage suivant."""
from __future__ import annotations

import ctypes
import hashlib
import logging
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable

from . import __version__
from .settings import APP_DIR

log = logging.getLogger("jarvis.update")


def build_info() -> dict:
    try:
        from . import _build                      # généré par build.ps1
        return {"version": _build.VERSION, "commit": _build.COMMIT, "built": _build.BUILT}
    except ImportError:
        return {"version": __version__, "commit": "", "built": ""}


def frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def compare(latest: dict) -> dict:
    """Le serveur propose-t-il une version plus récente que celle-ci ?"""
    cur = build_info()
    out = {"current": cur, "latest": latest, "frozen": frozen(), "available": False}
    if not latest.get("available") or not latest.get("sha256"):
        return out
    if latest.get("commit") and latest.get("commit") == cur.get("commit"):
        return out
    newer = (latest.get("built") or "") > (cur.get("built") or "")   # dates ISO : comparables en texte
    out["available"] = bool(newer or (not cur.get("built") and latest.get("commit")))
    return out


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def install(server, latest: dict, progress: Callable[[float], None]) -> Path:
    """Télécharge et met en place le nouvel exe ; renvoie son chemin (à relancer)."""
    if not frozen():
        raise RuntimeError("Mode développement : mettez le code à jour avec git pull.")
    exe = Path(sys.executable)
    folder = APP_DIR / "update"
    folder.mkdir(parents=True, exist_ok=True)
    new = folder / "Jarvis.exe.new"
    server.download_client(new, progress, latest.get("size") or 0)
    if _sha256(new) != str(latest.get("sha256", "")).lower():
        new.unlink(missing_ok=True)
        raise RuntimeError("Empreinte SHA-256 incorrecte : téléchargement rejeté.")
    old = exe.with_name("Jarvis.old.exe")
    old.unlink(missing_ok=True)
    exe.rename(old)                               # autorisé même pendant l'exécution
    try:
        os.replace(new, exe)
    except OSError:
        old.rename(exe)                           # on remet l'ancien en place
        raise
    log.info("Logiciel mis à jour : %s → %s", build_info().get("commit", "")[:7], str(latest.get("commit", ""))[:7])
    return exe


def relaunch(exe: Path) -> None:
    flags = 0x00000008 | 0x00000200                # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    subprocess.Popen([str(exe), "--wait-pid", str(os.getpid())], creationflags=flags, close_fds=True)


def on_start(argv: list[str]) -> None:
    """Au lancement : attendre la fin de l'ancienne version, puis supprimer Jarvis.old.exe."""
    if "--wait-pid" in argv:
        try:
            pid = int(argv[argv.index("--wait-pid") + 1])
            h = ctypes.windll.kernel32.OpenProcess(0x00100000, False, pid)    # SYNCHRONIZE
            if h:
                ctypes.windll.kernel32.WaitForSingleObject(h, 20000)
                ctypes.windll.kernel32.CloseHandle(h)
        except (ValueError, IndexError, AttributeError, OSError):
            pass
    if frozen():
        old = Path(sys.executable).with_name("Jarvis.old.exe")
        for _ in range(10):
            try:
                old.unlink(missing_ok=True)
                break
            except OSError:
                time.sleep(0.5)
