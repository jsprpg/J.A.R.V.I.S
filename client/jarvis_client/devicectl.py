"""Applications du PC pilotées par Jarvis : ouvrir une appli installée, lister les applis, touches multimédia
(pause, suivant, volume), et ouvrir les liens d'applications (Maps, YouTube Music, Spotify, mailto:, tel:…).

Les applis viennent du menu Démarrer (Get-StartApps : programmes classiques ET applis du Microsoft Store), ouvertes
par « shell:AppsFolder\\<identifiant> » comme le ferait l'utilisateur. Rien n'est envoyé ni acheté : les liens de
message ou d'appel ouvrent seulement l'appli concernée, pré-remplie.
"""
from __future__ import annotations

import ctypes
import difflib
import json
import logging
import os
import subprocess
import sys
import time
import unicodedata
import webbrowser

log = logging.getLogger("jarvis.apps")

# mêmes définitions que le serveur (apps.DEVICE_TOOLS) : le logiciel les déclare dans client_tools
TOOLS = [
    {"type": "function", "function": {
        "name": "device_open_app",
        "description": "Ouvre une application installée sur l'appareil de l'utilisateur, par son nom (ex. « YouTube "
                       "Music », « Spotify », « Calculatrice », « Paramètres », « WhatsApp »).",
        "parameters": {"type": "object", "properties": {"nom": {"type": "string"}}, "required": ["nom"]}}},
    {"type": "function", "function": {
        "name": "device_list_apps",
        "description": "Liste les applications installées sur l'appareil (filtre optionnel par nom).",
        "parameters": {"type": "object", "properties": {"recherche": {"type": "string"}}, "required": []}}},
    {"type": "function", "function": {
        "name": "device_media",
        "description": "Pilote la lecture en cours sur l'appareil (YouTube Music, Spotify, vidéo…) : pause/lecture, "
                       "suivant, précédent, stop, volume.",
        "parameters": {"type": "object", "properties": {
            "action": {"type": "string", "enum": ["lecture_pause", "suivant", "precedent", "stop", "volume_plus",
                                                  "volume_moins", "muet"]},
            "fois": {"type": "integer", "description": "Répéter (ex. volume_plus 5 fois)"}}, "required": ["action"]}}},
]
NAMES = {t["function"]["name"] for t in TOOLS}
LABELS = {"device_open_app": "ouverture d'une appli", "device_list_apps": "applis du PC",
          "device_media": "lecture en cours"}
VK = {"lecture_pause": 0xB3, "suivant": 0xB0, "precedent": 0xB1, "stop": 0xB2, "volume_plus": 0xAF,
      "volume_moins": 0xAE, "muet": 0xAD}
_cache: dict = {"t": 0.0, "apps": []}


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return " ".join(s.replace("-", " ").replace("_", " ").split())


