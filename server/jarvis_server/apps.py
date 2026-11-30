"""Applications externes : Jarvis agit avec les applis du PC ou du téléphone (YouTube Music, Google Maps, Waze,
Spotify, téléphone, SMS, WhatsApp, e-mail…).

Deux familles d'outils :
- app_action (ici, sur le serveur) : construit le lien profond du service (itinéraire, musique, recherche…) ; le
  logiciel PC ou l'appli Android l'ouvre dans la bonne application à la fin de la réponse (action « launch »).
- device_open_app, device_list_apps, device_media : exécutés par l'appareil lui-même (outils déclarés par le
  client), avec un résultat renvoyé au modèle — ouvrir n'importe quelle appli installée, piloter la lecture.
  Le logiciel PC déclare en plus device_screenshot (regarder l'écran sur demande : la capture est montrée au modèle)
  et device_file_* (chercher, lister, ouvrir, renommer, déplacer, mettre à la Corbeille les fichiers de
  l'utilisateur, avec son accord à l'écran) : définis dans client/jarvis_client (devicectl.py, fileops.py), pas ici,
  car l'appli Android ne les exécute pas.

Sécurité : un appel, un SMS, un WhatsApp ou un e-mail est seulement PRÉPARÉ (numéroteur ou message pré-rempli) :
c'est l'utilisateur qui appuie sur Appeler / Envoyer.
"""
from __future__ import annotations

import asyncio
import re
from typing import Any
from urllib.parse import quote, quote_plus

SOURCES = ("client", "mobile")
SERVICES = ["maps", "waze", "youtube_music", "youtube", "spotify", "deezer", "netflix", "telephone", "sms", "whatsapp",
            "email", "web"]

TOOLS = [
    {"type": "function", "function": {
        "name": "app_action",
        "description": "Agit avec une application du PC ou du téléphone de l'utilisateur : itinéraire ou lieu dans "
                       "Google Maps / Waze, musique dans YouTube Music / Spotify / Deezer, recherche Netflix, "
                       "préparer un appel, un SMS, un WhatsApp ou un e-mail (l'utilisateur appuie lui-même sur "
                       "Appeler / Envoyer), ouvrir un site. Pour ouvrir une appli sans action précise : "
                       "device_open_app.",
        "parameters": {"type": "object", "properties": {
            "service": {"type": "string", "enum": SERVICES},
            "action": {"type": "string", "enum": ["itineraire", "rechercher", "jouer", "composer", "ecrire", "ouvrir"],
                       "description": "itineraire (maps, waze), rechercher, jouer (musique : lance le 1er résultat), "
                                      "composer (téléphone), ecrire (sms, whatsapp, email), ouvrir (web)"},
            "cible": {"type": "string", "description": "Destination, lieu, titre / artiste, numéro de téléphone, "
                                                       "adresse e-mail ou URL selon le service"},
            "texte": {"type": "string", "description": "Message pré-rempli (sms, whatsapp, email)"},
            "sujet": {"type": "string", "description": "Objet de l'e-mail"},
            "mode": {"type": "string", "enum": ["voiture", "pied", "velo", "transports"],
                     "description": "Mode de transport de l'itinéraire (défaut voiture)"},
        }, "required": ["service", "cible"]}}},
]
TOOL_NAMES = {t["function"]["name"] for t in TOOLS}

