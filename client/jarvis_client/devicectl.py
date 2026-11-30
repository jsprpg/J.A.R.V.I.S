"""Applications du PC pilotées par Jarvis : ouvrir une appli installée, lister les applis, touches multimédia
(pause, suivant, volume), ouvrir les liens d'applications (Maps, YouTube Music, Spotify, mailto:, tel:…), regarder
l'écran sur demande (capture montrée au modèle) et gérer les fichiers de l'utilisateur (voir fileops.py).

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

from . import fileops

log =logging.getLogger("jarvis.apps")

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
    # propres au logiciel PC (l'appli Android ne les déclare pas) : l'écran, puis les fichiers (fileops.py)
    {"type": "function", "function": {
        "name": "device_screenshot",
        "description": "Regarde l'écran du PC de l'utilisateur : une capture t'est montrée en image pour décrire ce "
                       "qui s'affiche ou l'aider (message d'erreur, réglage, page…). UNIQUEMENT quand il le demande "
                       "(« regarde mon écran », « qu'est-ce qui ne va pas sur mon écran »), jamais de toi-même.",
        "parameters": {"type": "object", "properties": {
            "cible": {"type": "string", "enum": ["ecran", "fenetre"],
                      "description": "ecran (défaut) : écran principal ; fenetre : seulement la fenêtre active"}},
            "required": []}}},
] + fileops.TOOLS
NAMES = {t["function"]["name"] for t in TOOLS}
LABELS = {"device_open_app": "ouverture d'une appli", "device_list_apps": "applis du PC",
          "device_media": "lecture en cours", "device_screenshot": "regarde l'écran", **fileops.LABELS}
VK = {"lecture_pause": 0xB3, "suivant": 0xB0, "precedent": 0xB1, "stop": 0xB2, "volume_plus": 0xAF,
      "volume_moins": 0xAE, "muet": 0xAD}
VOLUME_STEP = 3                  # une touche volume de Windows = 2 % : un cran de Jarvis ≈ 6 %
MAX_PRESSES = 50                 # 50 touches = 100 %
SCREEN_SIDE = 1280               # capture réduite : lisible par le modèle sans alourdir la requête
OWN_TITLE = "J.A.R.V.I.S"        # fenêtre du logiciel lui-même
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
    presses = min(times * VOLUME_STEP, MAX_PRESSES) if action in ("volume_plus", "volume_moins") else times
    user32 = ctypes.windll.user32
    for _ in range(presses):
        user32.keybd_event(vk, 0, 0, 0)                     # touche enfoncée
        user32.keybd_event(vk, 0, 2, 0)                     # relâchée (KEYEVENTF_KEYUP)
        time.sleep(0.04)
    what = {"lecture_pause": "Lecture / pause", "suivant": "Morceau suivant", "precedent": "Morceau précédent",
            "stop": "Lecture arrêtée", "volume_plus": "Volume monté", "volume_moins": "Volume baissé",
            "muet": "Son coupé / rétabli"}[action]
    if action in ("volume_plus", "volume_moins"):
        what += f" de {times} cran{'s' if times > 1 else ''} (≈ {presses * 2} %)"
    return what + "."


def _jpeg_b64(im, side: int = SCREEN_SIDE, quality: int = 80) -> str:
    import base64
    import io
    im = im.convert("RGB")
    im.thumbnail((side, side))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=quality)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _foreground_window() -> tuple[str, tuple[int, int, int, int]] | None:
    """Fenêtre active : (titre, (gauche, haut, droite, bas)) en pixels réels de l'écran, ou None."""
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    set_ctx = getattr(user32, "SetThreadDpiAwarenessContext", None)
    old = None
    if set_ctx:                                       # coordonnées en pixels réels, comme la capture
        set_ctx.restype, set_ctx.argtypes = ctypes.c_void_p, [ctypes.c_void_p]
        old = set_ctx(ctypes.c_void_p(-4))            # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2
    try:
        hwnd = user32.GetForegroundWindow()
        if not hwnd or user32.IsIconic(hwnd):
            return None
        n = user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(hwnd, buf, n + 1)
        rect = wintypes.RECT()
        # cadre visible (sans l'ombre de Windows 10/11), sinon rectangle classique
        if ctypes.windll.dwmapi.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(rect), ctypes.sizeof(rect)) != 0:
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
        return buf.value, (rect.left, rect.top, rect.right, rect.bottom)
    finally:
        if set_ctx and old:
            set_ctx(old)


def screenshot(target: str = "ecran") -> tuple[str, list[str]]:
    """Capture de l'écran principal (ou de la fenêtre active), réduite en JPEG : (texte, [image base64])."""
    if sys.platform != "win32":
        return "Capture d'écran disponible sous Windows seulement.", []
    from PIL import ImageGrab
    what, bbox = "l'écran principal", None
    if target == "fenetre":
        win = _foreground_window()
        if win and win[0] != OWN_TITLE and win[1][2] - win[1][0] > 50 and win[1][3] - win[1][1] > 50:
            what, bbox = f"la fenêtre active « {win[0] or 'sans titre'} »", win[1]
        else:                                         # Jarvis lui-même ou aucune fenêtre : tout l'écran
            what = "l'écran principal (aucune autre fenêtre active)"
    try:
        im = ImageGrab.grab(bbox=bbox, all_screens=bbox is not None)
    except OSError as e:
        return f"Capture d'écran impossible : {e}", []
    w, h = im.size
    return (f"Capture de {what} ({w}×{h} px) : l'image t'est montrée. Réponds d'après ce qu'elle montre "
            "réellement, sans inventer ce qui n'y est pas lisible."), [_jpeg_b64(im)]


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


def run(name: str, args: dict, confirm=None) -> tuple[str, list[str]]:
    """Exécute un outil de l'appareil : (texte pour le modèle, [images JPEG base64]).
    confirm(question, détail) -> bool : accord de l'utilisateur avant de modifier ses fichiers."""
    try:
        if name == "device_open_app":
            return open_app(str(args.get("nom") or "")), []
        if name == "device_list_apps":
            return list_apps(str(args.get("recherche") or "")), []
        if name == "device_media":
            return media(str(args.get("action") or ""), int(args.get("fois") or 1)), []
        if name == "device_screenshot":
            return screenshot(str(args.get("cible") or "ecran"))
        if name in fileops.NAMES:
            return fileops.call(name, args, confirm), []
    except Exception as e:
        log.exception("Outil %s", name)
        return f"Erreur : {e}", []
    return f"Outil inconnu : {name}", []


def call(name: str, args: dict, confirm=None) -> str:
    return run(name, args, confirm)[0]
