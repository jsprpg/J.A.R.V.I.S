"""Routes des unités : canal en direct, minuteurs, unité de code, unité 3D, page du Studio."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, HTMLResponse, Response
from pydantic import BaseModel

from . import __version__, agents, auth, codeunit, studio3d, timers
from .bus import bus
from .config import BASE_DIR, config
from .db import db

router = APIRouter()
Auth = Depends(auth.require_auth)
STUDIO_DIR = BASE_DIR / "web" / "studio"


# ----- canal en direct ----------------------------------------------------------------------------------------
@router.get("/api/live")
async def live(since: int = 0, topics: str = "", timeout: float = 25, who: str = Auth):
    wanted = [t.strip() for t in topics.split(",") if t.strip()]
    return await bus.wait(max(0, since), wanted, max(0.0, min(timeout, 30.0)))


# ----- minuteurs -----------------------------------------------------------------------------------------------
class TimerIn(BaseModel):
    duree: str | None = None
    heure: str | None = None
    date: str | None = None
    jours: list[str] | None = None
    libelle: str = ""
    message: str = ""
    consigne: str = ""


@router.get("/api/timers")
async def list_timers(history: bool = False, who: str = Auth):
    return {"timers": [timers.public(t) for t in timers.items(include_done=history)],
            "notify": timers.cfg().get("notify") or []}


@router.post("/api/timers")
async def new_timer(body: TimerIn, who: str = Auth):
    try:
        t = timers.create(duration=body.duree, at=body.heure, on=body.date, days=body.jours, label=body.libelle,
                          say=body.message, task=body.consigne, source="panel" if who == "panel" else "client")
    except timers.TimerError as e:
        raise HTTPException(400, str(e))
    return timers.public(t)


@router.delete("/api/timers/{tid}")
async def del_timer(tid: str, who: str = Auth):
    if not timers.cancel(tid):
        raise HTTPException(404, "Minuteur introuvable")
    return {"ok": True}


class SnoozeIn(BaseModel):
    minutes: float = 5


@router.post("/api/timers/{tid}/stop")
async def stop_timer(tid: str, who: str = Auth):
    return {"ok": bool(timers.stop_ring(tid))}


@router.post("/api/timers/{tid}/snooze")
async def snooze_timer(tid: str, body: SnoozeIn, who: str = Auth):
    if not timers.snooze(tid, max(1.0, min(body.minutes, 120.0))):
        raise HTTPException(404, "Minuteur introuvable")
    return {"ok": True}


class PauseIn(BaseModel):
    resume: bool = False


@router.post("/api/timers/{tid}/pause")
async def pause_timer(tid: str, body: PauseIn, who: str = Auth):
    t = timers.pause(tid, body.resume)
    if not t:
        raise HTTPException(404, "Minuteur introuvable")
    return timers.public(t)


# ----- unité de code ------------------------------------------------------------------------------------------
def _code(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except codeunit.CodeError as e:
        raise HTTPException(400, str(e))
    except OSError as e:
        raise HTTPException(500, f"Erreur disque : {e}")


class ProjectIn(BaseModel):
    name: str | None = None
    description: str | None = None
    exec: bool | None = None


class FileIn(BaseModel):
    path: str
    content: str = ""


class PathIn(BaseModel):
    path: str


class MoveIn(BaseModel):
    src: str
    dst: str


class RunIn(BaseModel):
    command: str


class AgentIn(BaseModel):
    message: str
    file: str = ""


@router.get("/api/code/projects")
async def code_projects(who: str = Auth):
    return {"projects": codeunit.projects(), "exec_timeout": int(codeunit.cfg().get("exec_timeout", 60)),
            "model": codeunit.cfg().get("model") or config.data["model"]}


@router.post("/api/code/projects")
async def code_create(body: ProjectIn, who: str = Auth):
    return _code(codeunit.create_project, body.name or "", body.description or "")


@router.put("/api/code/projects/{slug}")
async def code_update(slug: str, body: ProjectIn, who: str = Auth):
    return _code(codeunit.update_project, slug, name=body.name, description=body.description, exec=body.exec)


@router.delete("/api/code/projects/{slug}")
async def code_trash(slug: str, who: str = Auth):
    _code(codeunit.trash_project, slug)
    return {"ok": True}


@router.get("/api/code/{slug}/tree")
async def code_tree(slug: str, who: str = Auth):
    return {"project": _code(codeunit.project, slug), "tree": _code(codeunit.tree, slug),
            "busy": agents.busy("code:" + slug), "seq": bus.seq}


@router.get("/api/code/{slug}/file")
async def code_file(slug: str, path: str, who: str = Auth):
    text, rel = _code(codeunit.read, slug, path)
    return {"path": rel, "content": text}


@router.put("/api/code/{slug}/file")
async def code_save(slug: str, body: FileIn, who: str = Auth):
    return {"path": _code(codeunit.write, slug, body.path, body.content, by="user")}


@router.post("/api/code/{slug}/delete")
async def code_delete(slug: str, body: PathIn, who: str = Auth):
    return {"path": _code(codeunit.remove, slug, body.path, by="user")}


@router.post("/api/code/{slug}/move")
async def code_move(slug: str, body: MoveIn, who: str = Auth):
    return {"path": _code(codeunit.move, slug, body.src, body.dst, by="user")}


@router.post("/api/code/{slug}/mkdir")
async def code_mkdir(slug: str, body: PathIn, who: str = Auth):
    return {"path": _code(codeunit.mkdir, slug, body.path)}


@router.post("/api/code/{slug}/run")
async def code_run(slug: str, body: RunIn, who: str = Auth):
    import asyncio
    _code(codeunit.project, slug)
    p = codeunit.project(slug)
    if not p.get("exec"):
        raise HTTPException(400, "Exécution désactivée pour ce projet.")
    if slug in codeunit._runs:
        raise HTTPException(409, "Une commande tourne déjà dans ce projet.")

    async def go() -> None:
        try:
            await codeunit.run(slug, body.command, by="user")
        except codeunit.CodeError as e:
            bus.publish("code:" + slug, {"type": "run", "state": "end", "code": None, "note": str(e)})
    asyncio.get_running_loop().create_task(go())
    return {"ok": True}


@router.post("/api/code/{slug}/run/stop")
async def code_run_stop(slug: str, who: str = Auth):
    return {"ok": codeunit.stop_run(slug)}


@router.post("/api/code/{slug}/chat")
async def code_chat(slug: str, body: AgentIn, who: str = Auth):
    if not body.message.strip():
        raise HTTPException(400, "Message vide")
    _code(codeunit.project, slug)
    if not codeunit.start_agent(slug, body.message.strip(), body.file, source="code"):
        raise HTTPException(409, "L'IA de code travaille déjà sur ce projet.")
    return {"ok": True}


@router.post("/api/code/{slug}/chat/stop")
async def code_chat_stop(slug: str, who: str = Auth):
    return {"ok": agents.stop("code:" + slug)}


@router.get("/api/code/{slug}/history")
async def code_history(slug: str, who: str = Auth):
    return db.conversation(f"code-{slug}")[-80:]


@router.get("/api/code/{slug}/extras")
async def code_extras(slug: str, who: str = Auth):
    """État du mode objectif, de l'environnement Linux clos et du graphe du projet."""
    from . import codegraph, goalmode, sandbox
    _code(codeunit.project, slug)
    st = sandbox.status()
    return {"goal": goalmode.public(slug), "graph": codegraph.info(slug),
            "sandbox": {**{k: v for k, v in st.items() if k != "t"}, "container": sandbox.container_status(slug)}}


