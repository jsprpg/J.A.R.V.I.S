"""Client asynchrone pour l'API Ollama."""
from __future__ import annotations

import json
import re
import time
from typing import Any, AsyncIterator

import httpx

from .config import DATA_DIR, config

# Catalogue proposé dans le configurateur (installeur + panel)
MODEL_CATALOG = [
    {"name": "llama3.2:3b", "size_gb": 2.0, "ram_gb": 4, "tools": True,
     "desc": "Très léger et rapide, idéal pour petites machines / Raspberry Pi 5."},
    {"name": "qwen2.5:7b", "size_gb": 4.7, "ram_gb": 8, "tools": True,
     "desc": "Excellent en français et en appel d'outils. Recommandé."},
    {"name": "llama3.1:8b", "size_gb": 4.9, "ram_gb": 8, "tools": True,
     "desc": "Polyvalent, très bon équilibre qualité/vitesse."},
    {"name": "mistral-nemo:12b", "size_gb": 7.1, "ram_gb": 12, "tools": True,
     "desc": "Modèle Mistral (français natif), long contexte."},
    {"name": "qwen2.5:14b", "size_gb": 9.0, "ram_gb": 16, "tools": True,
     "desc": "Plus intelligent, demande 16 Go de RAM ou un GPU 12 Go."},
    {"name": "mistral-small:24b", "size_gb": 14, "ram_gb": 24, "tools": True,
     "desc": "Très bonne qualité, GPU 16-24 Go conseillé."},
    {"name": "gemma4:26b", "size_gb": 18.7, "ram_gb": 24, "tools": True, "vision": True,
     "desc": "Gemma 4 26B A4B (MoE, ~4 Md actifs) : voit les images, outils, très bon en français. GPU 24 Go."},
    {"name": "qwen2.5:32b", "size_gb": 20, "ram_gb": 32, "tools": True,
     "desc": "Haut de gamme, GPU 24 Go conseillé."},
    {"name": "llama3.3:70b", "size_gb": 43, "ram_gb": 64, "tools": True,
     "desc": "Qualité maximale, serveur costaud requis."},
]

# Serveurs SANS carte graphique : sur CPU la vitesse dépend surtout des paramètres ACTIFS à chaque mot.
# Les modèles « MoE » (mélange d'experts) sont gros (intelligents, si la RAM suit) mais n'activent qu'une petite
# partie de leurs paramètres : ils restent rapides sur un processeur. think_cpu : réglage de réflexion conseillé.
CPU_CATALOG = [
    {"name": "granite4:micro-h", "size_gb": 1.9, "ram_gb": 4, "tools": True, "cpu": True, "speed": "très rapide",
     "active": "3 Md", "think_cpu": False,
     "desc": "IBM Granite 4 (hybride Mamba) : très léger, réponses rapides même sur un petit processeur."},
    {"name": "qwen3:4b", "size_gb": 2.5, "ram_gb": 6, "tools": True, "cpu": True, "speed": "rapide",
     "active": "4 Md", "think_cpu": False,
     "desc": "Très bon en français et en outils pour sa taille. Idéal avec 8 Go de RAM."},
    {"name": "granite4:tiny-h", "size_gb": 4.2, "ram_gb": 8, "tools": True, "cpu": True, "speed": "très rapide",
     "active": "1 Md sur 7", "think_cpu": False,
     "desc": "MoE : 7 milliards de paramètres dont 1 seul actif par mot. Conçu pour les agents et les outils."},
    {"name": "ministral-3:8b", "size_gb": 6.0, "ram_gb": 10, "tools": True, "cpu": True, "speed": "correcte",
     "active": "8 Md", "think_cpu": False,
     "desc": "Mistral (français natif), modèle dense : plus lent qu'un MoE mais très naturel."},
    {"name": "gpt-oss:20b", "size_gb": 13.8, "ram_gb": 20, "tools": True, "cpu": True, "speed": "rapide",
     "active": "3,6 Md sur 21", "think_cpu": "low",
     "desc": "OpenAI open-weight, MoE : excellent raisonnement et outils, rapide sur CPU avec 24 Go de RAM."},
    {"name": "gemma4:26b", "size_gb": 18.7, "ram_gb": 28, "tools": True, "vision": True, "cpu": True,
     "speed": "rapide", "active": "~4 Md sur 25", "think_cpu": False,
     "desc": "Gemma 4 26B A4B (MoE) : voit les images et les vidéos sans second modèle, outils, excellent "
             "français. Le plus complet pour Jarvis avec 32 Go de RAM."},
    {"name": "qwen3:30b", "size_gb": 18.6, "ram_gb": 28, "tools": True, "cpu": True, "speed": "rapide",
     "active": "3 Md sur 30", "think_cpu": False,
     "desc": "MoE : qualité d'un 30B à la vitesse d'un 3B, le plus rapide de sa taille (texte seulement)."},
    {"name": "qwen3-next:80b", "size_gb": 50.4, "ram_gb": 64, "tools": True, "cpu": True, "speed": "rapide",
     "active": "3 Md sur 80", "think_cpu": False,
     "desc": "MoE très large : grande qualité, toujours 3 Md actifs. Serveur 64 Go de RAM."},
    {"name": "gpt-oss:120b", "size_gb": 65.4, "ram_gb": 96, "tools": True, "cpu": True, "speed": "correcte",
     "active": "5,1 Md sur 117", "think_cpu": "low",
     "desc": "Le plus intelligent qui reste utilisable sur CPU. Serveur 96-128 Go de RAM."},
]
CPU_KEEP_ALIVE = "1h"           # sur CPU, recharger 20 Go depuis le disque prend du temps : on garde le modèle