# Outils exécutés par l'appareil (déclarés par le logiciel PC et l'appli Android dans client_tools)
DEVICE_TOOLS = [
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


def available(source: str | None) -> bool:
    return source in SOURCES


def _digits(phone: str) -> str:
    p = re.sub(r"[^\d+]", "", phone or "")
    if p.startswith("00"):
        p = "+" + p[2:]
    if p.startswith("0") and len(p) == 10:              # numéro français : 06… → +336…
        p = "+33" + p[1:]
    return p


def _yt_first(query: str) -> tuple[str, str]:
    import yt_dlp
    from . import files as fileslib
    with yt_dlp.YoutubeDL(fileslib._yt_opts(skip_download=True, extract_flat=True)) as y:
        info = y.extract_info(f"ytsearch1:{query}", download=False)
    entries = [e for e in (info or {}).get("entries") or [] if e and e.get("id")]
    if not entries:
        raise ValueError("aucun résultat")
    return entries[0]["id"], entries[0].get("title") or query


async def build(args: dict[str, Any], source: str) -> dict[str, Any]:
    """Construit l'action « launch » : {url, fallback, label} ; lève ValueError si impossible."""
    svc = str(args.get("service") or "").lower().replace(" ", "_").replace("-", "_")
    act = str(args.get("action") or "").lower()
    target = str(args.get("cible") or "").strip()
    text = str(args.get("texte") or "").strip()
    q = quote_plus(target)
    mobile = source == "mobile"
    if svc in ("maps", "google_maps"):
        if act == "itineraire" or (not act and target):
            mode = {"pied": "walking", "velo": "bicycling", "transports": "transit"}.get(str(args.get("mode")), "driving")
            url = f"https://www.google.com/maps/dir/?api=1&destination={q}&travelmode={mode}"
            if mobile:
                url += "&dir_action=navigate"
            return {"url": url, "label": f"Itinéraire vers {target} (Google Maps)"}
        return {"url": f"https://www.google.com/maps/search/?api=1&query={q}", "label": f"{target} sur Google Maps"}
    if svc == "waze":
        return {"url": f"https://waze.com/ul?q={q}&navigate=yes", "label": f"Itinéraire Waze vers {target}"}
    if svc in ("youtube_music", "ytmusic", "music"):
        if act == "jouer":
            vid, title = await asyncio.to_thread(_yt_first, target)
            return {"url": f"https://music.youtube.com/watch?v={vid}", "label": f"« {title} » sur YouTube Music"}
        return {"url": f"https://music.youtube.com/search?q={q}", "label": f"Recherche « {target} » sur YouTube Music"}
    if svc == "youtube":
        if act == "jouer":
            vid, title = await asyncio.to_thread(_yt_first, target)
            return {"url": f"https://www.youtube.com/watch?v={vid}", "label": f"« {title} » sur YouTube"}
        return {"url": f"https://www.youtube.com/results?search_query={q}", "label": f"Recherche YouTube « {target} »"}
    if svc == "spotify":
        return {"url": f"spotify:search:{quote(target)}", "fallback": f"https://open.spotify.com/search/{quote(target)}",
                "label": f"« {target} » sur Spotify"}
    if svc == "deezer":
        return {"url": f"deezer://www.deezer.com/search/{quote(target)}",
                "fallback": f"https://www.deezer.com/search/{quote(target)}", "label": f"« {target} » sur Deezer"}
    if svc == "netflix":
        return {"url": f"https://www.netflix.com/search?q={q}", "label": f"Recherche Netflix « {target} »"}
    if svc in ("telephone", "tel", "appel"):
        num = _digits(target)
        if len(num.lstrip("+")) < 3:
            raise ValueError("numéro de téléphone manquant ou invalide")
        return {"url": f"tel:{num}", "label": f"Numéroteur prêt : {num} (appuyez sur Appeler)"}
    if svc == "sms":
        num = _digits(target)
        return {"url": f"sms:{num}" + (f"?body={quote(text)}" if text else ""),
                "label": f"SMS préparé pour {num or 'un contact'} (appuyez sur Envoyer)"}
    if svc == "whatsapp":
        num = _digits(target).lstrip("+")
        url = f"https://wa.me/{num}" if num else "https://wa.me/"
        return {"url": url + (f"?text={quote(text)}" if text else ""),
                "label": f"WhatsApp préparé{' pour +' + num if num else ''} (appuyez sur Envoyer)"}
    if svc in ("email", "mail"):
        params = []
        if args.get("sujet"):
            params.append("subject=" + quote(str(args["sujet"])))
        if text:
            params.append("body=" + quote(text))
        return {"url": f"mailto:{quote(target, safe='@.+')}" + ("?" + "&".join(params) if params else ""),
                "label": f"E-mail préparé pour {target} (appuyez sur Envoyer)"}
    if svc == "web":
        url = target if re.match(r"^https?://", target) else "https://" + target
        from . import files as fileslib
        await asyncio.to_thread(fileslib._check_public, url)
        return {"url": url, "label": f"Ouverture de {url}"}
    raise ValueError(f"service inconnu : {svc} (services : {', '.join(SERVICES)})")


async def call_tool(name: str, args: dict[str, Any], ctx: dict | None = None, source: str = "api") -> str:
    if name != "app_action":
        return "Outil inconnu."
    if not available(source):
        return "Erreur : cette action n'est possible que depuis le logiciel PC ou l'appli mobile."
    try:
        act = await build(args, source)
    except Exception as e:
        return f"Erreur : {e}"
    if ctx is not None:
        ctx.setdefault("actions", []).append({"type": "launch", **act})
    sensitive = str(args.get("service")) in ("telephone", "sms", "whatsapp", "email")
    return (f"Fait : {act['label']}. L'appli s'ouvre sur l'appareil à la fin de ta réponse."
            + (" Rappelle en une phrase que c'est à l'utilisateur d'appuyer sur Appeler / Envoyer." if sensitive else ""))
