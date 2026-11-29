"""Mises à jour de Jarvis depuis le panel.

Source : le dépôt git (GitHub) d'où Jarvis a été installé. Selon l'installation, la mise à jour est faite :
  - « systemd »  (serveur Linux) : le panel dépose une demande dans DATA_DIR/update/request ; un service root
                  dédié (jarvis-update.path → install.sh --update) met à jour puis redémarre Jarvis. Le service web,
                  sans droits, ne peut donc jamais s'élever en root : il ne fait que demander.
  - « wrapper »  (Linux sans systemd) : même demande, puis Jarvis s'arrête ; la boucle de lancement (root) met à
                  jour et relance.
  - « git »      (Windows, installation depuis un clone) : git pull --ff-only, dépendances, redémarrage.
  - « zip »      (Windows, installation par archive) : nouvelle archive de la branche, dossier server remplacé.
Le logiciel PC (Jarvis.exe) est récupéré depuis la dernière « release » GitHub (empreinte SHA-256 vérifiée).
"""
from __future__ import annotations

import asyncio
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any

from . import __version__
from .config import BASE_DIR, DATA_DIR, config
from .db import db

ROOT = BASE_DIR.parent.parent                      # dossier contenant server/ (et .git, install.sh…)
UPD_DIR = DATA_DIR / "update"
DOWNLOADS_DIR = DATA_DIR / "downloads"
UA = "Jarvis-Updater/1.0"
CHECK_TTL = 1800
EXIT_RESTART = 3                                   # code de sortie « redémarre-moi » pour les superviseurs

_task: asyncio.Task | None = None


# ----- petites aides -------------------------------------------------------------------------------
def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _git(*args: str, timeout: int = 60) -> str:
    # safe.directory : sur un serveur Linux le code appartient à root et Jarvis tourne sous l'utilisateur
    # « jarvis » ; sans cette option, git refuse de lire le dépôt (« dubious ownership »).
    r = subprocess.run(["git", "-c", f"safe.directory={ROOT.as_posix()}", "-C", str(ROOT), *args],
                       capture_output=True, text=True, timeout=timeout,
                       encoding="utf-8", errors="replace",
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout or "git a échoué").strip().splitlines()[-1][:300])
    return r.stdout.strip()


def _http_json(url: str, timeout: int = 15) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:      # noqa: S310 — https GitHub
        return json.loads(r.read(5_000_000))


def _download(url: str, dest: Path, timeout: int = 60) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/octet-stream"})
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(req, timeout=timeout) as r, open(tmp, "wb") as f:   # noqa: S310
        shutil.copyfileobj(r, f, 1 << 20)
    tmp.replace(dest)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _clean_url(url: str) -> str:
    """Retire un éventuel identifiant (https://user:token@…) avant affichage."""
    return re.sub(r"(https?://)[^/@\s]+@", r"\1", url or "")


# ----- état local --------------------------------------------------------------------------------------
def mode() -> str:
    forced = os.environ.get("JARVIS_UPDATER", "")
    if forced in ("systemd", "wrapper"):
        return forced
    writable = os.access(ROOT, os.W_OK) and os.access(ROOT / "server", os.W_OK)
    if (ROOT / ".git").exists() and shutil.which("git") and writable:
        return "git"
    if writable and _repo()[1]:
        return "zip"
    return "manual"


MODE_LABELS = {
    "systemd": "serveur Linux : service de mise à jour systemd (root), puis redémarrage automatique",
    "wrapper": "serveur Linux sans systemd : mise à jour par la boucle de lancement",
    "git": "dépôt git local : git pull, dépendances, redémarrage",
    "zip": "installation par archive : téléchargement de la branche, dépendances, redémarrage",
    "manual": "mise à jour automatique impossible (dossier en lecture seule) : relancez l'installateur",
}


