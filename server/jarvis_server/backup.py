"""Sauvegardes des données de Jarvis (data/backups) : archive zip, rotation, sauvegarde quotidienne, restauration.

Contenu : configuration (avec ses secrets), base SQLite (copiée par l'API de sauvegarde de sqlite3 : cohérente même
en cours d'utilisation), mémoires, validations, minuteurs, tâches, état des objectifs ; en option les projets
(code et 3D) et les fichiers lus. Exclus : caches régénérables (Blender installé, modèles Whisper, voix), dépendances
des projets (node_modules, environnements Python…), fichiers temporaires, et les sauvegardes elles-mêmes.

Restauration : l'archive est vérifiée (chemins sûrs uniquement) puis extraite dans data/.restore ; une sauvegarde de
sécurité de l'état actuel est faite d'abord. Elle est appliquée au redémarrage suivant (voir restore.py).
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
import sqlite3
import stat
import tempfile
import threading
import zipfile
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Any, Callable

from . import __version__
from .config import DATA_DIR, config
from .db import db
from .restore import EXCLUDED_TOP, MANIFEST, RESULT, STAGING, pending, safe_relpath

BACKUP_DIR = DATA_DIR / "backups"
FORMAT = 1
DEFAULTS: dict[str, Any] = {
    "enabled": True,              # sauvegarde automatique quotidienne
    "hour": 3,
    "minute": 30,
    "keep": 7,                    # sauvegardes automatiques gardées (les plus récentes)
    "projects": True,             # projets de code (data/code) et de 3D (data/studio3d)
    "files": False,               # fichiers lus (data/files) : souvent volumineux
    "last_auto": "",
}
KINDS = {"auto": "automatique", "manuelle": "manuelle", "securite": "avant restauration"}
KEEP_SAFETY = 3                   # sauvegardes « avant restauration » gardées
NAME_RE = re.compile(r"^jarvis-(\d{8})-(\d{6})(?:-(\d+))?-(auto|manuelle|securite)\.zip$")

# dossiers régénérables ignorés partout (dépendances et caches des projets)
SKIP_DIRS = {"node_modules", "__pycache__", ".venv", "venv", ".cache", ".pytest_cache", ".mypy_cache", ".gradle"}
# sous-dossiers régénérables : graphes de code, captures du bac à sable, réglages internes de Blender
SKIP_PATHS = {"code/.graphs", "code/.photos", "studio3d/blender-user"}
PROJECT_ROOTS = {"code", "studio3d"}
KEEP_ALWAYS = {"code/.goals"}     # état des objectifs : sauvegardé même sans les projets
STORED_EXT = {".zip", ".gz", ".7z", ".jpg", ".jpeg", ".png", ".webp", ".gif", ".mp4", ".mkv", ".webm", ".mov",
              ".mp3", ".m4a", ".ogg", ".opus", ".flac", ".pdf", ".docx", ".xlsx", ".pptx", ".apk"}
MAX_ENTRIES = 500_000

_lock = threading.Lock()


class BackupError(Exception):
    pass


# ----- réglages ----------------------------------------------------------------------------------------------
def settings() -> dict[str, Any]:
    return {**DEFAULTS, **(config.get("backups") or {})}


def save_settings(patch: dict[str, Any]) -> dict[str, Any]:
    s = settings()
    if "enabled" in patch:
        s["enabled"] = bool(patch["enabled"])
    for key, lo, hi in (("hour", 0, 23), ("minute", 0, 59), ("keep", 1, 365)):
        if key in patch:
            try:
                s[key] = max(lo, min(hi, int(patch[key])))
            except (TypeError, ValueError):
                raise BackupError(f"Valeur invalide pour « {key} ».")
    for key in ("projects", "files"):
        if key in patch:
            s[key] = bool(patch[key])
    config.set("backups", s)
    return s


# ----- liste ---------------------------------------------------------------------------------------------------
def _path(name: str) -> Path:
    if not NAME_RE.match(name or ""):
        raise BackupError("Nom de sauvegarde invalide.")
    path = BACKUP_DIR / name
    if not path.is_file():
        raise BackupError("Sauvegarde introuvable.")
    return path


def _describe(path: Path) -> dict[str, Any]:
    m = NAME_RE.match(path.name)
    d, t, kind = m.group(1), m.group(2), m.group(4)
    out: dict[str, Any] = {"name": path.name, "kind": kind, "kind_label": KINDS[kind], "size": path.stat().st_size,
                           "order": [d + t, int(m.group(3) or 1)],
                           "created": f"{d[:4]}-{d[4:6]}-{d[6:]}T{t[:2]}:{t[2:4]}:{t[4:]}"}
    try:
        with zipfile.ZipFile(path) as z:
            man = json.loads(z.read(MANIFEST))
        out.update(version=man.get("version", ""), projects=bool(man.get("projects")),
                   files=bool(man.get("files")), entries=man.get("entries", 0))
    except (OSError, KeyError, ValueError, zipfile.BadZipFile):
        out["damaged"] = True
    return out


def list_backups() -> list[dict[str, Any]]:
    if not BACKUP_DIR.is_dir():
        return []
    items = [_describe(p) for p in BACKUP_DIR.iterdir() if p.is_file() and NAME_RE.match(p.name)]
    return sorted(items, key=lambda x: x["order"], reverse=True)


def delete(name: str) -> None:
    _path(name).unlink()
    db.log("backup", f"Sauvegarde supprimée : {name}")


def _rotate() -> list[str]:
    removed = []
    for kind, keep in (("auto", int(settings().get("keep", 7))), ("securite", KEEP_SAFETY)):
        same = [b for b in list_backups() if b["kind"] == kind]
        for old in same[max(1, keep):]:
            try:
                (BACKUP_DIR / old["name"]).unlink()
                removed.append(old["name"])
            except OSError:
                pass
    return removed


# ----- création ------------------------------------------------------------------------------------------------
def _included(rel: PurePosixPath, projects: bool, files: bool) -> bool:
    top, posix = rel.parts[0], rel.as_posix()
    if any(posix == p or posix.startswith(p + "/") for p in SKIP_PATHS):
        return False
    if any(part in SKIP_DIRS for part in rel.parts[:-1]):
        return False
    if top in PROJECT_ROOTS and not projects:
        return any(posix.startswith(k + "/") for k in KEEP_ALWAYS)
    if top == "files" and not files:
        return False
    return not posix.endswith(".log")          # journaux (jarvis.log, blender.log) : volumineux, inutiles à restaurer


def _walk(root: Path):
    """Fichiers du dossier des données, sans suivre les liens symboliques ni entrer dans les dossiers exclus."""
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        here = Path(dirpath)
        if here == root:
            dirnames[:] = [d for d in dirnames if d not in EXCLUDED_TOP and not d.startswith(".restore")]
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not (here / d).is_symlink()]
        for f in filenames:
            p = here / f
            if not p.is_symlink():
                yield p


def _sqlite_copy(src: Path, dst: Path) -> None:
    """Copie cohérente d'une base SQLite ouverte (API de sauvegarde : jamais un fichier à moitié écrit)."""
    s = sqlite3.connect(str(src), timeout=30)
    d = sqlite3.connect(str(dst))
    try:
        with d:
            s.backup(d)
    finally:
        d.close()
        s.close()


