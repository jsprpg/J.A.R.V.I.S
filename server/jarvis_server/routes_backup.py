"""Routes des sauvegardes : réservées au panel (session administrateur), jamais à un jeton d'API.
Les archives contiennent tous les secrets de Jarvis (mot de passe chiffré, jetons, comptes connectés)."""
from __future__ import annotations

import asyncio
import secrets
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import auth, backup, updater
from .config import DATA_DIR
from .db import db

router = APIRouter()


def panel_only(request: Request) -> str:
    who = auth.require_auth(request)
    if who != "panel":
        raise HTTPException(403, "Réservé au panel (connexion administrateur) : les sauvegardes contiennent vos secrets.")
    return who


Panel = Depends(panel_only)


class BackupIn(BaseModel):
    projects: bool | None = None
    files: bool | None = None


def _err(e: backup.BackupError) -> HTTPException:
    return HTTPException(400, str(e))


@router.get("/api/backups")
async def backups_status(who: str = Panel):
    return await asyncio.to_thread(backup.status)


@router.put("/api/backups/settings")
async def backups_settings(patch: dict[str, Any], who: str = Panel):
    try:
        s = backup.save_settings(patch)
    except backup.BackupError as e:
        raise _err(e)
    db.log("config", "Réglages des sauvegardes modifiés")
    return s


@router.post("/api/backups")
async def backups_create(body: BackupIn, who: str = Panel):
    try:
        return await asyncio.to_thread(backup.create, "manuelle", body.projects, body.files)
    except backup.BackupError as e:
        raise HTTPException(409, str(e))


# routes fixes déclarées avant celles qui prennent un nom de sauvegarde
@router.delete("/api/backups/pending")
async def backups_cancel_restore(who: str = Panel):
    return {"ok": await asyncio.to_thread(backup.cancel_restore)}


@router.post("/api/backups/upload-restore")
async def backups_upload_restore(file: UploadFile = File(...), who: str = Panel):
    tmp = DATA_DIR / f".restore-upload-{secrets.token_hex(6)}.zip"
    try:
        with open(tmp, "wb") as out:
            while chunk := await file.read(1024 * 1024):
                out.write(chunk)
        return await asyncio.to_thread(backup.prepare_restore, tmp, f"fichier envoyé « {(file.filename or '')[:80]} »")
    except backup.BackupError as e:
        raise _err(e)
    finally:
        tmp.unlink(missing_ok=True)


@router.post("/api/backups/restart")
async def backups_restart(who: str = Panel):
    """Redémarre Jarvis (même mécanisme que les mises à jour) : la restauration en attente est alors appliquée."""
    db.log("backup", "Redémarrage demandé depuis le panel")
    asyncio.get_running_loop().call_later(1.0, updater._relaunch_and_exit)
    return {"ok": True}


@router.get("/api/backups/{name}/download")
async def backups_download(name: str, who: str = Panel):
    try:
        path: Path = backup._path(name)
    except backup.BackupError as e:
        raise HTTPException(404, str(e))
    return FileResponse(path, filename=name, media_type="application/zip")


@router.post("/api/backups/{name}/restore")
async def backups_restore(name: str, who: str = Panel):
    try:
        path = backup._path(name)
        return await asyncio.to_thread(backup.prepare_restore, path, f"sauvegarde {name}")
    except backup.BackupError as e:
        raise _err(e)


@router.delete("/api/backups/{name}")
async def backups_delete(name: str, who: str = Panel):
    try:
        await asyncio.to_thread(backup.delete, name)
    except backup.BackupError as e:
        raise HTTPException(404, str(e))
    return {"ok": True}
