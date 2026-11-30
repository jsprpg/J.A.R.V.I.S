"""Application FastAPI : API de Jarvis, panel web, webhooks des intégrations."""
from __future__ import annotations

import asyncio
import json
from contextlib import asynccontextmanager
import secrets
import time
from html import escape as html_escape
from datetime import date, datetime
from typing import Any

from fastapi import Depends, FastAPI, File, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import __version__, auth, llm, oauth, speech
from .assistant import assistant, load_memories, save_memories
from .config import BASE_DIR, DATA_DIR, DEFAULT_SYSTEM_PROMPT, config
from .db import db
from .integrations import TYPES, manager
from . import maildigest
from . import files as fileslib
from . import clientlink
from . import chatstream
from . import hardware
from . import updater
from . import websearch
from . import mobile
from . import timers
from .routes_units import router as units_router
from .routes_initiatives import router as initiatives_router
from . import initiatives, memauto
from .routes_backup import router as backup_router
from . import backup
from .reports import generate_report, scheduler

WEB_DIR = BASE_DIR / "web"
DOWNLOADS_DIR = DATA_DIR / "downloads"


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.log("server", f"Démarrage de Jarvis {__version__}")
    await manager.load()
    task = asyncio.create_task(scheduler())
    digest_task = asyncio.create_task(maildigest.loop())
    files_task = asyncio.create_task(fileslib.worker())
    timers_task = asyncio.create_task(timers.loop())
    backup_task = asyncio.create_task(backup.loop())     # sauvegarde automatique quotidienne
    from .goalmode import resume_on_boot
    goals_task = asyncio.create_task(resume_on_boot())   # objectifs en cours repris
    from .studio3d import auto_install_on_boot
    blender_task = asyncio.create_task(auto_install_on_boot())   # Blender installé tout seul s'il manque
    from . import browser
    chromium_task = asyncio.create_task(browser.auto_install_on_boot())   # navigateur : Chromium installé s'il manque
    warm_task = asyncio.create_task(assistant.warm_on_boot())     # modèle chargé et consignes prêtes d'avance
    memauto_task = asyncio.create_task(memauto.loop())             # mémoire automatique, aux moments calmes
    initiatives_task = asyncio.create_task(initiatives.loop())     # briefing du matin
    try:
        updater.on_boot()                 # une mise à jour attendait ce redémarrage
    except Exception as e:                # jamais bloquant
        db.log("update", f"Statut de mise à jour illisible : {e}", "warning")
    yield
    task.cancel()
    digest_task.cancel()
    files_task.cancel()
    timers_task.cancel()
    backup_task.cancel()
    warm_task.cancel()
    memauto_task.cancel()
    initiatives_task.cancel()
    from .studio3d import studio as _studio3d
    _studio3d.stop()                      # Blender du serveur arrêté avec Jarvis
    chromium_task.cancel()
    await browser.shutdown()              # navigateur du serveur fermé avec Jarvis
    await manager.stop_all()