class GoalIn(BaseModel):
    goal: str = ""


class NoteIn(BaseModel):
    text: str


@router.post("/api/code/{slug}/goal")
async def goal_start(slug: str, body: GoalIn, who: str = Auth):
    from . import goalmode
    _code(codeunit.project, slug)
    try:
        return goalmode.start(slug, body.goal)
    except ValueError as e:
        raise HTTPException(409, str(e))


@router.post("/api/code/{slug}/goal/pause")
async def goal_pause(slug: str, who: str = Auth):
    from . import goalmode
    return goalmode.pause(slug)


@router.post("/api/code/{slug}/goal/stop")
async def goal_stop(slug: str, who: str = Auth):
    from . import goalmode
    return goalmode.pause(slug, final=True)


@router.post("/api/code/{slug}/goal/note")
async def goal_note(slug: str, body: NoteIn, who: str = Auth):
    from . import goalmode
    try:
        return goalmode.note(slug, body.text)
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.delete("/api/code/{slug}/goal")
async def goal_clear(slug: str, who: str = Auth):
    from . import goalmode
    goalmode.clear(slug)
    return {"ok": True}


class SandboxIn(BaseModel):
    action: str


@router.post("/api/code/{slug}/sandbox")
async def sandbox_action(slug: str, body: SandboxIn, who: str = Auth):
    import asyncio
    from . import sandbox
    p = _code(codeunit.project, slug)
    try:
        if body.action == "start":
            if not p.get("exec"):
                raise HTTPException(400, "Activez d'abord l'exécution pour ce projet.")
            text = await asyncio.to_thread(sandbox.start, slug, codeunit._base(slug))
        elif body.action == "stop":
            text = "Arrêté." if await asyncio.to_thread(sandbox.stop, slug) else "Déjà arrêté."
        elif body.action == "reset":
            await asyncio.to_thread(sandbox.reset, slug)
            text = "Environnement supprimé : il sera recréé à neuf au prochain lancement."
        else:
            raise HTTPException(400, "Action inconnue")
    except sandbox.SandboxError as e:
        raise HTTPException(400, str(e))
    return {"ok": True, "text": text, "container": sandbox.container_status(slug)}