def _repo() -> tuple[str, str, str]:
    """(adresse affichable, « propriétaire/dépôt » GitHub ou "", branche)."""
    url, branch = "", ""
    if (ROOT / ".git").exists() and shutil.which("git"):
        try:
            url = _git("remote", "get-url", "origin", timeout=10)
            branch = _git("rev-parse", "--abbrev-ref", "HEAD", timeout=10)
        except (RuntimeError, OSError, subprocess.TimeoutExpired):
            pass
    cfg = config.data.get("updates", {})
    url = url or cfg.get("repo", "")
    branch = branch if branch and branch != "HEAD" else cfg.get("branch", "main")
    m = re.search(r"github\.com[:/]([\w.-]+)/([\w.-]+?)(?:\.git)?/?$", url or "")
    return _clean_url(url), (f"{m.group(1)}/{m.group(2)}" if m else ""), branch


def local() -> dict:
    out: dict[str, Any] = {"version": __version__, "commit": "", "date": "", "subject": "", "dirty": False}
    if (ROOT / ".git").exists() and shutil.which("git"):
        try:
            sha, date, subject = _git("log", "-1", "--format=%H%x1f%cI%x1f%s", timeout=10).split("\x1f", 2)
            out.update(commit=sha, date=date, subject=subject)
            out["dirty"] = bool(_git("status", "--porcelain", "--untracked-files=no", timeout=15))
        except (RuntimeError, OSError, subprocess.TimeoutExpired, ValueError):
            pass
    elif (ROOT / "COMMIT").exists():
        out["commit"] = (ROOT / "COMMIT").read_text(encoding="utf-8").strip()[:40]
    return out


def client_local() -> dict:
    """Jarvis.exe proposé au téléchargement par ce serveur (data/downloads)."""
    exe, meta = DOWNLOADS_DIR / "Jarvis.exe", DOWNLOADS_DIR / "Jarvis.exe.json"
    if not exe.exists():
        return {"available": False}
    info: dict[str, Any] = {"available": True, "size": exe.stat().st_size,
                            "date": datetime.fromtimestamp(exe.stat().st_mtime).isoformat(timespec="seconds")}
    if meta.exists():
        try:
            info.update(json.loads(meta.read_text(encoding="utf-8-sig")))
        except ValueError:
            pass
    return info


# ----- statut (partagé avec install.sh --update) ----------------------------------------------------------
def status() -> dict:
    st: dict[str, Any] = {"state": "idle"}
    f = UPD_DIR / "status.json"
    if f.exists():
        try:
            st.update(json.loads(f.read_text(encoding="utf-8")))
        except ValueError:
            pass
    log = UPD_DIR / "update.log"
    if log.exists():
        text = re.sub(r"\x1b\[[0-9;]*m", "", log.read_text(encoding="utf-8", errors="replace"))  # couleurs du terminal
        st["log"] = text.splitlines()[-40:]
    if (UPD_DIR / "request").exists() and st.get("state") not in ("running",):
        st["state"], st["step"] = "queued", "demande transmise au service de mise à jour"
    return st


def _set(state: str, step: str = "", **extra: Any) -> None:
    UPD_DIR.mkdir(parents=True, exist_ok=True)
    cur = {k: v for k, v in status().items() if k not in ("log",)}
    cur.update(state=state, step=step, updated=_now(), **extra)
    (UPD_DIR / "status.json").write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8")


def _log(line: str) -> None:
    UPD_DIR.mkdir(parents=True, exist_ok=True)
    with open(UPD_DIR / "update.log", "a", encoding="utf-8") as f:
        f.write(f"[{datetime.now().strftime('%H:%M:%S')}] {line}\n")


def on_boot() -> None:
    """Au démarrage : une mise à jour qui attendait le redémarrage est terminée."""
    st = status()
    if st.get("state") in ("restarting", "running", "queued") and not (UPD_DIR / "request").exists():
        now = local()
        ok = not st.get("to_commit") or now.get("commit", "").startswith(st["to_commit"][:7]) \
            or st.get("state") == "restarting"
        _set("done" if ok else "error", "Jarvis a redémarré" if ok else "redémarré sans la nouvelle version",
             finished=_now(), commit=now.get("commit", ""))
        db.log("update", f"Jarvis {__version__} ({now.get('commit', '')[:7]}) a redémarré après mise à jour")