def installed_apps() -> list[dict]:
    """Applis du menu Démarrer : [{name, id}] (mis en cache 5 minutes)."""
    if time.time() - _cache["t"] < 300 and _cache["apps"]:
        return _cache["apps"]
    apps: list[dict] = []
    if sys.platform == "win32":
        try:
            out = subprocess.run(
                ["powershell", "-NoProfile", "-Command",
                 "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-StartApps | Select-Object Name, AppID | "
                 "ConvertTo-Json -Compress"],
                capture_output=True, timeout=30, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            data = json.loads(out.stdout.decode("utf-8", "replace") or "[]")
            if isinstance(data, dict):
                data = [data]
            apps = [{"name": d["Name"], "id": d["AppID"]} for d in data if d.get("Name") and d.get("AppID")]
        except Exception as e:
            log.warning("Liste des applis impossible : %s", e)
    _cache.update(t=time.time(), apps=apps)
    return apps


ALIASES = {"yt music": "youtube music", "ytmusic": "youtube music", "parametres": "parametres", "reglages": "parametres",
           "settings": "parametres", "calculette": "calculatrice", "navigateur": "edge", "explorateur": "explorateur de fichiers",
           "bloc notes": "bloc-notes", "blocnotes": "bloc-notes", "teams": "microsoft teams", "word": "word",
           "excel": "excel", "mail": "outlook"}


def find_app(name: str) -> dict | None:
    want = _norm(name)
    want = _norm(ALIASES.get(want, want))
    apps = installed_apps()
    if not apps or not want:
        return None
    exact = [a for a in apps if _norm(a["name"]) == want]
    if exact:
        return exact[0]
    starts = sorted((a for a in apps if _norm(a["name"]).startswith(want)), key=lambda a: len(a["name"]))
    if starts:
        return starts[0]
    contains = sorted((a for a in apps if want in _norm(a["name"])), key=lambda a: len(a["name"]))
    if contains:
        return contains[0]
    names = [_norm(a["name"]) for a in apps]
    close = difflib.get_close_matches(want, names, n=1, cutoff=0.72)
    return apps[names.index(close[0])] if close else None


def open_app(name: str) -> str:
    app = find_app(name)
    if not app:
        sugg = difflib.get_close_matches(_norm(name), [_norm(a["name"]) for a in installed_apps()], n=5, cutoff=0.4)
        return (f"Application « {name} » introuvable sur ce PC." +
                (f" Proches : {', '.join(sugg)}." if sugg else " Elle n'est peut-être pas installée : propose le site web."))
    try:
        subprocess.Popen(["explorer.exe", f"shell:AppsFolder\\{app['id']}"],
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError as e:
        return f"Ouverture de « {app['name']} » impossible : {e}"
    return f"« {app['name']} » est ouvert sur le PC."


def list_apps(query: str = "") -> str:
    q = _norm(query)
    names = sorted({a["name"] for a in installed_apps() if not q or q in _norm(a["name"])}, key=str.lower)
    if not names:
        return "Aucune application trouvée."
    return f"{len(names)} application(s) : " + ", ".join(names[:150])


def media(action: str, times: int = 1) -> str:
    vk = VK.get(str(action))
    if vk is None:
        return f"Action inconnue : {action}"
    if sys.platform != "win32":
        return "Contrôle multimédia disponible sous Windows seulement."
    times = max(1, min(int(times or 1), 25))
    user32 = ctypes.windll.user32
    for _ in range(times):
        user32.keybd_event(vk, 0, 0, 0)                     # touche enfoncée
        user32.keybd_event(vk, 0, 2, 0)                     # relâchée (KEYEVENTF_KEYUP)
        time.sleep(0.04)
    what = {"lecture_pause": "Lecture / pause", "suivant": "Morceau suivant", "precedent": "Morceau précédent",
            "stop": "Lecture arrêtée", "volume_plus": "Volume monté", "volume_moins": "Volume baissé",
            "muet": "Son coupé / rétabli"}[action]
    return what + (f" ({times} crans)" if times > 1 and action.startswith("volume") else "") + "."


def open_link(url: str, fallback: str = "") -> bool:
    """Ouvre un lien d'application (https, spotify:, mailto:, tel:…) avec l'appli associée de Windows."""
    if not url or url.split(":", 1)[0].lower() in ("file", "javascript", "data", "vbscript", "ms-settings"):
        return False
    try:
        if sys.platform == "win32":
            os.startfile(url)                                 # noqa: S606 — appli associée au protocole
        else:
            webbrowser.open(url)
        return True
    except OSError:
        if fallback:
            webbrowser.open(fallback)
            return True
        return False


def call(name: str, args: dict) -> str:
    try:
        if name == "device_open_app":
            return open_app(str(args.get("nom") or ""))
        if name == "device_list_apps":
            return list_apps(str(args.get("recherche") or ""))
        if name == "device_media":
            return media(str(args.get("action") or ""), int(args.get("fois") or 1))
    except Exception as e:
        log.exception("Outil %s", name)
        return f"Erreur : {e}"
    return f"Outil inconnu : {name}"