@router.post("/api/code/sandbox/build")
async def sandbox_build(who: str = Auth):
    import asyncio
    from . import sandbox
    st = sandbox.status(force=True)
    if not st["docker"]:
        raise HTTPException(400, st["error"] or "Docker indisponible.")
    asyncio.get_running_loop().create_task(sandbox.build_image())
    return {"ok": True}


@router.get("/api/code/{slug}/photos/{name}")
async def code_photo(slug: str, name: str, who: str = Auth):
    from . import sandbox
    try:
        p = sandbox.photo_path(slug, name)
    except sandbox.SandboxError as e:
        raise HTTPException(404, str(e))
    return FileResponse(p, media_type="image/png", headers={"X-Content-Type-Options": "nosniff"})


@router.post("/api/code/{slug}/graph")
async def code_graph_build(slug: str, who: str = Auth):
    from . import codegraph
    _code(codeunit.project, slug)
    try:
        return await codegraph.ensure(slug, codeunit._base(slug), force=True)
    except codegraph.GraphError as e:
        raise HTTPException(400, str(e))


@router.get("/api/code/{slug}/zip")
async def code_zip(slug: str, who: str = Auth):
    data = _code(codeunit.zip_bytes, slug)
    return Response(data, media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="{slug}.zip"'})


# ----- unité 3D ------------------------------------------------------------------------------------------------
@router.get("/api/3d/status")
async def s3d_status(who: str = Auth):
    from . import goalmode
    return {"blender": studio3d.find_blender(), "running": studio3d.studio.alive(),
            "install": studio3d.install_state(), "auto_install": studio3d.cfg().get("auto_install", True),
            "goal": goalmode.public(goalmode.UNIT_3D), "think": bool(studio3d.cfg().get("think", False)),
            "version": studio3d.studio.version, "busy": agents.busy(studio3d.KEY), "last": studio3d.studio.last,
            "projects": studio3d.projects(), "exports": studio3d.exports(),
            "model": studio3d.cfg().get("model") or config.data["model"], "seq": bus.seq}


@router.post("/api/3d/install")
async def s3d_install(who: str = Auth):
    import asyncio

    async def go() -> None:
        try:
            await studio3d.ensure_blender()
        except studio3d.Studio3DError:
            pass
    asyncio.get_running_loop().create_task(go())
    return {"ok": True}


@router.post("/api/3d/goal")
async def s3d_goal(body: GoalIn, who: str = Auth):
    from . import goalmode
    if not studio3d.available():
        raise HTTPException(400, "Unité 3D indisponible (Blender absent et installation automatique impossible).")
    try:
        return goalmode.start(goalmode.UNIT_3D, body.goal)
    except ValueError as e:
        raise HTTPException(409, str(e))


@router.post("/api/3d/goal/{action}")
async def s3d_goal_action(action: str, body: NoteIn | None = None, who: str = Auth):
    from . import goalmode
    if action == "pause":
        return goalmode.pause(goalmode.UNIT_3D)
    if action == "stop":
        return goalmode.pause(goalmode.UNIT_3D, final=True)
    if action == "note":
        try:
            return goalmode.note(goalmode.UNIT_3D, (body.text if body else "") or "")
        except ValueError as e:
            raise HTTPException(400, str(e))
    raise HTTPException(404, "Action inconnue")


@router.delete("/api/3d/goal")
async def s3d_goal_clear(who: str = Auth):
    from . import goalmode
    goalmode.clear(goalmode.UNIT_3D)
    return {"ok": True}


@router.post("/api/3d/chat")
async def s3d_chat(body: AgentIn, who: str = Auth):
    if not body.message.strip():
        raise HTTPException(400, "Message vide")
    if not studio3d.find_blender():
        raise HTTPException(400, "Blender n'est pas installé sur le serveur.")
    if not studio3d.start_agent(body.message.strip()):
        raise HTTPException(409, "L'IA 3D travaille déjà.")
    return {"ok": True}


@router.post("/api/3d/chat/stop")
async def s3d_chat_stop(who: str = Auth):
    return {"ok": agents.stop(studio3d.KEY)}


class S3DFileIn(BaseModel):
    action: str
    name: str = ""


@router.post("/api/3d/file")
async def s3d_file_action(body: S3DFileIn, who: str = Auth):
    """Ouvrir, enregistrer ou démarrer un projet 3D directement (sans passer par l'IA)."""
    if body.action not in ("new", "open", "save"):
        raise HTTPException(400, "Action inconnue")
    if agents.busy(studio3d.KEY):
        raise HTTPException(409, "L'IA 3D travaille : attendez ou arrêtez-la.")
    try:
        resp = await studio3d.studio.call("file", {"action": body.action, "name": body.name})
    except studio3d.Studio3DError as e:
        raise HTTPException(400, str(e))
    if not resp.get("ok"):
        raise HTTPException(400, resp.get("error") or "Erreur Blender")
    if body.action != "save":
        await studio3d.studio.preview()
    return {"ok": True, "text": resp.get("prefix", "") + str(resp.get("result", ""))}


@router.post("/api/3d/preview")
async def s3d_preview(who: str = Auth):
    if not studio3d.find_blender():
        raise HTTPException(400, "Blender n'est pas installé sur le serveur.")
    ev = await studio3d.studio.preview()
    if ev.get("error"):
        raise HTTPException(500, ev["error"])
    return ev


@router.post("/api/3d/stop")
async def s3d_stop(who: str = Auth):
    agents.stop(studio3d.KEY)
    return {"ok": studio3d.studio.stop()}


@router.get("/api/3d/history")
async def s3d_history(who: str = Auth):
    return db.conversation("studio3d")[-80:]


@router.get("/api/3d/files/{sub}/{name}")
async def s3d_file(sub: str, name: str, who: str = Auth):
    try:
        p = studio3d.file_path(sub, name)
    except studio3d.Studio3DError as e:
        raise HTTPException(404, str(e))
    media = {".jpg": "image/jpeg", ".png": "image/png", ".glb": "model/gltf-binary"}.get(p.suffix.lower(),
                                                                                         "application/octet-stream")
    return FileResponse(p, media_type=media, filename=p.name if sub == "exports" else None,
                        headers={"X-Content-Type-Options": "nosniff"})


# ----- page du Studio (code + 3D) ----------------------------------------------------------------------------
@router.get("/studio", include_in_schema=False)
@router.get("/studio/", include_in_schema=False)
async def studio_page():
    html = (STUDIO_DIR / "index.html").read_text(encoding="utf-8")
    stamp = max(int(p.stat().st_mtime) for p in STUDIO_DIR.iterdir() if p.is_file())
    html = html.replace("{{v}}", f"{__version__}-{stamp}")
    # page publique (aucune donnée) ; intégrable dans un onglet du logiciel PC
    return HTMLResponse(html, headers={
        "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                                   "img-src 'self' blob: data:; connect-src 'self' blob:; worker-src blob:; "
                                   "object-src 'none'; base-uri 'none'; frame-ancestors *"})
