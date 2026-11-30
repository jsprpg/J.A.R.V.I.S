"""Client asynchrone pour l'API Ollama."""
from __future__ import annotations

import json
from typing import Any, AsyncIterator

import httpx

from .config import config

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
        "options": {**config.data.get("options", {}), **(options or {})},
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
        return await _request("POST", "/api/chat", timeout=600, json=payload)
    except OllamaError as e:
        msg = str(e)
        if "does not support thinking" in msg and "think" in payload:
            payload.pop("think")
            return await _retry(payload)
        if tools and "does not support tools" in msg:
            payload.pop("tools")
            return await _retry(payload)
        raise


async def chat_stream(messages: list[dict], tools: list[dict] | None = None, model: str | None = None,
                      options: dict | None = None, think: bool | None = None, on_delta=None) -> dict[str, Any]:
    """Comme chat(), mais en flux : on_delta(kind, texte) reçoit la réflexion (« think ») et la réponse (« text »)
    au fil de l'écriture. Renvoie la même forme que chat() : message complet (contenu, réflexion, appels d'outils)."""
    payload: dict[str, Any] = {
        "model": model or config.data["model"], "messages": messages, "stream": True,
        "keep_alive": config.data.get("keep_alive", "10m"),
        "options": {**config.data.get("options", {}), **(options or {})},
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
            raise
        message = {"role": "assistant", "content": "".join(content)}
        if thinking:
            message["thinking"] = "".join(thinking)
        if calls:
            message["tool_calls"] = calls
        return {**{k: v for k, v in last.items() if k != "message"}, "message": message,
                "model": last.get("model", payload["model"])}
    raise OllamaError("Réponse impossible du modèle.")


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
