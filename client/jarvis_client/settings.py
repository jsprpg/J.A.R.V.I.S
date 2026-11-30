"""Réglages du client, stockés dans %APPDATA%\\Jarvis\\client.json."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

APP_DIR = Path(os.environ.get("APPDATA", Path.home())) / "Jarvis"
SETTINGS_PATH = APP_DIR / "client.json"

DEFAULTS = {
    "server_url": "http://127.0.0.1:8765",
    "token": "",
    "wake_enabled": True,
    "wake_threshold": 0.5,
    "follow_up": True,            # réécoute quelques secondes après une réponse, sans mot d'activation
    "barge_in": True,             # « Hey Jarvis » pendant qu'il parle : il se tait et écoute
    "input_device": None,         # index sounddevice (None = périphérique par défaut)
    "voice_engine": "server",     # server (Piper) | local (voix Windows)
    "local_voice": "",
    "local_rate": 0,
    "chime": True,
    "always_on_top": False,
    "start_minimized": False,
    "blender_enabled": True,      # Jarvis peut piloter Blender (outils blender_*)
    "blender_path": "",           # vide = détection automatique
    "blender_python": False,      # option avancée : code Python bpy écrit par Jarvis
}


def resource_path(*parts: str) -> Path:
    """Chemin d'une ressource embarquée (fonctionne aussi dans l'exe PyInstaller)."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return base.joinpath(*parts)


def load() -> dict:
    data = dict(DEFAULTS)
    if SETTINGS_PATH.exists():
        try:
            data.update(json.loads(SETTINGS_PATH.read_text(encoding="utf-8")))
        except ValueError:
            pass
    return data


def save(data: dict) -> None:
    APP_DIR.mkdir(parents=True, exist_ok=True)
    clean = {k: data.get(k, v) for k, v in DEFAULTS.items()}
    SETTINGS_PATH.write_text(json.dumps(clean, indent=2, ensure_ascii=False), encoding="utf-8")