# ----- vérification --------------------------------------------------------------------------------------
def _check_sync() -> dict:
    url, gh, branch = _repo()
    me = local()
    res: dict[str, Any] = {"checked": _now(), "repo": url, "branch": branch, "github": gh,
                           "local": me, "available": False, "commits": [], "behind": 0}
    if gh:
        head = _http_json(f"https://api.github.com/repos/{gh}/commits/{branch}")
        res["remote"] = {"commit": head["sha"], "date": head["commit"]["committer"]["date"],
                         "subject": head["commit"]["message"].splitlines()[0][:200]}
        if not me["commit"]:
            res["available"] = True
            res["note"] = "Version installée inconnue (installation par archive) : la mise à jour réinstalle la branche."
        elif me["commit"] != head["sha"]:
            try:
                cmp_ = _http_json(f"https://api.github.com/repos/{gh}/compare/{me['commit']}...{head['sha']}")
            except urllib.error.HTTPError as e:
                if e.code != 404:
                    raise
                # commit local inconnu de GitHub : modifications pas encore publiées (git push)
                cmp_ = {"status": "behind", "ahead_by": 0, "commits": []}
            res["compare"] = cmp_.get("status")
            res["behind"] = int(cmp_.get("ahead_by") or 0)
            res["available"] = cmp_.get("status") in ("ahead", "diverged") and res["behind"] > 0
            if cmp_.get("status") == "behind":
                res["note"] = "Cette installation est plus récente que GitHub : modifications pas encore publiées (git push)."
            if cmp_.get("status") == "diverged":
                res["note"] = "Historique divergent : la mise à jour automatique (fast-forward) échouera."
            res["commits"] = [{"commit": c["sha"][:7], "date": c["commit"]["committer"]["date"],
                               "subject": c["commit"]["message"].splitlines()[0][:200],
                               "author": (c["commit"].get("author") or {}).get("name", "")}
                              for c in reversed(cmp_.get("commits") or [])][:50]
        # logiciel PC : dernière release GitHub
        try:
            rel = _http_json(f"https://api.github.com/repos/{gh}/releases/latest")
            assets = {a["name"]: a for a in rel.get("assets") or []}
            exe, meta = assets.get("Jarvis.exe"), assets.get("Jarvis.exe.json")
            info: dict[str, Any] = {"tag": rel.get("tag_name"), "name": rel.get("name"),
                                    "published": rel.get("published_at"), "has_exe": bool(exe)}
            if meta:
                with urllib.request.urlopen(urllib.request.Request(meta["browser_download_url"],   # noqa: S310
                                                                   headers={"User-Agent": UA}), timeout=15) as r:
                    info.update(json.loads(r.read(100_000)))
            if exe:
                info["size"] = exe.get("size")
                info["url"] = exe.get("browser_download_url")
                info["json_url"] = meta.get("browser_download_url") if meta else ""
            here = client_local()
            info["update"] = bool(exe and meta and info.get("sha256") and info.get("sha256") != here.get("sha256"))
            res["client_release"] = info
        except urllib.error.HTTPError as e:
            res["client_release"] = {"has_exe": False, "note": "aucune release publiée" if e.code == 404 else str(e)}
    elif (ROOT / ".git").exists() and url:
        out = _git("ls-remote", "origin", branch, timeout=30)
        sha = out.split()[0] if out else ""
        res["remote"] = {"commit": sha}
        res["available"] = bool(sha) and sha != me["commit"]
        if res["available"]:
            res["note"] = "Nouvelle version disponible (détail des changements visible seulement pour GitHub)."
    else:
        res["error"] = "Aucune source de mise à jour : installation hors git et sans dépôt GitHub configuré."
    UPD_DIR.mkdir(parents=True, exist_ok=True)
    (UPD_DIR / "check.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return res


async def check(force: bool = False) -> dict:
    f = UPD_DIR / "check.json"
    if not force and f.exists():
        try:
            res = json.loads(f.read_text(encoding="utf-8"))
            age = time.time() - datetime.fromisoformat(res["checked"]).timestamp()
            if age < CHECK_TTL and res.get("local", {}).get("commit") == local().get("commit"):
                res["cached"] = True
                return res
        except (ValueError, KeyError):
            pass
    try:
        return await asyncio.to_thread(_check_sync)
    except urllib.error.HTTPError as e:
        msg = "limite de requêtes GitHub atteinte, réessayez dans une heure" if e.code in (403, 429) else str(e)
        return {"checked": _now(), "error": f"Vérification impossible : {msg}", "local": local()}
    except (urllib.error.URLError, OSError, RuntimeError, subprocess.TimeoutExpired) as e:
        return {"checked": _now(), "error": f"Vérification impossible : {getattr(e, 'reason', e)}", "local": local()}


def info() -> dict:
    url, gh, branch = _repo()
    last = None
    f = UPD_DIR / "check.json"
    if f.exists():
        try:
            last = json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            pass
    m = mode()
    return {"local": local(), "repo": url, "github": gh, "branch": branch, "mode": m,
            "mode_label": MODE_LABELS[m], "status": status(), "last_check": last, "client": client_local(),
            "supervised": os.environ.get("JARVIS_SUPERVISED") == "1" or m in ("systemd", "wrapper")}


# ----- installation -------------------------------------------------------------------------------------
def _pip(requirements: Path) -> None:
    if not requirements.exists():
        return
    r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check", "-r",
                        str(requirements)], capture_output=True, text=True, timeout=1800, encoding="utf-8",
                       errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode != 0:
        raise RuntimeError("pip : " + (r.stderr or r.stdout).strip().splitlines()[-1][:300])