def cpu_entry(name: str) -> dict | None:
    return next((c for c in CPU_CATALOG if c["name"] == name), None)


def recommend_cpu(ram_gb: float) -> str:
    """Meilleur modèle CPU pour la RAM disponible (on garde de la marge pour le système et le contexte)."""
    best = CPU_CATALOG[0]["name"]
    # gemma4:26b plutôt que qwen3:30b : il voit les images (fichiers, vidéos, rendus 3D) sans second modèle en RAM
    order = ["granite4:micro-h", "qwen3:4b", "granite4:tiny-h", "gpt-oss:20b", "gemma4:26b", "qwen3-next:80b",
             "gpt-oss:120b"]
    for name in order:
        if ram_gb >= cpu_entry(name)["ram_gb"]:
            best = name
    return best


def think_value(model: str, value: Any) -> Any:
    """Réglage de réflexion compatible avec le modèle : gpt-oss ne se désactive pas, il se règle (low…high)."""
    if value is None:
        return None
    gptoss = (model or "").startswith("gpt-oss")
    if isinstance(value, str) and value in ("low", "medium", "high"):
        # réflexion « minimale » : niveau low pour gpt-oss, désactivée pour les autres (le plus proche)
        return value if gptoss else value != "low"
    if gptoss and value is False:
        return "low"
    return bool(value)


class OllamaError(RuntimeError):
    pass


# ----- vitesse ------------------------------------------------------------------------------------
# Ollama RECHARGE le modèle dès que la taille de contexte (num_ctx) change d'un appel à l'autre : 20 s sur une
# carte graphique, plusieurs minutes sur un petit processeur. On garde donc UNE taille par modèle : la plus grande
# déjà demandée (mémorisée sur disque pour démarrer directement à la bonne taille).
STATE_PATH = DATA_DIR / "llm_state.json"
_state: dict[str, Any] = {}
STATS: dict[str, list[dict]] = {}          # dernières mesures par modèle (panel : onglet Vitesse)


