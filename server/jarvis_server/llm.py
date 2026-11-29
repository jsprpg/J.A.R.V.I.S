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
    {"name": "qwen2.5:32b", "size_gb": 20, "ram_gb": 32, "tools": True,
     "desc": "Haut de gamme, GPU 24 Go conseillé."},
    {"name": "llama3.3:70b", "size_gb": 43, "ram_gb": 64, "tools": True,
     "desc": "Qualité maximale, serveur costaud requis."},
]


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
    if think is not None:
        payload["think"] = think        # forcé par l'appelant (ex. extraction en masse : pas de réflexion)
    elif config.data.get("think") is not None:
        payload["think"] = bool(config.data["think"])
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