def update_client(rel: dict) -> bool:
    """Télécharge Jarvis.exe depuis la release GitHub (empreinte vérifiée) dans data/downloads."""
    if not rel.get("update") or not rel.get("url") or not rel.get("sha256"):
        return False
    DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)
    tmp = DOWNLOADS_DIR / "Jarvis.exe.new"
    _log(f"Téléchargement du logiciel PC {rel.get('version', '')} ({(rel.get('size') or 0) / 1e6:.0f} Mo)…")
    _download(rel["url"], tmp, timeout=120)
    got = _sha256(tmp)
    if got != rel["sha256"]:
        tmp.unlink(missing_ok=True)
        raise RuntimeError("empreinte SHA-256 du logiciel PC incorrecte : téléchargement rejeté")
    tmp.replace(DOWNLOADS_DIR / "Jarvis.exe")
    meta = {k: rel.get(k) for k in ("version", "commit", "built", "sha256", "size") if rel.get(k) is not None}
    (DOWNLOADS_DIR / "Jarvis.exe.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    _log("Logiciel PC mis à jour (empreinte vérifiée).")
    return True


def _update_git(branch: str) -> str:
    if _git("status", "--porcelain", "--untracked-files=no", timeout=30):
        raise RuntimeError("des fichiers ont été modifiés localement : mise à jour annulée pour ne rien écraser "
                           "(enregistrez-les ou annulez-les avec git, puis réessayez)")
    before = _git("rev-parse", "HEAD")
    _log(f"git fetch origin {branch}…")
    _git("fetch", "-q", "origin", branch, timeout=300)
    _log("git merge --ff-only…")
    _git("merge", "--ff-only", "-q", f"origin/{branch}", timeout=120)
    after = _git("rev-parse", "HEAD")
    _log(f"Code : {before[:7]} → {after[:7]}")
    return after


def _update_zip(gh: str, branch: str) -> str:
    head = _http_json(f"https://api.github.com/repos/{gh}/commits/{branch}")
    sha = head["sha"]
    _log(f"Téléchargement de l'archive {gh}@{branch} ({sha[:7]})…")
    req = urllib.request.Request(f"https://codeload.github.com/{gh}/zip/{sha}", headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=300) as r:               # noqa: S310
        data = r.read()
    tmp = Path(tempfile.mkdtemp(prefix="jarvis-upd-"))
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            z.extractall(tmp)
        src = next(p for p in tmp.iterdir() if p.is_dir())
        if not (src / "server" / "jarvis_server" / "main.py").exists():
            raise RuntimeError("archive inattendue : dossier server/ absent")
        old = ROOT / f"server.old-{datetime.now():%Y%m%d%H%M%S}"
        (ROOT / "server").rename(old)
        shutil.copytree(src / "server", ROOT / "server", ignore=shutil.ignore_patterns("data", "__pycache__"))
        for name in ("install.ps1", "install.sh"):
            if (src / name).exists():
                shutil.copy2(src / name, ROOT / name)
        (ROOT / "COMMIT").write_text(sha, encoding="utf-8")
        shutil.rmtree(old, ignore_errors=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    _log(f"Code remplacé par {sha[:7]}")
    return sha


def _relaunch_and_exit() -> None:
    """Redémarre le serveur : par le superviseur (code 3), sinon par un relanceur détaché qui attend notre fin."""
    if os.environ.get("JARVIS_SUPERVISED") == "1":
        os._exit(EXIT_RESTART)
    cmd = [sys.executable, "-m", "jarvis_server", *sys.argv[1:]]
    code = ("import os,sys,time,subprocess\n"
            "pid=int(sys.argv[1]); end=time.time()+60\n"
            "def alive(p):\n"
            "    if os.name=='nt':\n"
            "        import ctypes; h=ctypes.windll.kernel32.OpenProcess(0x100000,False,p)\n"
            "        if not h: return False\n"
            "        r=ctypes.windll.kernel32.WaitForSingleObject(h,0); ctypes.windll.kernel32.CloseHandle(h)\n"
            "        return r==258\n"
            "    try: os.kill(p,0); return True\n"
            "    except OSError: return False\n"
            "while alive(pid) and time.time()<end: time.sleep(0.3)\n"
            "time.sleep(1)\n"
            "flags=0x00000008|0x00000200|0x08000000 if os.name=='nt' else 0\n"
            "subprocess.Popen(sys.argv[2:],cwd=os.getcwd(),creationflags=flags,start_new_session=(os.name!='nt'),"
            "stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)\n")
    flags = (0x00000008 | 0x00000200 | 0x08000000) if os.name == "nt" else 0
    subprocess.Popen([sys.executable, "-c", code, str(os.getpid()), *cmd], cwd=os.getcwd(), creationflags=flags,
                     start_new_session=os.name != "nt", stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL)
    os._exit(0)


async def _run(res: dict) -> None:
    m = mode()
    url, gh, branch = _repo()
    try:
        (UPD_DIR / "update.log").write_text("", encoding="utf-8")
        _set("running", "préparation", started=_now(), from_commit=local().get("commit", ""),
             to_commit=(res.get("remote") or {}).get("commit", ""), error="")
        _log(f"Mise à jour demandée depuis le panel (mode {m}, {url or gh} @ {branch})")
        rel = res.get("client_release") or {}
        if rel.get("update"):
            _set("running", "logiciel PC")
            await asyncio.to_thread(update_client, rel)
        if not res.get("available"):
            _set("done", "logiciel PC à jour" if rel.get("update") else "rien à mettre à jour", finished=_now())
            return
        if m in ("systemd", "wrapper"):
            (UPD_DIR / "request").write_text(_now(), encoding="utf-8")
            _set("queued", "demande transmise au service de mise à jour")
            _log("Demande transmise : le service de mise à jour (root) prend le relais.")
            if m == "wrapper":
                await asyncio.sleep(1.5)
                os._exit(EXIT_RESTART)
            return
        if m == "manual":
            raise RuntimeError(MODE_LABELS["manual"])
        _set("running", "téléchargement du code")
        if m == "git":
            await asyncio.to_thread(_update_git, branch)
        else:
            await asyncio.to_thread(_update_zip, gh, branch)
        _set("running", "dépendances Python")
        _log("Installation des dépendances (pip)…")
        await asyncio.to_thread(_pip, ROOT / "server" / "requirements.txt")
        _set("restarting", "redémarrage de Jarvis")
        _log("Redémarrage de Jarvis…")
        db.log("update", "Mise à jour installée, redémarrage")
        await asyncio.sleep(1.5)                       # laisse le panel lire l'état
        _relaunch_and_exit()
    except Exception as e:
        _log(f"ERREUR : {e}")
        _set("error", "échec", error=str(e), finished=_now())
        db.log("update", f"Mise à jour échouée : {e}", "error")


async def start() -> dict:
    global _task
    if _task and not _task.done():
        return status()
    res = await check(force=True)
    if res.get("error"):
        raise RuntimeError(res["error"])
    if not res.get("available") and not (res.get("client_release") or {}).get("update"):
        raise RuntimeError("Jarvis est déjà à jour.")
    _set("running", "démarrage")
    _task = asyncio.create_task(_run(res))
    return status()