def _st() -> dict[str, Any]:
    if not _state:
        try:
            _state.update(json.loads(STATE_PATH.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass
        _state.setdefault("ctx", {})
    return _state


def _save_state() -> None:
    try:
        STATE_PATH.write_text(json.dumps(_state, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


def base_ctx() -> int:
    return int(config.data.get("options", {}).get("num_ctx", 8192) or 8192)


def chat_ctx() -> int:
    """Contexte des conversations : la valeur du panel, la même du début à la fin (préchauffage compris).
    Mesuré : passer de 8 192 à 16 384 « au cas où » peut rendre la lecture du prompt 3 fois plus lente (carte AMD,
    cache non quantifié) ; on n'agrandit donc pas tout seul. La recherche web s'adapte à la place disponible."""
    return base_ctx()


def context_for(model: str, requested: int | None = None) -> int:
    """Taille de contexte à envoyer : jamais plus petite que celle déjà utilisée pour ce modèle (pas de
    rechargement), ni que celle du panel."""
    if not config.data.get("fixed_ctx", True):
        return int(requested or base_ctx())
    want = max(int(requested or 0), base_ctx())
    cur = int(_st()["ctx"].get(model) or 0)
    if want > cur:
        _state["ctx"][model] = want
        _save_state()
        return want
    return cur


def reset_contexts() -> None:
    """Taille de contexte changée dans le panel : on repart de cette valeur (un rechargement, une seule fois)."""
    _st()["ctx"] = {}
    _save_state()


def remember_source(source: str, client_tools: list[dict] | None = None) -> None:
    """Dernière interface utilisée (et outils annoncés par son appareil) : c'est son début de prompt que l'on
    préchauffe au démarrage."""
    st = _st()
    changed = source and st.get("last_source") != source
    if changed:
        st["last_source"] = source
    if client_tools is not None and st.setdefault("client_tools", {}).get(source) != client_tools:
        st["client_tools"][source] = client_tools
        changed = True
    if changed:
        _save_state()


def last_source() -> str | None:
    return _st().get("last_source")


def last_client_tools(source: str) -> list[dict]:
    return (_st().get("client_tools") or {}).get(source) or []


def _record(model: str, res: dict, kind: str) -> None:
    ms = lambda k: round((res.get(k) or 0) / 1e6)        # noqa: E731
    item = {"ts": time.time(), "kind": kind, "load_ms": ms("load_duration"),
            "prompt_tokens": res.get("prompt_eval_count") or 0, "prompt_ms": ms("prompt_eval_duration"),
            "gen_tokens": res.get("eval_count") or 0, "gen_ms": ms("eval_duration"), "total_ms": ms("total_duration")}
    lst = STATS.setdefault(model, [])
    lst.append(item)
    del lst[:-30]


def speed_summary() -> dict[str, Any]:
    """Moyennes des dernières réponses : chargement, lecture du prompt, vitesse d'écriture."""
    out = {}
    for model, items in STATS.items():
        real = [i for i in items if i["kind"] != "warmup"]
        chat_items = real or items[-1:]           # préchauffage seul : affiché comme tel
        gen_t = sum(i["gen_tokens"] for i in real)
        gen_ms = sum(i["gen_ms"] for i in real)
        last = chat_items[-1]
        out[model] = {"answers": len(real), "tokens_per_s": round(gen_t / gen_ms * 1000, 1) if gen_ms else None,
                      "last": last, "reloads": sum(1 for i in real if i["load_ms"] > 3000),
                      "avg_prompt_ms": round(sum(i["prompt_ms"] for i in chat_items) / len(chat_items)),
                      "ctx": _st()["ctx"].get(model)}
    return out


_PROFILES: dict[str, dict[str, bool]] = {}


async def profile(model: str) -> dict[str, bool]:
    """Comment le modèle peut réutiliser son calcul d'une question à l'autre :
    - recurrent : modèle hybride (Mamba / SSM : granite4-h, qwen3.5, qwen3-next…). Il ne reprend son calcul que si
      le nouveau prompt PROLONGE exactement le précédent : chaque nouvelle conversation relit tout ;
    - tools_last : le modèle range la liste des outils dans le DERNIER message (Llama 3.x) : elle est relue à
      chaque question.
    Dans ces deux cas, un prompt plus court (mode léger) fait gagner beaucoup de temps sur un petit processeur."""
    if model in _PROFILES:
        return _PROFILES[model]
    try:
        info = await show_model(model)
    except OllamaError:
        return {"recurrent": False, "tools_last": False}
    keys = " ".join((info.get("model_info") or {}).keys())
    prof = {"recurrent": bool(re.search(r"\.(ssm|mamba|shortconv|rwkv|linear_attn)", keys)),
            "tools_last": "$.Tools $last" in (info.get("template") or "")}
    _PROFILES[model] = prof
    return prof


async def light_mode(model: str) -> bool:
    mode = config.data.get("light_tools", "auto")
    if mode in (True, "on"):
        return True
    if mode in (False, "off"):
        return False
    prof = await profile(model)
    return prof["recurrent"] or prof["tools_last"]


def _options(model: str, options: dict | None) -> dict:
    opts = {**config.data.get("options", {}), **(options or {})}
    opts["num_ctx"] = context_for(model, (options or {}).get("num_ctx"))
    return opts


async def warmup(messages: list[dict], tools: list[dict] | None = None, model: str | None = None,
                 num_ctx: int | None = None) -> dict:
    """Charge le modèle et calcule à l'avance le début du prompt (consignes + outils) : la première vraie question
    n'a plus qu'à lire ses quelques mots. Ollama réutilise ce début tant qu'il ne change pas."""
    model = model or config.data["model"]
    payload: dict[str, Any] = {"model": model, "messages": messages, "stream": False,
                               "keep_alive": config.data.get("keep_alive", "10m"),
                               "options": {**_options(model, {"num_ctx": num_ctx} if num_ctx else None),
                                           "num_predict": 1}}
    if tools:
        payload["tools"] = tools
    if config.data.get("think") is not None:
        payload["think"] = think_value(model, config.data["think"])
    try:
        res = await _request("POST", "/api/chat", timeout=900, json=payload)
    except OllamaError as e:
        if "does not support" not in str(e):
            raise
        payload.pop("think", None)
        if "tools" in str(e):
            payload.pop("tools", None)
        res = await _request("POST", "/api/chat", timeout=900, json=payload)
    _record(model, res, "warmup")
    return res


def _base() -> str:
    return config.data.get("ollama_url", "http://127.0.0.1:11434").rstrip("/")


async def _request(method: str, path: str, timeout: float = 30, **kw) -> Any:
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            r = await client.request(method, _base() + path, **kw)
    except httpx.HTTPError as e:
        raise OllamaError(f"Ollama injoignable ({_base()}) : {e}") from e
    if r.status_code >= 400:
        try:
            msg = r.json().get("error", r.text)
        except Exception:
            msg = r.text
        raise OllamaError(msg)
    return r.json() if r.content else {}


async def version() -> str | None:
    try:
        return (await _request("GET", "/api/version", timeout=5)).get("version")
    except OllamaError:
        return None


async def list_models() -> list[dict[str, Any]]:
    return (await _request("GET", "/api/tags")).get("models", [])


async def running_models() -> list[dict[str, Any]]:
    return (await _request("GET", "/api/ps")).get("models", [])


async def show_model(name: str) -> dict[str, Any]:
    return await _request("POST", "/api/show", json={"model": name})


async def delete_model(name: str) -> None:
    await _request("DELETE", "/api/delete", json={"model": name})


async def create_model(name: str, base: str, system: str | None, parameters: dict[str, Any]) -> AsyncIterator[dict]:
    payload: dict[str, Any] = {"model": name, "from": base, "stream": True}
    if system:
        payload["system"] = system
    if parameters:
        payload["parameters"] = parameters
    async for item in _stream("/api/create", payload):
        yield item


async def pull_model(name: str) -> AsyncIterator[dict]:
    async for item in _stream("/api/pull", {"model": name, "stream": True}):
        yield item


async def _stream(path: str, payload: dict) -> AsyncIterator[dict]:
    try:
        async with httpx.AsyncClient(timeout=None) as client:
            async with client.stream("POST", _base() + path, json=payload) as r:
                if r.status_code >= 400:
                    body = await r.aread()
                    raise OllamaError(body.decode(errors="replace"))
                async for line in r.aiter_lines():
                    if line.strip():
                        yield json.loads(line)
    except httpx.HTTPError as e:
        raise OllamaError(f"Ollama injoignable : {e}") from e


async def chat(messages: list[dict], tools: list[dict] | None = None, model: str | None = None,
               options: dict | None = None, fmt: dict | str | None = None,
               think: bool | None = None) -> dict[str, Any]:
    """Appel non streamé à /api/chat. Renvoie la réponse brute d'Ollama."""
    payload: dict[str, Any] = {
        "model": model or config.data["model"],
        "messages": messages,
        "stream": False,
        "keep_alive": config.data.get("keep_alive", "10m"),
        "options": _options(model or config.data["model"], options),
    }
    if tools:
        payload["tools"] = tools
    if fmt:
        payload["format"] = fmt          # sortie structurée : JSON conforme au schéma
    if think is not None:                # forcé par l'appelant (ex. extraction en masse : pas de réflexion)
        payload["think"] = think_value(payload["model"], think)
    elif config.data.get("think") is not None:
        payload["think"] = think_value(payload["model"], config.data["think"])
    try:
        res = await _request("POST", "/api/chat", timeout=600, json=payload)
    except OllamaError as e:
        msg = str(e)
        if "does not support thinking" in msg and "think" in payload:
            payload.pop("think")
            res = await _retry(payload)
        elif tools and "does not support tools" in msg:
            payload.pop("tools")
            res = await _retry(payload)
        elif tools and _bad_tool_call(msg):
            # petit modèle : appel d'outil mal écrit, illisible pour Ollama → un nouvel essai, plus sage
            payload["options"] = {**payload["options"], "temperature": 0.2}
            res = await _request("POST", "/api/chat", timeout=600, json=payload)
        else:
            raise
    _record(payload["model"], res, "chat")
    return res


async def chat_stream(messages: list[dict], tools: list[dict] | None = None, model: str | None = None,
                      options: dict | None = None, think: bool | None = None, on_delta=None) -> dict[str, Any]:
    """Comme chat(), mais en flux : on_delta(kind, texte) reçoit la réflexion (« think ») et la réponse (« text »)
    au fil de l'écriture. Renvoie la même forme que chat() : message complet (contenu, réflexion, appels d'outils)."""
    payload: dict[str, Any] = {
        "model": model or config.data["model"], "messages": messages, "stream": True,
        "keep_alive": config.data.get("keep_alive", "10m"),
        "options": _options(model or config.data["model"], options),
    }
    if tools:
        payload["tools"] = tools
    if think is not None:
        payload["think"] = think_value(payload["model"], think)
    for attempt in range(3):
        content, thinking, calls, last = [], [], [], {}
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(600, connect=10)) as client:
                async with client.stream("POST", _base() + "/api/chat", json=payload) as r:
                    if r.status_code >= 400:
                        body = (await r.aread()).decode("utf-8", "replace")
                        try:
                            msg = json.loads(body).get("error", body)
                        except ValueError:
                            msg = body
                        raise OllamaError(msg)
                    async for line in r.aiter_lines():
                        if not line.strip():
                            continue
                        chunk = json.loads(line)
                        if chunk.get("error"):
                            raise OllamaError(chunk["error"])
                        m = chunk.get("message") or {}
                        if m.get("thinking"):
                            thinking.append(m["thinking"])
                            if on_delta:
                                await on_delta("think", m["thinking"])
                        if m.get("content"):
                            content.append(m["content"])
                            if on_delta:
                                await on_delta("text", m["content"])
                        if m.get("tool_calls"):
                            calls.extend(m["tool_calls"])
                        if chunk.get("done"):
                            last = chunk
        except httpx.HTTPError as e:
            raise OllamaError(f"Ollama injoignable ({_base()}) : {e}") from e
        except OllamaError as e:
            msg = str(e)
            if attempt < 2 and "does not support thinking" in msg and "think" in payload:
                payload.pop("think")
                continue
            if attempt < 2 and "does not support tools" in msg and "tools" in payload:
                payload.pop("tools")
                continue
            if attempt < 2 and "tools" in payload and _bad_tool_call(msg):
                payload["options"] = {**payload["options"], "temperature": 0.2}
                if on_delta:
                    await on_delta("text", "\n")
                continue
            raise
        message = {"role": "assistant", "content": "".join(content)}
        if thinking:
            message["thinking"] = "".join(thinking)
        if calls:
            message["tool_calls"] = calls
        _record(payload["model"], last, "stream")
        return {**{k: v for k, v in last.items() if k != "message"}, "message": message,
                "model": last.get("model", payload["model"])}
    raise OllamaError("Réponse impossible du modèle.")


def _bad_tool_call(msg: str) -> bool:
    """Erreur d'Ollama en lisant un appel d'outil mal formé (fréquent avec les petits modèles)."""
    low = msg.lower()
    return any(k in low for k in ("expected element type", "failed to parse", "error parsing tool call",
                                  "unexpected end of json", "invalid character"))


async def _retry(payload: dict[str, Any]) -> dict[str, Any]:
    try:
        return await _request("POST", "/api/chat", timeout=600, json=payload)
    except OllamaError as e:
        if "does not support thinking" in str(e) and "think" in payload:
            payload.pop("think")
            return await _request("POST", "/api/chat", timeout=600, json=payload)
        if "does not support tools" in str(e) and "tools" in payload:
            payload.pop("tools")
            return await _request("POST", "/api/chat", timeout=600, json=payload)
        raise
