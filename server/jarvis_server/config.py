"""Configuration persistante de Jarvis (data/config.json)."""
from __future__ import annotations

import copy
import json
import os
import secrets
import threading
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("JARVIS_DATA", BASE_DIR.parent / "data")).resolve()
CONFIG_PATH = DATA_DIR / "config.json"

DEFAULT_SYSTEM_PROMPT = (
    "Tu es {name}, un assistant IA personnel inspiré de J.A.R.V.I.S. "
    "Tu réponds en {language_name}, de façon concise, précise et avec une pointe d'élégance britannique. "
    "Tes réponses peuvent être lues à voix haute : évite le markdown, les listes longues et les émojis "
    "sauf si on te le demande. Quand une action nécessite un outil (envoyer un message, lire des e-mails, "
    "domotique, statistiques), utilise l'outil approprié plutôt que d'inventer un résultat."
)

DEFAULTS: dict[str, Any] = {
    "assistant_name": "Jarvis",
    "language": "fr",
    "host": "0.0.0.0",
    "port": 8765,
    "panel_enabled": True,
    "public_url": "",
    "oauth_apps": {},
    "ollama_url": "http://127.0.0.1:11434",
    "model": "llama3.1:8b",
    "system_prompt": DEFAULT_SYSTEM_PROMPT,
    "keep_alive": "30m",
    "think": None,
    "tools_enabled": True,
    # vitesse (petites machines) : réponses instantanées sans IA pour les ordres simples, modèle préchauffé au
    # démarrage, taille de contexte fixe par modèle (un changement de num_ctx fait recharger le modèle)
    "fast_intents": True,
    "weather_city": "",         # ville par défaut de la météo instantanée (vide : sans ville dite, l'IA répond)
    "warmup": True,
    "fixed_ctx": True,
    "light_tools": "auto",      # mode léger : auto (modèles hybrides, Llama 3), on, off
    "history_turns": 10,
    "options": {
        "temperature": 0.7,
        "top_p": 0.9,
        "num_ctx": 8192,
        "repeat_penalty": 1.1,
    },
    "stt": {
        "enabled": True,
        "model": "small",
        "device": "auto",
        "compute_type": "int8",
    },
    "tts": {
        "enabled": True,
        "voice": "piper:fr_FR-siwis-medium",
        "fallback_voice": "piper:fr_FR-siwis-medium",
        "rate": 1.0,
        "pitch": 0,
    },
    "reports": {
        "enabled": True,
        "hour": 23,
        "minute": 55,
        "llm_summary": True,
        "send_to": [],
        "last_auto": "",
    },
    "mail_digest": {
        "enabled": True,
        "hour": 2,
        "minute": 0,
        "poll_minutes": 2,
        "send": True,
        "send_to": None,          # None = chaque boîte reçoit son propre rapport
        "accounts": [],           # vide = toutes les boîtes connectées
        "last_sent": "",
    },
    "timers": {
        "notify": [],                 # intégrations prévenues quand un minuteur sonne (Discord, Telegram…)
    },
    "memory_auto": {                  # mémoire automatique : faits durables retenus seuls après les conversations
        "enabled": True,
        "idle_minutes": 3,            # relecture seulement après ce temps sans question (jamais pendant une conversation)
    },
    "initiatives": {
        "briefing": {                 # briefing du matin, annoncé sur le PC et le téléphone
            "enabled": False,
            "time": "07:30",
            "days": [0, 1, 2, 3, 4, 5, 6],   # 0 = lundi
            "city": "",               # ville pour la météo (vide = pas de météo)
            "last_auto": "",
        },
    },
    "code": {                         # unité de code : projets dans data/code/
        "model": "",                  # vide = modèle de Jarvis
        "exec_timeout": 60,           # durée maximale d'une commande (l'exécution s'active projet par projet)
        "max_rounds": 40,
        "think": True,                # réflexion du modèle, affichée en direct dans le Studio (plus lent)
    },
    "studio3d": {                     # unité 3D : Blender sans écran sur le serveur
        "enabled": True,
        "model": "",                  # IA 3D dédiée ; vide = modèle de Jarvis
        "blender_path": "",           # vide = détection (/opt/blender, Program Files, PATH)
        "auto_install": True,         # Blender absent : téléchargé tout seul (data/blender)
        "preview_engine": "workbench",  # aperçu en direct : workbench (rapide) ; repli automatique sur cycles
        "allow_python": False,        # scripts bpy écrits par l'IA (bac à sable limité)
        "max_rounds": 30,
        "think": False,
    },
    "updates": {
        "repo": "https://github.com/jsprpg/J.A.R.V.I.S",   # source si l'installation n'est pas un dépôt git
        "branch": "main",
        "auto_check": True,               # vérifie (au plus toutes les 30 min) à l'ouverture du panel
    },
    "web": {                          # recherche sur internet, libre et sans compte
        "enabled": True,
        "engines": ["searxng", "duckduckgo", "bing", "wikipedia"],   # ordre d'essai
        "searxng_url": "",            # instance SearXNG (ex. http://127.0.0.1:8888) ; vide = non utilisée
        "region": "fr-fr",
        "safesearch": "moderate",     # off / moderate / strict
        "read_pages": 3,              # pages trouvées lues directement (0 = extraits seulement)
        "page_chars": 3000,
    },
    "browser": {                      # navigateur piloté par l'IA (Chromium sans écran, si Playwright est installé)
        "enabled": True,
        "auto_install": True,         # Chromium absent : téléchargé tout seul (python -m playwright install chromium)
        "max_sessions": 3,            # une session par conversation ou tâche ; la plus ancienne est fermée au-delà
        "idle_minutes": 10,           # session fermée après ce temps sans action
        "page_chars": 3500,           # texte de page montré au modèle par partie
    },
    "files": {
        "vision_model": "",           # vide = modèle de conversation s'il voit les images, sinon le plus léger
        "embed_model": "nomic-embed-text",
        "max_upload_mb": 2000,
        "max_url_mb": 300,
        "max_media_minutes": 180,
        "video_frames": 12,           # images clés analysées par vidéo (0 = transcription seule)
        "max_ocr_pages": 40,          # pages scannées lues par le modèle de vision
        "max_sheet_rows": 5000,
        "keep_originals_mb": 200,     # au-delà, l'original est supprimé après lecture (le contenu reste)
        "transcribe_language": "",    # vide = détection automatique de la langue
        "url_wait_seconds": 150,
        "allow_private_urls": False,
        "folders": [],                # dossiers du serveur que Jarvis peut lire (vide = aucun)
    },
    "auth": {
        "password_hash": "",
        "secret": "",
        "api_tokens": [],
    },
    "integrations": [],
}