def create(kind: str = "manuelle", projects: bool | None = None, files: bool | None = None) -> dict[str, Any]:
    """Crée une archive dans data/backups et applique la rotation. Bloquant : appeler via asyncio.to_thread."""
    if kind not in KINDS:
        raise BackupError("Type de sauvegarde inconnu.")
    s = settings()
    projects = s["projects"] if projects is None else bool(projects)
    files = s["files"] if files is None else bool(files)
    root = DATA_DIR.resolve()
    if not _lock.acquire(timeout=1):
        raise BackupError("Une sauvegarde est déjà en cours.")
    try:
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(BACKUP_DIR, 0o700)            # les archives contiennent des secrets
        except OSError:
            pass
        for old in BACKUP_DIR.glob("*.part"):      # restes d'une sauvegarde interrompue
            old.unlink(missing_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        # plusieurs sauvegardes dans la même seconde : numéro croissant (l'ordre sert à la rotation)
        same = [NAME_RE.match(p.name) for p in BACKUP_DIR.glob(f"jarvis-{stamp}-*.zip")]
        n = max([int(m.group(3) or 1) for m in same if m] or [0]) + 1
        name = f"jarvis-{stamp}-{kind}.zip" if n == 1 else f"jarvis-{stamp}-{n}-{kind}.zip"
        final = BACKUP_DIR / name
        part = final.with_suffix(".zip.part")
        count, total, skipped = 0, 0, 0
        with tempfile.TemporaryDirectory(prefix="jarvis-backup-") as tmp:
            try:
                with zipfile.ZipFile(part, "w", zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as z:
                    for path in _walk(root):
                        rel = safe_relpath(path.relative_to(root).as_posix())
                        if rel is None or not _included(rel, projects, files):
                            skipped += 1
                            continue
                        arc = rel.as_posix()
                        try:
                            if len(rel.parts) == 1 and path.suffix in (".db", ".sqlite", ".sqlite3"):
                                copy = Path(tmp) / path.name
                                _sqlite_copy(path, copy)
                                z.write(copy, arc)
                                total += copy.stat().st_size
                            else:
                                comp = zipfile.ZIP_STORED if path.suffix.lower() in STORED_EXT else zipfile.ZIP_DEFLATED
                                z.write(path, arc, compress_type=comp)
                                total += path.stat().st_size
                            count += 1
                        except (OSError, sqlite3.Error) as e:
                            if arc == "config.json" or path.suffix == ".db":
                                raise BackupError(f"{arc} illisible : {e}")
                            skipped += 1             # fichier disparu ou verrouillé pendant la sauvegarde
                    man = {"format": FORMAT, "app": "jarvis", "version": __version__, "kind": kind,
                           "created": datetime.now().isoformat(timespec="seconds"), "projects": projects,
                           "files": files, "entries": count, "size": total}
                    z.writestr(MANIFEST, json.dumps(man, indent=2, ensure_ascii=False))
                os.replace(part, final)
            except BaseException:
                part.unlink(missing_ok=True)
                raise
        try:
            os.chmod(final, 0o600)
        except OSError:
            pass
        removed = _rotate()
    finally:
        _lock.release()
    info = _describe(final)
    info["removed"] = removed
    db.log("backup", f"Sauvegarde {KINDS[kind]} créée : {name} ({count} fichiers, {info['size'] // 1024} Ko)"
           + (f" ; anciennes supprimées : {', '.join(removed)}" if removed else ""))
    return info


# ----- restauration --------------------------------------------------------------------------------------------
def _check_archive(z: zipfile.ZipFile) -> tuple[dict[str, Any], list[tuple[zipfile.ZipInfo, PurePosixPath]]]:
    """Vérifie l'archive avant toute écriture : fiche Jarvis, chemins sûrs, pas de lien, taille raisonnable."""
    try:
        man = json.loads(z.read(MANIFEST))
    except KeyError:
        raise BackupError("Ce fichier n'est pas une sauvegarde de Jarvis (fiche jarvis-backup.json absente).")
    except ValueError:
        raise BackupError("Fiche de sauvegarde illisible.")
    try:
        fmt = int(man.get("format", 0))
    except (AttributeError, TypeError, ValueError):
        fmt = -1
    if not isinstance(man, dict) or man.get("app") != "jarvis" or not 1 <= fmt <= FORMAT:
        raise BackupError("Format de sauvegarde inconnu (sauvegarde d'une version plus récente de Jarvis ?).")
    entries = z.infolist()
    if len(entries) > MAX_ENTRIES:
        raise BackupError("Archive refusée : trop de fichiers.")
    out, seen = [], set()
    for info in entries:
        if info.filename == MANIFEST or info.is_dir():
            continue
        mode = (info.external_attr >> 16) & 0o170000
        if mode and mode != stat.S_IFREG:
            raise BackupError(f"Archive refusée : élément spécial (lien symbolique ?) « {info.filename[:120]} ».")
        rel = safe_relpath(info.filename)
        if rel is None:
            raise BackupError(f"Archive refusée : chemin dangereux ou non autorisé « {info.filename[:120]} ».")
        key = rel.as_posix()
        if key in seen:
            raise BackupError(f"Archive refusée : fichier en double « {info.filename[:120]} ».")
        seen.add(key)
        out.append((info, rel))
    if not any(rel.as_posix() == "config.json" for _, rel in out):
        raise BackupError("Sauvegarde incomplète : config.json absent.")
    return man, out


def _db_ok(path: Path) -> bool:
    try:
        c = sqlite3.connect(str(path))
    except sqlite3.Error:
        return False
    try:
        return c.execute("PRAGMA quick_check").fetchone()[0] == "ok"
    except sqlite3.Error:
        return False
    finally:
        c.close()


def stage(archive: Path, source: str, make_safety: Callable[[], str] | None = None,
          data_dir: Path | None = None) -> dict[str, Any]:
    """Vérifie l'archive puis l'extrait dans data/.restore, appliquée au prochain démarrage. Rien n'est écrit hors
    d'un dossier temporaire du dossier des données tant que tout n'est pas vérifié. `make_safety` (sauvegarde de
    sécurité) est appelée juste avant de valider la préparation et renvoie le nom de l'archive créée."""
    root = Path(data_dir or DATA_DIR).resolve()
    try:
        z = zipfile.ZipFile(archive)
    except (OSError, zipfile.BadZipFile):
        raise BackupError("Archive zip illisible.")
    with z:
        man, entries = _check_archive(z)
        need = sum(zi.file_size for zi, _ in entries)
        if shutil.disk_usage(root).free < need + 100 * 1024 * 1024:
            raise BackupError("Espace disque insuffisant pour restaurer cette sauvegarde.")
        for old in root.glob(".restore-tmp-*"):          # restes d'une préparation interrompue
            shutil.rmtree(old, ignore_errors=True)
        tmp = Path(tempfile.mkdtemp(prefix=".restore-tmp-", dir=root))
        try:
            base = (tmp / "data").resolve()
            base.mkdir()
            for zi, rel in entries:
                target = (base / rel).resolve()
                if not target.is_relative_to(base):          # double vérification après résolution
                    raise BackupError(f"Archive refusée : chemin hors du dossier « {zi.filename[:120]} ».")
                target.parent.mkdir(parents=True, exist_ok=True)
                written = 0
                with z.open(zi) as src, open(target, "wb") as dst:
                    while chunk := src.read(1024 * 1024):
                        written += len(chunk)
                        if written > zi.file_size:            # taille annoncée dépassée : archive piégée
                            raise BackupError("Archive refusée : contenu plus gros qu'annoncé.")
                        dst.write(chunk)
            if (base / "jarvis.db").exists() and not _db_ok(base / "jarvis.db"):
                raise BackupError("La base de données de cette sauvegarde est endommagée.")
            safety = make_safety() if make_safety else ""
            info = {"source": source, "safety": safety, "staged": datetime.now().isoformat(timespec="seconds"),
                    "created": man.get("created", ""), "version": man.get("version", ""),
                    "entries": len(entries), "size": need}
            (tmp / "info.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
            final = root / STAGING
            if final.exists():
                shutil.rmtree(final)
            os.replace(tmp, final)                         # préparation complète, ou rien
        except BaseException:
            shutil.rmtree(tmp, ignore_errors=True)
            raise
    return info


def prepare_restore(archive: Path, source: str) -> dict[str, Any]:
    """Prépare la restauration, avec une sauvegarde de sécurité de l'état actuel juste avant. Bloquant."""
    try:
        info = stage(archive, source, make_safety=lambda: create("securite")["name"])
    except BaseException:
        db.log("backup", f"Restauration de {source} refusée", "warning")
        raise
    db.log("backup", f"Restauration de {source} prête : appliquée au prochain redémarrage "
                     f"(sauvegarde de sécurité : {info['safety']})")
    return info


def cancel_restore() -> bool:
    stage_dir = DATA_DIR / STAGING
    if not stage_dir.exists():
        return False
    shutil.rmtree(stage_dir, ignore_errors=True)
    db.log("backup", "Restauration en attente annulée")
    return True


def last_restore() -> dict[str, Any] | None:
    try:
        return json.loads((DATA_DIR / RESULT).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def status() -> dict[str, Any]:
    return {"settings": settings(), "backups": list_backups(), "pending": pending(DATA_DIR),
            "last_restore": last_restore(), "dir": str(BACKUP_DIR), "busy": _lock.locked()}


# ----- tâche de fond -----------------------------------------------------------------------------------------
def _report_restore() -> None:
    """Restauration appliquée au démarrage : notée une fois dans le journal."""
    res = last_restore()
    if not res or res.get("logged"):
        return
    if res.get("ok"):
        db.log("backup", f"Restauration de {res.get('source')} appliquée ({res.get('restored')} fichiers)")
    else:
        db.log("backup", f"Restauration de {res.get('source')} appliquée avec erreurs : "
                         + " ; ".join(res.get("errors", [])[:5]), "error")
    res["logged"] = True
    try:
        (DATA_DIR / RESULT).write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


async def loop() -> None:
    """Sauvegarde automatique quotidienne à l'heure réglée (rattrapée au démarrage si l'heure est passée)."""
    try:
        _report_restore()
    except Exception as e:
        db.log("backup", f"Compte rendu de restauration illisible : {e}", "warning")
    await asyncio.sleep(60)
    while True:
        try:
            s = settings()
            now = datetime.now()
            today = now.date().isoformat()
            due = now.hour * 60 + now.minute >= int(s["hour"]) * 60 + int(s["minute"])
            if s["enabled"] and due and s.get("last_auto") != today and not pending(DATA_DIR):
                config.set("backups", {**s, "last_auto": today})       # marqué avant : jamais deux fois par jour
                await asyncio.to_thread(create, "auto")
        except Exception as e:
            db.log("backup", f"Sauvegarde automatique impossible : {e}", "error")
        await asyncio.sleep(60)
