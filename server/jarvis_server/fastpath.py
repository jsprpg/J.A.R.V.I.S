"""Réponses instantanées, sans passer par l'IA, pour les ordres courts et sans ambiguïté : heure, date, lecture en
cours (pause, suivant, volume), minuteur, ouvrir une appli, itinéraire, musique.

Sur une petite machine, le modèle met plusieurs secondes (parfois une minute) à lire sa consigne avant d'écrire le
premier mot. Ces ordres-là répondent tout de suite. La phrase doit correspondre ENTIÈREMENT à un ordre connu :
dès qu'elle contient autre chose (« pause puis envoie un message à… »), elle part à l'IA comme avant.
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Awaitable, Callable

from . import apps, timers
from .config import config

JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
        "novembre", "décembre"]
NOMBRES = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8,
           "neuf": 9, "dix": 10}

# formules de politesse autour de l'ordre (« Jarvis, tu peux mettre en pause s'il te plaît ? »)
_PRE = (r"^(?:(?:ok|hey|dis|bon|alors|euh)[\s,]+)*(?:jarvis[\s,]*)?"
        r"(?:(?:est-ce que tu peux|est-ce que tu pourrais|tu peux|tu pourrais|peux-tu|pourrais-tu|"
        r"je veux que tu|je voudrais que tu|merci de)\s+)?")
_POST = r"(?:[\s,]*(?:s'il te pla[iî]t|s'il vous pla[iî]t|stp|svp|merci|jarvis|maintenant|vite))*[\s.!?]*$"


def _full(pattern: str, text: str) -> re.Match | None:
    return re.match(_PRE + "(?:" + pattern + ")" + _POST, text, re.I)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("’", "'")).strip()


def _count(word: str | None, default: int) -> int:
    if not word:
        return default
    word = word.strip()
    if word.isdigit():
        return max(1, min(int(word), 25))
    return NOMBRES.get(word, default)


ClientCall = Callable[[str, dict], Awaitable[Any]]

MEDIA = [
    # (motif, action, réponse)
    (r"(?:mets|met) (?:la musique |la lecture |la vid[ée]o |le son )?en pause|pause(?: la musique| la lecture)?",
     "lecture_pause", "En pause."),
    (r"(?:reprends|reprend|relance|remets|continue)(?: la musique| la lecture| la vid[ée]o)?|lecture|play",
     "lecture_pause", "Lecture reprise."),
    (r"(?:arr[êe]te|stoppe|stop) (?:la musique|la lecture)", "stop", "Lecture arrêtée."),
    (r"(?:(?:passe|mets|met|joue)(?: [àa])? )?(?:la |le )?(?:musique|chanson|morceau|titre|piste|vid[ée]o) suivante?"
     r"|suivante?|(?:passe|zappe)(?: (?:la|cette) (?:musique|chanson)| (?:le|ce) (?:morceau|titre))?",
     "suivant", "Morceau suivant."),
    (r"(?:(?:remets|mets|met|joue|reviens [àa])(?: [àa])? )?(?:la |le )?(?:musique|chanson|morceau|titre|piste) "
     r"pr[ée]c[ée]dente?|pr[ée]c[ée]dente?", "precedent", "Morceau précédent."),
    (r"(?:coupe|enl[eè]ve) le son|(?:mets|met) (?:le )?(?:son )?en sourdine|mute|"
     r"(?:remets|r[ée]active) le son", "muet", "C'est fait."),
]
VOL = (r"(?P<dir>monte|augmente|hausse|baisse|diminue|descends)(?: un peu| beaucoup)? (?:le son|le volume|la musique)"
       r"(?: un peu| beaucoup)?(?: de (?P<n>\d+|un|une|deux|trois|quatre|cinq|six|sept|huit|neuf|dix) ?(?:crans?|"
       r"niveaux?|fois|coups?))?|(?P<dir2>plus|moins) fort")

TIME_RE = (r"quelle heure (?:est-il|il est|est il)|il est quelle heure|tu as l'heure|t'as l'heure|"
           r"donne(?:-moi| moi)? l'heure|l'heure")
DATE_RE = (r"(?:quel jour|quelle date) (?:sommes-nous|sommes nous|on est|est-on|nous sommes|est-ce|c'est|"
           r"on a)(?: aujourd'hui)?|on est (?:quel jour|le combien)(?: aujourd'hui)?|"
           r"(?:c'est )?quoi la date(?: aujourd'hui| d'aujourd'hui)?|quelle est la date(?: aujourd'hui| d'aujourd'hui)?|"
           r"(?:la )?date d'aujourd'hui")
TIMER_RE = (r"(?:(?:mets|met|lance|programme|d[ée]marre|cr[ée]e|r[èe]gle)(?:-moi| moi)? )?(?:un |le )?"
            r"(?:minuteur|chrono|chronom[eè]tre|timer|compte [àa] rebours) (?:de |d'|pour |sur )?"
            r"(?P<d>\d+ ?(?:h|heures?|min|minutes?|mn|s|sec|secondes?)(?: ?(?:et )?\d+ ?(?:min|minutes?|mn|s|sec|"
            r"secondes?)?)?(?: et demie?)?)")
APP_RE = (r"(?:ouvre|ouvrir|lance|lancer|d[ée]marre)(?:-moi| moi)? (?:l'appli(?:cation)?|l'app|l'application) "
          r"(?P<n>[\w' .+-]{2,40}?)")
MAPS_RE = (r"(?:(?:donne|montre|lance|fais|ouvre)(?:-moi| moi)? )?(?:l'|un )?(?:itin[ée]raire|chemin|trajet|route)"
           r"(?P<mode0> en voiture| [àa] pied| [àa] v[ée]lo| en v[ée]lo| en transports?(?: en commun)?)? "
           r"(?:pour aller (?:[àa]|au|aux|chez)|jusqu'[àa]|vers|pour|chez|[àa]|au|aux) (?P<dest>.{2,80}?)"
           r"(?P<mode> en voiture| [àa] pied| [àa] v[ée]lo| en v[ée]lo| en transports?(?: en commun)?)?"
           r"(?: (?:avec|sur|dans) (?P<app>google maps|maps|waze))?|"
           r"(?:emm[eè]ne|conduis|guide)(?:-moi| moi) (?:vers |jusqu'[àa] |[àa] |au |aux )?(?P<dest2>.{2,80}?)"
           r"(?P<mode2> en voiture| [àa] pied| [àa] v[ée]lo| en v[ée]lo| en transports?(?: en commun)?)?"
           r"(?: (?:avec|sur|dans) (?P<app2>google maps|maps|waze))?")
MUSIC_RE = (r"(?:mets|met|joue|lance)(?:-moi| moi)? (?P<q>.{2,80}?) (?:sur|dans|avec) "
            r"(?P<svc>youtube music|yt music|spotify|deezer)")


def _mode(word: str | None) -> str:
    w = (word or "").strip().lower()
    if "pied" in w:
        return "pied"
    if "lo" in w:                              # vélo / velo
        return "velo"
    if "transport" in w:
        return "transports"
    return "voiture"


def _failed(res: str) -> bool:
    """Le PC ou le téléphone n'a pas pu exécuter l'ordre (appli absente, outil indisponible…)."""
    return bool(re.match(r"\s*(erreur|action inconnue|contr[ôo]le multim[ée]dia disponible|outil)", res.lower()))


def _result(reply: str, tool: str | None = None) -> dict[str, Any]:
    return {"reply": reply, "tools_used": [tool] if tool else []}


async def answer(text: str, source: str, ctx: dict[str, Any], client_names: list[str] | None = None,
                 client_call: ClientCall | None = None, with_tools: bool = True) -> dict[str, Any] | None:
    """Réponse immédiate si la phrase est un ordre simple connu ; sinon None (la demande va à l'IA)."""
    if not config.data.get("fast_intents", True):
        return None
    t = _norm(text)
    if len(t) > 140 or "\n" in text:
        return None
    now = datetime.now()
    if _full(TIME_RE, t):
        return _result(f"Il est {now.hour} h {now.minute:02d}.")
    if _full(DATE_RE, t):
        return _result(f"Nous sommes le {JOURS[now.weekday()]} {now.day} {MOIS[now.month - 1]} {now.year}.")
    if not with_tools:
        return None
    names = set(client_names or [])

    # lecture en cours et volume : exécutés par l'appareil (PC ou téléphone)
    if "device_media" in names and client_call:
        m = _full(VOL, t)
        if m:
            up = (m["dir"] or "").lower() in ("monte", "augmente", "hausse") or (m["dir2"] or "").lower() == "plus"
            n = _count((m["n"] or "").lower(), 5 if "beaucoup" in t.lower() else 2)
            res = str(await client_call("device_media", {"action": "volume_plus" if up else "volume_moins",
                                                         "fois": n}))
            if _failed(res):
                return _result(res, "device_media")
            return _result("Volume augmenté." if up else "Volume baissé.", "device_media")
        for pattern, action, reply in MEDIA:
            if _full(pattern, t):
                res = str(await client_call("device_media", {"action": action}))
                return _result(res if _failed(res) else reply, "device_media")

    m = _full(TIMER_RE, t)
    if m:
        out = await timers.call_tool("timer_create", {"duree": m["d"]}, source)
        if out.startswith("Programmé"):
            return _result(f"Minuteur de {m['d'].strip()} lancé.", "timer_create")
        return None                                     # durée mal comprise : l'IA s'en charge

    if "device_open_app" in names and client_call:
        m = _full(APP_RE, t)
        if m:
            res = str(await client_call("device_open_app", {"nom": m["n"].strip()}))
            name = m["n"].strip()
            if "est ouvert" in res:
                return _result(f"J'ouvre {name}.", "device_open_app")
            return _result(f"Je ne trouve pas l'application {name} sur cet appareil." if "introuvable" in res
                           else res, "device_open_app")

    if apps.available(source):
        m = _full(MAPS_RE, t)
        if m:
            dest = (m["dest"] or m["dest2"] or "").strip(" ,.")
            app = (m["app"] or m["app2"] or "").lower()
            args = {"service": "waze" if "waze" in app else "maps", "action": "itineraire", "cible": dest,
                    "mode": _mode(m["mode0"] or m["mode"] or m["mode2"])}
            out = await apps.call_tool("app_action", args, ctx, source)
            if out.startswith("Fait"):
                return _result(f"Itinéraire vers {dest}, c'est parti.", "app_action")
            return None
        m = _full(MUSIC_RE, t)
        if m:
            svc = m["svc"].lower()
            svc = {"yt music": "youtube_music", "youtube music": "youtube_music"}.get(svc, svc)
            out = await apps.call_tool("app_action", {"service": svc, "action": "jouer", "cible": m["q"].strip()},
                                       ctx, source)
            if out.startswith("Fait"):
                return _result(f"Je lance {m['q'].strip()}.", "app_action")
            return None
    return None