LANGUAGE_NAMES = {"fr": "français", "en": "English", "es": "español", "de": "Deutsch", "it": "italiano"}


def _deep_merge(base: dict, override: dict) -> dict:
    out = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = value
    return out


class Config:
    """Accès thread-safe à la configuration JSON."""

    def __init__(self, path: Path = CONFIG_PATH):
        self.path = path
        self._lock = threading.RLock()
        self._data: dict[str, Any] = {}
        self.load()

    def load(self) -> None:
        with self._lock:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            raw: dict[str, Any] = {}
            if self.path.exists():
                raw = json.loads(self.path.read_text(encoding="utf-8") or "{}")
            self._data = _deep_merge(DEFAULTS, raw)
            if not self._data["auth"]["secret"]:
                self._data["auth"]["secret"] = secrets.token_hex(32)
                self.save()

    def save(self) -> None:
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._data, indent=2, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, self.path)
            try:
                os.chmod(self.path, 0o600)
            except OSError:
                pass

    @property
    def data(self) -> dict[str, Any]:
        return self._data

    def get(self, key: str, default: Any = None) -> Any:
        with self._lock:
            return copy.deepcopy(self._data.get(key, default))

    def update(self, patch: dict[str, Any]) -> None:
        with self._lock:
            self._data = _deep_merge(self._data, patch)
            self.save()

    def set(self, key: str, value: Any) -> None:
        with self._lock:
            self._data[key] = value
            self.save()

    def system_prompt(self) -> str:
        lang = self._data.get("language", "fr")
        return self._data.get("system_prompt", DEFAULT_SYSTEM_PROMPT).replace(
            "{name}", self._data.get("assistant_name", "Jarvis")
        ).replace("{language_name}", LANGUAGE_NAMES.get(lang, lang))


config = Config()