app = FastAPI(title="J.A.R.V.I.S", version=__version__, lifespan=lifespan,
              docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json")
Auth = Depends(auth.require_auth)
# Appli Android (Capacitor) : page servie depuis http://localhost, authentifiée par jeton (jamais par cookie)
app.add_middleware(CORSMiddleware, allow_origin_regex=r"^(https?|capacitor)://localhost(:\d{2,5})?$",
                   allow_credentials=False, allow_methods=["GET", "POST", "PUT", "DELETE"],
                   allow_headers=["Authorization", "Content-Type"])
app.include_router(units_router)          # canal en direct, minuteurs, unités de code et 3D, Studio
app.include_router(initiatives_router)    # mémoire automatique, briefing du matin
app.include_router(backup_router)         # sauvegardes et restauration (panel uniquement)


@app.middleware("http")
async def no_cache_panel(request: Request, call_next):
    response = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith("/assets/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


# ----- modèles de requête -----------------------------------------------------------------
class LoginIn(BaseModel):
    password: str


class ChatIn(BaseModel):
    message: str
    conversation_id: str | None = None
    source: str | None = None
    files: list[str] = []
    client_tools: list[dict] = []        # outils exécutés par le logiciel PC (Blender…)


class ContinueIn(BaseModel):
    session: str
    call_id: str
    result: str
    images: list[str] = []               # rendus JPEG (base64) que Jarvis regarde pour vérifier son travail


class TTSIn(BaseModel):
    text: str
    voice: str | None = None
    rate: float | None = None
    pitch: int | None = None


class ModelIn(BaseModel):
    name: str


class CreateModelIn(BaseModel):
    name: str
    base: str
    system: str | None = None
    parameters: dict[str, Any] = {}


class IntegrationIn(BaseModel):
    type: str | None = None
    name: str | None = None
    enabled: bool | None = None
    config: dict[str, Any] | None = None


class TokenIn(BaseModel):
    name: str


class PasswordIn(BaseModel):
    current: str
    new: str


class ReportIn(BaseModel):
    day: str | None = None
    send: bool = False
    llm_summary: bool | None = None


class MemoryIn(BaseModel):
    fact: str


# ----- authentification -----------------------------------------------------------------------
@app.post("/api/auth/login")
async def login(body: LoginIn, response: Response):
    stored = config.data["auth"].get("password_hash")
    if not stored or not auth.verify_password(body.password, stored):
        db.log("auth", "Échec de connexion au panel", "warning")
        await asyncio.sleep(1)
        raise HTTPException(401, "Mot de passe incorrect")
    response.set_cookie(auth.COOKIE_NAME, auth.make_session(), max_age=auth.SESSION_TTL,
                        httponly=True, samesite="lax")
    return {"ok": True}


@app.post("/api/auth/logout")
async def logout(response: Response):
    response.delete_cookie(auth.COOKIE_NAME)
    return {"ok": True}


@app.get("/api/auth/me")
async def me(who: str = Auth):
    return {"user": who}


@app.put("/api/auth/password")
async def change_password(body: PasswordIn, who: str = Auth):
    if not auth.verify_password(body.current, config.data["auth"]["password_hash"]):
        raise HTTPException(400, "Mot de passe actuel incorrect")
    if len(body.new) < 6:
        raise HTTPException(400, "6 caractères minimum")
    auth.set_password(body.new)
    return {"ok": True}


@app.get("/api/tokens")
async def list_tokens(who: str = Auth):
    return [{k: v for k, v in t.items() if k != "hash"} for t in config.data["auth"]["api_tokens"]]


@app.post("/api/tokens")
async def new_token(body: TokenIn, who: str = Auth):
    return {"token": auth.create_api_token(body.name or "client")}


@app.delete("/api/tokens/{token_id}")
async def del_token(token_id: str, who: str = Auth):
    auth.revoke_api_token(token_id)
    return {"ok": True}


# ----- statut -----------------------------------------------------------------------------------
@app.get("/api/health")
async def health():
    return {"ok": True, "name": "jarvis", "version": __version__}


@app.get("/api/status")
async def status(who: str = Auth):
    ov = await llm.version()
    running = []
    if ov:
        try:
            running = [m["name"] for m in await llm.running_models()]
        except llm.OllamaError:
            pass
    return {
        "version": __version__, "assistant_name": config.data["assistant_name"],
        "ollama": {"online": ov is not None, "version": ov, "url": config.data["ollama_url"], "running": running},
        "model": config.data["model"],
        "stt": speech.stt_available(), "tts": speech.tts_available(),
        "integrations": len([i for i in manager.instances.values() if i.enabled]),
        "today": db.usage_for_day(date.today().isoformat()),
        "totals": db.usage_totals(),
        "client_download": (DOWNLOADS_DIR / "Jarvis.exe").exists(),
    }


# ----- conversation -----------------------------------------------------------------------------
@app.post("/api/chat")
async def chat(body: ChatIn, who: str = Auth):
    message = body.message.strip()
    if not message and body.files:
        message = "Lis ce fichier et dis-moi ce qu'il contient." if len(body.files) == 1 else \
            "Lis ces fichiers et dis-moi ce qu'ils contiennent."
    if not message:
        raise HTTPException(400, "Message vide")
    source = body.source or ("panel" if who == "panel" else "client")
    source = source if source in ("panel", "client", "mobile", "api") else "api"
    try:
        if body.client_tools and source in ("client", "mobile"):
            # le logiciel PC exécute certains outils : réponse en plusieurs allers-retours (/api/chat/continue)
            return await clientlink.start(lambda call: assistant.ask(
                message, source=source, conversation_id=body.conversation_id, files=body.files[:10],
                client_tools=body.client_tools, client_call=call))
        return await assistant.ask(message, source=source, conversation_id=body.conversation_id,
                                   files=body.files[:10])
    except llm.OllamaError as e:
        db.log("ollama", str(e), "error")
        raise HTTPException(502, f"Erreur Ollama : {e}")


class ResultIn(BaseModel):
    session: str
    call_id: str
    result: str
    images: list[str] = []


@app.post("/api/chat/stream")
async def chat_stream(body: ChatIn, who: str = Auth):
    """Comme /api/chat, mais en continu : les phrases arrivent dès qu'elles sont écrites (voix sans attente)."""
    message = body.message.strip()
    if not message and body.files:
        message = "Lis ce fichier et dis-moi ce qu'il contient." if len(body.files) == 1 else \
            "Lis ces fichiers et dis-moi ce qu'ils contiennent."
    if not message:
        raise HTTPException(400, "Message vide")
    source = body.source or ("panel" if who == "panel" else "client")
    source = source if source in ("panel", "client", "mobile", "api") else "api"
    queue: asyncio.Queue = asyncio.Queue()
    splitter = chatstream.SentenceSplitter(lambda t: queue.put_nowait({"type": "sentence", "text": t}))
    sid, call = (None, None)
    if body.client_tools and source in ("client", "mobile"):
        sid, call = chatstream.open_session(queue.put_nowait)

    async def run() -> None:
        try:
            res = await assistant.ask(message, source=source, conversation_id=body.conversation_id,
                                      files=body.files[:10], client_tools=body.client_tools if call else None,
                                      client_call=call, on_text=splitter.feed)
            splitter.flush()
            queue.put_nowait({"type": "done", "result": res})
        except llm.OllamaError as e:
            db.log("ollama", str(e), "error")
            queue.put_nowait({"type": "error", "detail": f"Erreur Ollama : {e}"})
        except Exception as e:                        # jamais de flux coupé sans explication
            db.log("assistant", f"Réponse en continu interrompue : {e}", "error")
            queue.put_nowait({"type": "error", "detail": str(e)})

    task = asyncio.create_task(run())

    async def lines():
        try:
            while True:
                ev = await queue.get()
                yield json.dumps(ev, ensure_ascii=False) + "\n"
                if ev["type"] in ("done", "error"):
                    break
        finally:
            if sid:
                chatstream.close_session(sid)
            if not task.done():
                task.cancel()                         # l'appareil a raccroché : on arrête de travailler pour rien

    return StreamingResponse(lines(), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.post("/api/chat/result")
async def chat_result(body: ResultIn, who: str = Auth):
    """Résultat d'un outil de l'appareil pendant une réponse en continu."""
    images = [i for i in body.images[:2] if isinstance(i, str) and 100 < len(i) < 4_000_000]
    if not chatstream.deliver(body.session, body.call_id, body.result, images):
        raise HTTPException(410, "Appel inconnu ou déjà traité : renvoyez votre demande.")
    return {"ok": True}


@app.post("/api/chat/continue")
async def chat_continue(body: ContinueIn, who: str = Auth):
    """Résultat d'un outil exécuté par le logiciel PC : renvoie l'appel suivant ou la réponse finale."""
    try:
        images = [i for i in body.images[:2] if isinstance(i, str) and 100 < len(i) < 4_000_000]
        return await clientlink.resume(body.session, body.call_id, body.result, images)
    except clientlink.ClientGone as e:
        raise HTTPException(410, f"{e} : renvoyez votre demande.")
    except llm.OllamaError as e:
        db.log("ollama", str(e), "error")
        raise HTTPException(502, f"Erreur Ollama : {e}")


@app.post("/api/stt")
async def stt(audio: UploadFile = File(...), who: str = Auth):
    if not speech.stt_available():
        raise HTTPException(501, "Reconnaissance vocale non installée (pip install faster-whisper)")
    data = await audio.read()
    try:
        text = await speech.transcribe(data, audio.filename or "audio.wav")
    except Exception as e:
        db.log("stt", str(e), "error")
        raise HTTPException(500, f"Transcription impossible : {e}")
    return {"text": text}


@app.post("/api/tts")
async def tts(body: TTSIn, who: str = Auth):
    if not speech.tts_available():
        raise HTTPException(501, "Synthèse vocale serveur non installée (pip install piper-tts)")
    try:
        wav = await speech.synthesize(body.text[:3000], body.voice, body.rate, body.pitch)
    except Exception as e:
        db.log("tts", str(e), "error")
        raise HTTPException(500, f"Synthèse impossible : {e}")
    return Response(wav, media_type="audio/wav")


@app.get("/api/voices")
async def voices(who: str = Auth):
    return speech.voices_info()


@app.get("/api/conversations")
async def conversations(who: str = Auth):
    return db.conversations(100)


@app.get("/api/conversations/{cid}")
async def conversation(cid: str, who: str = Auth):
    return db.conversation(cid)


@app.delete("/api/conversations/{cid}")
async def delete_conversation(cid: str, who: str = Auth):
    db.delete_conversation(cid)
    return {"ok": True}


@app.get("/api/memories")
async def memories(who: str = Auth):
    return load_memories()


@app.post("/api/memories")
async def add_memory(body: MemoryIn, who: str = Auth):
    items = load_memories()
    items.append({"id": secrets.token_hex(3), "fact": body.fact[:500],
                  "created": datetime.now().isoformat(timespec="seconds")})
    save_memories(items)
    return {"ok": True}


@app.delete("/api/memories/{mid}")
async def del_memory(mid: str, who: str = Auth):
    for m in load_memories():
        if m["id"] == mid and m.get("auto"):
            memauto.forgotten(m["fact"])        # fait appris seul puis supprimé : pas réappris
    save_memories([m for m in load_memories() if m["id"] != mid])
    return {"ok": True}


# ----- configuration --------------------------------------------------------------------------
EDITABLE = {"assistant_name", "language", "ollama_url", "model", "system_prompt", "keep_alive",
            "tools_enabled", "history_turns", "options", "stt", "tts", "reports", "think", "public_url",
            "mail_digest", "files", "updates", "web", "timers", "code", "studio3d", "fast_intents", "warmup",
            "fixed_ctx", "light_tools", "weather_city", "memory_auto", "initiatives", "browser"}


@app.get("/api/config")
async def get_config(who: str = Auth):
    data = {k: config.get(k) for k in EDITABLE}
    data["default_system_prompt"] = DEFAULT_SYSTEM_PROMPT
    data["notifiers"] = manager.notifiers()
    return data


@app.put("/api/config")
async def put_config(patch: dict[str, Any], who: str = Auth):
    clean = {k: v for k, v in patch.items() if k in EDITABLE}
    old_stt = config.get("stt")
    old_ctx = llm.base_ctx()
    old_llm = {k: config.get(k) for k in ("model", "options", "system_prompt", "keep_alive", "think", "light_tools")}
    config.update(clean)
    if llm.base_ctx() != old_ctx or "fixed_ctx" in clean:
        llm.reset_contexts()             # nouvelle taille choisie dans le panel : on repart de celle-ci
    if any(config.get(k) != v for k, v in old_llm.items()):
        assistant.warm_soon()            # modèle ou consignes changés : nouveau préchauffage
    if "stt" in clean and config.get("stt") != old_stt:
        speech.reset_stt()
    if "mail_digest" in clean:
        maildigest.trigger()
    db.log("config", "Configuration modifiée : " + ", ".join(clean))
    return {"ok": True}


# ----- modèles Ollama -----------------------------------------------------------------------------
async def _hardware(running: list[dict] | None) -> dict:
    """Matériel du serveur et ce qu'Ollama utilise vraiment (GPU ou seulement le CPU)."""
    from urllib.parse import urlparse
    hw = await asyncio.to_thread(hardware.detect)
    host = urlparse(config.data.get("ollama_url", "")).hostname or ""
    local = host in ("127.0.0.1", "localhost", "::1", "0.0.0.0")
    uses = None
    if running:
        uses = "gpu" if any((m.get("size_vram") or 0) > 0 for m in running) else "cpu"
    cpu_only = uses == "cpu" or (uses is None and local and not hw["gpu"])
    return {**hw, "ollama_local": local, "ollama_uses": uses, "cpu_only": cpu_only,
            "recommended_cpu": llm.recommend_cpu(hw["ram_gb"]) if local and hw["ram_gb"] else None}


@app.get("/api/models")
async def models(who: str = Auth):
    base = {"catalog": llm.MODEL_CATALOG, "cpu_catalog": llm.CPU_CATALOG, "current": config.data["model"],
            "think": config.data.get("think"), "keep_alive": config.data.get("keep_alive")}
    try:
        installed = await llm.list_models()
        running = await llm.running_models()
    except llm.OllamaError as e:
        return {**base, "online": False, "error": str(e), "installed": [], "running": [],
                "hardware": await _hardware(None)}
    return {**base, "online": True, "installed": installed, "running": running,
            "hardware": await _hardware(running)}


@app.get("/api/models/info")
async def model_info(name: str, who: str = Auth):
    try:
        info = await llm.show_model(name)
    except llm.OllamaError as e:
        raise HTTPException(404, str(e))
    info.pop("tensors", None)
    mi = info.pop("model_info", {}) or {}
    info["context_length"] = next((v for k, v in mi.items() if k.endswith(".context_length")), None)
    return info


def _sse(gen):
    async def stream():
        try:
            async for item in gen:
                yield f"data: {json.dumps(item)}\n\n"
            yield 'data: {"status": "success", "done": true}\n\n'
        except llm.OllamaError as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"
    return StreamingResponse(stream(), media_type="text/event-stream")


@app.post("/api/models/pull")
async def pull(body: ModelIn, who: str = Auth):
    db.log("models", f"Téléchargement du modèle {body.name}")
    return _sse(llm.pull_model(body.name))


@app.post("/api/models/create")
async def create(body: CreateModelIn, who: str = Auth):
    db.log("models", f"Création du modèle {body.name} depuis {body.base}")
    return _sse(llm.create_model(body.name, body.base, body.system, body.parameters))


@app.delete("/api/models")
async def delete(name: str, who: str = Auth):
    try:
        await llm.delete_model(name)
    except llm.OllamaError as e:
        raise HTTPException(400, str(e))
    db.log("models", f"Modèle supprimé : {name}")
    return {"ok": True}


@app.get("/api/speed")
async def speed(who: str = Auth):
    """Vitesse mesurée du modèle (chargement, lecture du prompt, mots par seconde) et réglages d'accélération."""
    try:
        running = await llm.running_models()
    except llm.OllamaError:
        running = []
    return {"stats": llm.speed_summary(), "model": config.data["model"],
            "loaded": [{"name": m.get("name"), "context": m.get("context_length"),
                        "gpu": (m.get("size_vram") or 0) > 0, "expires": m.get("expires_at")} for m in running],
            "fast_intents": config.data.get("fast_intents", True), "warmup": config.data.get("warmup", True),
            "fixed_ctx": config.data.get("fixed_ctx", True), "keep_alive": config.data.get("keep_alive"),
            "last_source": llm.last_source()}


@app.post("/api/speed/warmup")
async def speed_warmup(who: str = Auth):
    try:
        return await assistant.warmup()
    except llm.OllamaError as e:
        raise HTTPException(502, f"Erreur Ollama : {e}")


@app.post("/api/models/select")
async def select(body: ModelIn, who: str = Auth):
    config.set("model", body.name)
    assistant.warm_soon()
    db.log("models", f"Modèle actif : {body.name}")
    notes = []
    try:
        running = await llm.running_models()
    except llm.OllamaError:
        running = None
    hw = await _hardware(running)
    entry = llm.cpu_entry(body.name)
    if hw["cpu_only"] and (entry or body.name.startswith("gpt-oss")):
        # serveur sans carte graphique : réflexion coupée (ou minimale) et modèle gardé en mémoire plus longtemps
        want = entry["think_cpu"] if entry else "low"
        if config.data.get("think") != want:
            config.set("think", want)
            notes.append("réflexion " + ("minimale" if want == "low" else "désactivée") + " (plus rapide sur CPU)")
        if config.data.get("keep_alive") in ("5m", "10m"):
            config.set("keep_alive", llm.CPU_KEEP_ALIVE)
            notes.append(f"modèle gardé en mémoire {llm.CPU_KEEP_ALIVE}")
        if notes:
            db.log("models", "Réglages CPU appliqués : " + ", ".join(notes))
    return {"ok": True, "notes": notes}


# ----- intégrations --------------------------------------------------------------------------------
@app.get("/api/integrations")
async def integrations(who: str = Auth):
    return {"types": [cls.describe() for cls in TYPES.values()], "instances": manager.public_list()}


@app.post("/api/integrations")
async def add_integration(body: IntegrationIn, who: str = Auth):
    try:
        inst_id = await manager.create(body.type or "", body.name or "", body.config or {},
                                       body.enabled if body.enabled is not None else True)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"id": inst_id}


@app.put("/api/integrations/{inst_id}")
async def edit_integration(inst_id: str, body: IntegrationIn, who: str = Auth):
    try:
        await manager.update(inst_id, body.name, body.config, body.enabled)
    except KeyError:
        raise HTTPException(404, "Intégration introuvable")
    return {"ok": True}


@app.delete("/api/integrations/{inst_id}")
async def del_integration(inst_id: str, who: str = Auth):
    await manager.delete(inst_id)
    return {"ok": True}


@app.post("/api/integrations/{inst_id}/test")
async def test_integration(inst_id: str, who: str = Auth):
    try:
        return {"ok": True, "message": await asyncio.wait_for(manager.test(inst_id), 40)}
    except KeyError:
        raise HTTPException(404, "Intégration introuvable ou désactivée")
    except Exception as e:
        return {"ok": False, "message": str(e)}


# ----- connexion de comptes par fenêtre (OAuth) -------------------------------------------------------
class OAuthAppIn(BaseModel):
    client_id: str
    client_secret: str | None = None


class OAuthStartIn(BaseModel):
    type: str
    integration_id: str | None = None


class OAuthPasteIn(BaseModel):
    url: str


def _redirect_uri(request: Request) -> str:
    base = (config.data.get("public_url") or str(request.base_url)).rstrip("/")
    return base + "/oauth/callback"


@app.get("/api/oauth/providers")
async def oauth_providers(request: Request, who: str = Auth):
    return oauth.providers_public(_redirect_uri(request))


@app.put("/api/oauth/providers/{provider}")
async def oauth_set_app(provider: str, body: OAuthAppIn, who: str = Auth):
    try:
        oauth.set_app_credentials(provider, body.client_id, body.client_secret)
    except oauth.OAuthError as e:
        raise HTTPException(400, str(e))
    db.log("oauth", f"Application OAuth {provider} configurée")
    return {"ok": True}


@app.post("/api/oauth/start")
async def oauth_start(body: OAuthStartIn, request: Request, who: str = Auth):
    cls = TYPES.get(body.type)
    if not cls or not cls.oauth:
        raise HTTPException(400, "Ce type de compte ne se connecte pas par fenêtre")
    try:
        url = oauth.start(cls.oauth, body.type, _redirect_uri(request), body.integration_id)
    except oauth.OAuthError as e:
        raise HTTPException(400, str(e))
    return {"url": url}


@app.post("/api/oauth/paste")
async def oauth_paste(body: OAuthPasteIn, who: str = Auth):
    state, code, error = oauth.parse_pasted_url(body.url)
    try:
        return await oauth.finish(state, code, error)
    except oauth.OAuthError as e:
        raise HTTPException(400, str(e))


@app.get("/oauth/callback", include_in_schema=False)
async def oauth_callback(state: str = "", code: str | None = None, error: str | None = None,
                         error_description: str | None = None):
    try:
        result = await oauth.finish(state, code, error_description or error)
        ok, title, detail = True, "Compte connecté", result["account"] or "Accès accordé à Jarvis."
    except Exception as e:
        ok, title, detail, result = False, "Connexion impossible", str(e), {}
    payload = json.dumps({"type": "jarvis-oauth", "ok": ok, "message": detail, **result}).replace("</", "<\\/")
    color = "#22c55e" if ok else "#ef4444"
    html = f"""<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>Jarvis — {title}</title>
<style>body{{margin:0;height:100vh;display:grid;place-items:center;background:#060a12;color:#e6eefb;
font:15px 'Segoe UI',system-ui,sans-serif;text-align:center}}.c{{max-width:380px;padding:24px}}
.i{{width:64px;height:64px;border-radius:50%;margin:0 auto 18px;display:grid;place-items:center;font-size:32px;
border:2px solid {color};color:{color};box-shadow:0 0 24px {color}55}}p{{color:#8fa3c0}}</style></head>
<body><div class="c"><div class="i">{'✓' if ok else '✕'}</div><h2>{title}</h2><p>{html_escape(detail)}</p>
<p style="font-size:12px">{'Cette fenêtre va se fermer.' if ok else 'Vous pouvez fermer cette fenêtre et réessayer.'}</p></div>
<script>try{{window.opener&&window.opener.postMessage({payload},window.location.origin)}}catch(e){{}}
{'setTimeout(()=>window.close(),1500)' if ok else ''}</script></body></html>"""
    return HTMLResponse(html, status_code=200 if ok else 400)


@app.api_route("/webhooks/{inst_id}", methods=["GET", "POST"])
async def webhook(inst_id: str, request: Request):
    obj = manager.instances.get(inst_id)
    if not obj or not obj.enabled or not obj.has_webhook:
        return PlainTextResponse("not found", status_code=404)
    return await obj.webhook(request)


# ----- consommation & rapports ------------------------------------------------------------------------
@app.get("/api/usage")
async def usage(days: int = 14, day: str | None = None, who: str = Auth):
    return {"series": db.usage_series(max(1, min(days, 365))),
            "day": db.usage_for_day(day or date.today().isoformat()),
            "totals": db.usage_totals()}


@app.get("/api/reports")
async def reports(who: str = Auth):
    return db.reports()


@app.get("/api/reports/{day}")
async def report(day: str, who: str = Auth):
    r = db.report(day)
    if not r:
        raise HTTPException(404, "Aucun rapport pour ce jour")
    return r


@app.get("/api/reports/{day}/download")
async def report_download(day: str, who: str = Auth):
    r = db.report(day)
    if not r:
        raise HTTPException(404, "Aucun rapport pour ce jour")
    return PlainTextResponse(r["content"], media_type="text/markdown",
                             headers={"Content-Disposition": f'attachment; filename="jarvis-rapport-{day}.md"'})


@app.post("/api/reports/generate")
async def report_generate(body: ReportIn, who: str = Auth):
    try:
        return await generate_report(body.day, llm_summary=body.llm_summary, send=body.send)
    except llm.OllamaError as e:
        raise HTTPException(502, str(e))


# ----- rapport des e-mails ----------------------------------------------------------------------------
class DraftIn(BaseModel):
    integ: str
    id: str
    text: str


@app.get("/api/maildigest")
async def maildigest_overview(who: str = Auth):
    return maildigest.overview()


@app.post("/api/maildigest/refresh")
async def maildigest_refresh(who: str = Auth):
    maildigest.trigger()
    return {"ok": True}


@app.get("/api/maildigest/{period}")
async def maildigest_get(period: str, who: str = Auth):
    d = maildigest.view(period)
    if not d:
        raise HTTPException(404, "Aucun rapport pour cette période")
    return d


@app.post("/api/maildigest/{period}/send")
async def maildigest_send(period: str, who: str = Auth):
    errors = await maildigest.send(period)
    return {"ok": not errors, "errors": errors}


@app.post("/api/maildigest/draft")
async def maildigest_draft(body: DraftIn, who: str = Auth):
    if not body.text.strip():
        raise HTTPException(400, "Réponse vide")
    try:
        link = await maildigest.create_draft(body.integ, body.id, body.text)
    except Exception as e:
        raise HTTPException(400, f"Brouillon impossible : {e}")
    return {"ok": True, "link": link}


# ----- fichiers, vidéos et liens lus par Jarvis ----------------------------------------------------
class UrlIn(BaseModel):
    url: str
    conversation_id: str | None = None


RAW_INLINE = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".jfif": "image/jpeg",
              ".webp": "image/webp", ".gif": "image/gif", ".bmp": "image/bmp"}
# Lecture intégrée (?inline=1, visionneuse du logiciel PC) : vidéos, sons et PDF — jamais de HTML ni de SVG
RAW_MEDIA = {".mp4": "video/mp4", ".m4v": "video/mp4", ".mov": "video/mp4", ".webm": "video/webm",
             ".mkv": "video/webm", ".ogv": "video/ogg", ".mp3": "audio/mpeg", ".m4a": "audio/mp4",
             ".aac": "audio/aac", ".wav": "audio/wav", ".ogg": "audio/ogg", ".oga": "audio/ogg",
             ".opus": "audio/ogg", ".flac": "audio/flac", ".weba": "audio/webm", ".pdf": "application/pdf"}


@app.get("/api/files")
async def list_files(limit: int = 100, who: str = Auth):
    rows = [fileslib.public(r) for r in db.files(min(limit, 500))]
    return {"files": rows, "storage": fileslib.storage(), "config": config.get("files"),
            "vision_model": await fileslib.vision_model(),
            "vision_models": [m["name"] for m in await fileslib.vision_models()],
            "chat_sees_images": "vision" in await fileslib.capabilities(config.data["model"]),
            "stt": speech.stt_available()}


@app.post("/api/files")
async def upload_file(file: UploadFile = File(...), conversation_id: str | None = None, who: str = Auth):
    limit = int(config.get("files", {}).get("max_upload_mb", 2000)) * 1_000_000
    row = fileslib.create(file.filename or "fichier", 0, mime=file.content_type or "")
    dest = fileslib.file_dir(row["id"]) / f"original{row['ext']}"
    size = 0
    try:
        with open(dest, "wb") as f:
            while chunk := await file.read(1 << 20):
                size += len(chunk)
                if size > limit:
                    raise HTTPException(413, f"Fichier trop gros (limite {limit // 1_000_000} Mo).")
                f.write(chunk)
    except BaseException:
        fileslib.delete(row["id"])
        raise
    db.file_update(row["id"], size=size)
    if conversation_id:
        db.link_files(conversation_id, [row["id"]])
    fileslib.enqueue(row["id"])
    return fileslib.public(db.file(row["id"]))


@app.post("/api/files/url")
async def add_url(body: UrlIn, who: str = Auth):
    url = body.url.strip()
    if not url.lower().startswith(("http://", "https://")):
        url = "https://" + url
    try:
        await asyncio.to_thread(fileslib._check_public, url)
    except fileslib.FileError as e:
        raise HTTPException(400, str(e))
    row = fileslib.create(url, 0, source="url", origin=url)
    if body.conversation_id:
        db.link_files(body.conversation_id, [row["id"]])
    fileslib.enqueue(row["id"])
    return fileslib.public(db.file(row["id"]))


@app.get("/api/files/{fid}")
async def get_file(fid: str, full: bool = False, light: bool = False, who: str = Auth):
    r = db.file(fid)
    if not r:
        raise HTTPException(404, "Fichier introuvable")
    out = fileslib.public(r)
    if light:                        # suivi de progression : sans le contenu
        return out
    content = r["content"] or ""
    out["content"] = content if full else content[:60000]
    out["truncated"] = len(content) > len(out["content"])
    out["has_original"] = bool(fileslib.original(r))
    return out


@app.get("/api/files/{fid}/raw")
async def file_raw(fid: str, inline: bool = False, who: str = Auth):
    r = db.file(fid)
    path = fileslib.original(r) if r else None
    if not path:
        raise HTTPException(404, "Original non conservé")
    ext = path.suffix.lower()
    if inline and ext in RAW_MEDIA:  # lecture en continu (requêtes Range gérées par FileResponse)
        return FileResponse(path, media_type=RAW_MEDIA[ext], content_disposition_type="inline",
                            filename=r["name"] if r["source"] != "url" else path.name,
                            headers={"X-Content-Type-Options": "nosniff"})
    if ext in RAW_INLINE:            # seules les images s'affichent dans le panel ; le reste se télécharge
        return FileResponse(path, media_type=RAW_INLINE[ext],
                            headers={"Content-Security-Policy": "default-src 'none'",
                                     "X-Content-Type-Options": "nosniff"})
    return FileResponse(path, media_type="application/octet-stream", filename=r["name"] if r["source"] != "url"
                        else path.name)


@app.post("/api/files/{fid}/retry")
async def retry_file(fid: str, who: str = Auth):
    r = db.file(fid)
    if not r:
        raise HTTPException(404, "Fichier introuvable")
    if r["source"] != "url" and not fileslib.original(r):
        raise HTTPException(400, "L'original n'a pas été conservé : renvoyez le fichier.")
    db.file_update(fid, status="en attente", progress=0, detail="en file d'attente")
    fileslib.enqueue(fid)
    return {"ok": True}


@app.delete("/api/files/{fid}")
async def delete_file(fid: str, who: str = Auth):
    if not db.file(fid):
        raise HTTPException(404, "Fichier introuvable")
    fileslib.delete(fid)
    return {"ok": True}


@app.get("/api/jobs")
async def list_jobs(who: str = Auth):
    from .jobs import jobs
    return jobs.list(20)


@app.post("/api/jobs/{job_id}/cancel")
async def cancel_job(job_id: str, who: str = Auth):
    from .jobs import jobs
    return {"ok": jobs.cancel(job_id)}


@app.get("/api/events")
async def events(limit: int = 200, who: str = Auth):
    return db.events(min(limit, 1000))


# ----- agent : tâches de fond, validations, journal, arrêt d'urgence ----------------------------------------
class TaskIn(BaseModel):
    goal: str = ""
    note: str = ""


class DecisionIn(BaseModel):
    approve: bool


@app.get("/api/tasks")
async def tasks_list(who: str = Auth):
    from . import approvals, goalmode
    journal = [e for e in db.events(600) if e.get("source") in ("agent", "goals", "approvals")][:200]
    return {"tasks": goalmode.tasks()[:50], "approvals": approvals.items()[:60],
            "pending": len(approvals.items("pending")), "journal": journal}


@app.post("/api/tasks")
async def tasks_new(body: TaskIn, who: str = Auth):
    from . import goalmode
    if len(body.goal.strip()) < 8:
        raise HTTPException(400, "Décrivez l'objectif en une phrase complète.")
    try:
        return goalmode.new_task(body.goal)
    except ValueError as e:
        raise HTTPException(409, str(e))


@app.post("/api/tasks/{slug}/{action}")
async def tasks_action(slug: str, action: str, body: TaskIn | None = None, who: str = Auth):
    from . import goalmode
    if not slug.startswith("t-") or not goalmode.load(slug):
        raise HTTPException(404, "Tâche introuvable.")
    try:
        if action == "pause":
            return goalmode.pause(slug)
        if action == "stop":
            return goalmode.pause(slug, final=True)
        if action == "resume":
            return goalmode.start(slug)
        if action == "note":
            return goalmode.note(slug, (body.note if body else "") or "")
    except ValueError as e:
        raise HTTPException(409, str(e))
    raise HTTPException(404, "Action inconnue.")


@app.delete("/api/tasks/{slug}")
async def tasks_delete(slug: str, who: str = Auth):
    from . import goalmode
    if not slug.startswith("t-"):
        raise HTTPException(404, "Tâche introuvable.")
    goalmode.clear(slug)
    return {"ok": True}


@app.post("/api/approvals/{aid}")
async def approval_decide(aid: str, body: DecisionIn, who: str = Auth):
    from . import approvals
    try:
        return await approvals.decide(aid, body.approve)
    except ValueError as e:
        raise HTTPException(409, str(e))


@app.post("/api/agents/stop-all")
async def agents_stop_all(who: str = Auth):
    from . import goalmode
    return {"stopped": goalmode.stop_all()}


# ----- application mobile (Android) ------------------------------------------------------------------------
class PairIn(BaseModel):
    code: str
    device: str = ""


@app.post("/api/mobile/pair-code")
async def mobile_pair_code(request: Request, who: str = Auth):
    _panel_only(who)
    return {**mobile.new_code(), **mobile.server_urls(str(request.base_url))}


@app.get("/api/mobile/info")
async def mobile_info(request: Request, who: str = Auth):
    return {"apk": mobile.apk_info(), **mobile.server_urls(str(request.base_url))}


@app.post("/api/mobile/pair")
async def mobile_pair(body: PairIn):
    """Le téléphone échange le code affiché dans le panel contre un jeton d'accès personnel."""
    if not mobile.check_code(body.code):
        db.log("auth", "Code d'appairage mobile refusé", "warning")
        await asyncio.sleep(1)
        raise HTTPException(401, "Code incorrect ou expiré : générez-en un nouveau dans le panel (page Appli mobile).")
    device = " ".join(body.device.split())[:40] or "Android"
    name = f"Téléphone · {device}"
    token = auth.create_api_token(name)
    db.log("auth", f"Appli mobile appairée : {name}")
    return {"token": token, "assistant_name": config.data["assistant_name"], "version": __version__}


@app.get("/api/mobile/latest")
async def mobile_latest():
    """Version de l'APK proposée par ce serveur (publique : l'APK ne contient aucun secret)."""
    return mobile.apk_info()


@app.get("/download/jarvis.apk")
async def download_apk():
    if not mobile.APK.exists():
        raise HTTPException(404, "Aucune APK sur ce serveur (compilez-la avec mobile/build.ps1).")
    return FileResponse(mobile.APK, media_type="application/vnd.android.package-archive", filename="Jarvis.apk")


# ----- recherche web ---------------------------------------------------------------------------------------
class WebTestIn(BaseModel):
    q: str
    web: dict[str, Any] | None = None


@app.post("/api/web/test")
async def web_test(body: WebTestIn, who: str = Auth):
    _panel_only(who)                 # réglages non enregistrés (adresse SearXNG) : administrateur seulement
    t0 = time.perf_counter()
    res = await websearch.run(body.q[:300], 8, read=False, override=body.web)
    return {"results": res["results"], "engines": res["engines"], "issues": res["issues"],
            "ms": int((time.perf_counter() - t0) * 1000)}


# ----- navigateur piloté par l'IA ------------------------------------------------------------------------
@app.get("/api/browser/status")
async def browser_status(who: str = Auth):
    from . import browser
    return browser.status()


# ----- client PC & panel -------------------------------------------------------------------------------
# ----- mises à jour (panel uniquement : une session administrateur, jamais un jeton d'API) -----------------
def _panel_only(who: str) -> None:
    if who != "panel":
        raise HTTPException(403, "Réservé au panel (connexion administrateur).")


@app.get("/api/update")
async def update_info(who: str = Auth):
    _panel_only(who)
    out = updater.info()
    if config.data.get("updates", {}).get("auto_check", True):
        out["last_check"] = await updater.check()          # en cache 30 min
    return out


@app.post("/api/update/check")
async def update_check(who: str = Auth):
    _panel_only(who)
    return await updater.check(force=True)


@app.post("/api/update/start")
async def update_start(who: str = Auth):
    _panel_only(who)
    try:
        return await updater.start()
    except RuntimeError as e:
        raise HTTPException(409, str(e))


@app.get("/api/update/status")
async def update_status(who: str = Auth):
    _panel_only(who)
    return {**updater.status(), "local": updater.local(), "version": __version__}


@app.get("/api/client/latest")
async def client_latest(who: str = Auth):
    """Logiciel PC proposé par ce serveur : le client compare avec sa propre version pour se mettre à jour."""
    return updater.client_local()


@app.get("/download/client")
async def download_client(who: str = Auth):
    path = DOWNLOADS_DIR / "Jarvis.exe"
    if not path.exists():
        raise HTTPException(404, "Aucun client compilé n'a été déposé dans data/downloads/")
    return FileResponse(path, filename="Jarvis.exe")


if config.data.get("panel_enabled", True) and WEB_DIR.exists():
    app.mount("/assets", StaticFiles(directory=WEB_DIR), name="assets")

    @app.get("/", include_in_schema=False)
    async def index():
        # Numéro de version dans les URL des ressources : un navigateur ne garde jamais un ancien CSS/JS en cache.
        stamp = max(int(p.stat().st_mtime) for p in WEB_DIR.iterdir() if p.is_file())
        html = (WEB_DIR / "index.html").read_text(encoding="utf-8")
        for name in ("style.css", "orb.js", "app.js"):
            html = html.replace(f"/assets/{name}", f"/assets/{name}?v={__version__}-{stamp}")
        return HTMLResponse(html)
else:
    @app.get("/", include_in_schema=False)
    async def index_api_only():
        return JSONResponse({"name": "J.A.R.V.I.S", "version": __version__,
                             "panel": "désactivé", "docs": "/api/docs"})

