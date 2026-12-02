"""Réponses instantanées, sans passer par l'IA, pour les ordres courts et sans ambiguïté : heure, date, calculs
simples, météo, lecture en cours (pause, suivant, volume), minuteurs, alarmes et rappels, ouvrir une appli,
itinéraire, musique.

Sur une petite machine, le modèle met plusieurs secondes (parfois une minute) à lire sa consigne avant d'écrire le
premier mot. Ces ordres-là répondent tout de suite. La phrase doit correspondre ENTIÈREMENT à un ordre connu :
dès qu'elle contient autre chose (« pause puis envoie un message à… »), elle part à l'IA comme avant.
"""
from __future__ import annotations

import ast
import operator
import re
from datetime import datetime, timedelta
from typing import Any, Awaitable, Callable

from . import apps, meteo, timers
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

# ----- musique par genre (recherche YouTube Music) -----------------------------------------------------------------
GENRES = (r"jazz|blues|rock|pop|rap|hip-hop|hip hop|r&b|rnb|soul|funk|disco|reggae|reggaeton|salsa|zouk|afro|"
          r"afrobeat|[ée]lectro|techno|house|dance|m[ée]tal|punk|folk|country|gospel|classique|op[ée]ra|piano|lo-fi|"
          r"lofi|chill|vari[ée]t[ée](?: fran[çc]aise)?|chanson fran[çc]aise|musique fran[çc]aise|k-pop|kpop|ambient|"
          r"musique de no[ëe]l|chansons de no[ëe]l|ann[ée]es (?:60|70|80|90|2000)")
_MVERB = r"(?:mets|met|joue|lance)(?:-moi| moi|-nous| nous)?"
GENRE_RE = (rf"{_MVERB} (?:un peu )?(?:de la|de|une|une petite) (?:bonne )?musique(?: (?P<g1>{GENRES}))?|"
            rf"{_MVERB} (?:un peu )?(?P<art>du |de la |de l'|des |une playlist (?:de |d')?|une radio )"
            rf"(?P<g2>{GENRES})")

# ----- minuteurs, alarmes et rappels -------------------------------------------------------------------------------
T_NOUN = r"minuteurs?|chronos?|chronom[eè]tres?|timers?|comptes? [àa] rebours"
A_NOUN = r"alarmes?|r[ée]veils?"
CANCEL_RE = (r"(?:annule|arr[êe]te|stoppe|stop|supprime|efface|coupe|enl[eè]ve|d[ée]sactive)(?:-moi| moi)? "
             r"(?:(?P<all>tou(?:te)?s (?:les|mes) )|les |mes |le |la |l'|mon |ma |ce |cette )"
             rf"(?P<w>{T_NOUN}|{A_NOUN}|sonneries?)")
REMAIN_RE = (r"(?:combien de temps (?:reste-t-il|reste t il|reste-il|il reste|me reste-t-il|il me reste)|"
             r"(?:il )?(?:me )?reste combien(?: de temps)?|o[uù] en est|temps restant)"
             rf"(?: (?:sur|au|[àa]|pour|dans|du|de|le|mon|ce) ?(?:le |mon |ce |l')?(?P<w>{T_NOUN}))?")
TPAUSE_RE = (rf"(?:mets|met) (?:le|mon|ce) (?:{T_NOUN}) en pause|"
             rf"(?:pause|suspends|suspend|bloque) (?:le|mon|ce) (?:{T_NOUN})")
TRESUME_RE = (rf"(?:reprends|reprend|relance|continue|remets|r[ée]active) (?:le|mon|ce) (?:{T_NOUN})"
              r"(?: en route| en marche)?")
_DAYW = (r"demain|apr[èe]s-demain|aujourd'hui|ce soir|ce matin|lundi|mardi|mercredi|jeudi|vendredi|samedi|"
         r"dimanche")


def _hour_re(n: str) -> str:
    """« 7 h », « 6 h 30 », « 18:30 », « 7 heures et demie », « midi », « 8 h du soir » (groupes suffixés par n)."""
    return (rf"(?:(?P<hh{n}>\d{{1,2}}) ?(?:h|heures?|:) ?(?P<mm{n}>\d{{1,2}})?(?: ?min(?:utes?)?)?|"
            rf"(?P<nm{n}>midi|minuit))(?: et (?P<fr{n}>demie?|quart))?"
            rf"(?: (?P<pt{n}>du matin|du soir|de l'apr[èe]s-midi))?")


ALARM_RE = (r"(?:(?P<wake>r[ée]veille|l[èe]ve)(?:-moi| moi)|(?:(?:mets|met|programme|r[èe]gle|cr[ée]e|ajoute|lance)"
            r"(?:-moi| moi)? )?(?:une |un |l'|le |mon )?(?:alarme|r[ée]veil))"
            rf"(?: (?:pour )?(?P<d1>{_DAYW})(?: (?P<p1>matin|soir|apr[èe]s-midi))?)?"
            r" (?:[àa] |pour |vers )?" + _hour_re("a") + rf"(?: (?P<d2>{_DAYW}))?")
DUR = (r"\d+ ?(?:h|heures?|min|minutes?|mn|s|sec|secondes?)(?: ?(?:et )?\d+ ?(?:min|minutes?|mn|s|sec|secondes?)?)?"
       r"(?: et demie?)?|une heure(?: et demie)?|une demi-heure|un quart d'heure|trois quarts d'heure")
_MSG = r"(?P<prep>de |d')(?P<msg>[^?!,;]{2,80}?)"


def _when_re(n: str) -> str:
    return rf"dans (?P<dur{n}>{DUR})|(?:(?P<rd{n}>{_DAYW}) )?(?:[àa]|vers) " + _hour_re(n)


REMIND_RES = [rf"rappelle(?:-moi| moi) (?:{_when_re('x')}) {_MSG}", rf"rappelle(?:-moi| moi) {_MSG} (?:{_when_re('x')})"]
_BAD_MSG = re.compile(r"\b(?:puis|ensuite)\b| et (?:envoie|appelle|mets|lance|ouvre|dis|[ée]cris|cherche|joue|annule|"
                      r"programme|rappelle|r[ée]veille|donne|montre)\b", re.I)

# ----- calculs simples ---------------------------------------------------------------------------------------------
CALC_RE = (r"(?:(?P<q>combien (?:font|fait|[çc]a fait|[ée]galent|[ée]gale)|calcule(?:-moi| moi)?|[çc]a fait combien|"
           r"c'est combien|combien) )?(?P<e>[\w%,.+\-*/×÷^() ']{3,80}?)"
           r"(?P<q2> (?:[çc]a fait|font|fait|[ée]gale?) combien| =)?")
NUM_WORDS = {"zéro": 0, "zero": 0, "un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6,
             "sept": 7, "huit": 8, "neuf": 9, "dix": 10, "onze": 11, "douze": 12, "treize": 13, "quatorze": 14,
             "quinze": 15, "seize": 16, "vingt": 20, "trente": 30, "quarante": 40, "cinquante": 50, "soixante": 60,
             "cent": 100, "mille": 1000}
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.Pow: operator.pow}

# ----- météo (Open-Meteo) ------------------------------------------------------------------------------------------
_DAYM = r"aujourd'hui|demain|apr[èe]s-demain|maintenant|en ce moment"
W_TAIL = (r"(?: (?:dehors|ici|chez moi|chez nous))?"
          rf"(?: (?:pour |de |d')?(?P<d1>{_DAYM}))?"
          r"(?: (?:dehors|ici))?"
          r"(?: (?:(?P<p>[àa]|au|aux|sur|pour|vers|du c[ôo]t[ée] de|de) |(?P<p2>d'))(?P<c>[a-zà-ÿ][a-zà-ÿ' -]{1,39}?))?"
          rf"(?: (?P<d2>{_DAYM}))?")
WEATHER = [
    ("temps", r"quel temps (?:fait-il|fait il|il fait|[çc]a fait|va-t-il faire|va t il faire|il va faire|fera-t-il|"
              r"fera t il|il fera|on a|on aura|on va avoir|est pr[ée]vu|pr[ée]vu)"),
    ("temps", r"(?:(?:quelle est|c'est quoi|donne(?:-moi| moi)?|dis(?:-moi| moi)|je veux|je voudrais|j'aimerais) )?"
              r"(?:la |ta )?m[ée]t[ée]o"),
    ("temps", r"(?:(?:quelles sont|donne(?:-moi| moi)?|dis(?:-moi| moi)) )?les pr[ée]visions(?: m[ée]t[ée]o)?"),
    ("temps", r"(?:est-ce qu')?il (?:fait|fera|va faire) beau|fait-il beau|fera-t-il beau|va-t-il faire beau"),
    ("temperature", r"il (?:fait|fera) combien(?: de degr[ée]s)?|combien (?:il fait|fait-il|de degr[ée]s)|"
                    r"il fait quelle temp[ée]rature|quelle (?:est la )?temp[ée]rature(?: (?:fait-il|il fait|fait il|"
                    r"est-il|il y a|fera-t-il|il fera))?|(?:est-ce qu')?il fait (?:chaud|froid)|fait-il (?:chaud|froid)"),
    ("pluie", r"(?:est-ce qu')?il (?:va|risque de|devrait) pleuvoir|va-t-il pleuvoir|va t il pleuvoir|"
              r"risque-t-il de pleuvoir|(?:est-ce qu')?il pleuvra|pleuvra-t-il|"
              r"(?:est-ce qu')?il (?:y aura|va y avoir) de la pluie|y aura-t-il de la pluie|"
              r"(?:est-ce que )?(?:je dois|il faut|faut-il)(?: que je)? prendre (?:un|mon) parapluie"),
    ("pleut", r"(?:est-ce qu')?il pleut|pleut-il"),
]
# mots qui trahissent autre chose qu'un nom de ville (« à Tokyo pendant les vacances », « à la maison »)
CITY_STOP = {"pendant", "quand", "lors", "si", "avec", "pour", "dans", "cette", "ce", "cet", "ces", "semaine",
             "week-end", "weekend", "prochain", "prochaine", "prochains", "depuis", "mais", "comme", "que", "qui",
             "quoi", "et", "ou", "où", "jusqu'à", "jusqu'au", "aujourd'hui", "demain", "matin", "soir", "nuit",
             "après-midi", "heure", "heures", "moi", "toi", "nous", "vous", "chez", "maison", "bureau", "travail",
             "intérieur", "l'intérieur", "extérieur", "dehors", "ici", "four", "frigo", "chambre", "salon", "cuisine",
             "mois", "année", "été", "hiver", "printemps", "automne", "noël", "vacances", "jo", "plage", "montagne"}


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


# ----- calculs -----------------------------------------------------------------------------------------------------
def _eval(node: ast.AST) -> float:
    """Évalue un arbre d'expression limité aux nombres et aux quatre opérations (plus la puissance), sans eval."""
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        v = _eval(node.operand)
        return -v if isinstance(node.op, ast.USub) else v
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        a, b = _eval(node.left), _eval(node.right)
        if isinstance(node.op, ast.Pow) and (abs(b) > 100 or abs(a) > 1e6):
            raise ValueError("puissance trop grande")
        return _OPS[type(node.op)](a, b)
    raise ValueError("expression non prise en charge")


def _expr(e: str) -> str | None:
    """« 12 fois 7 », « 15 % de 80 », « racine carrée de 144 » → expression Python (chiffres et opérateurs)."""
    s = " " + e.lower() + " "
    s = re.sub(r"(\d),(\d)", r"\1.\2", s)
    s = re.sub(r"(?<=\d) (?=\d{3}\b)", "", s)                         # « 1 000 » → 1000
    s = re.sub(r"\b(" + "|".join(NUM_WORDS) + r")\b", lambda m: str(NUM_WORDS[m[1]]), s)
    s = re.sub(r"(\d+(?:\.\d+)?) ?(?:%|pour ?cents?|pourcents?) (?:de |d')(\d+(?:\.\d+)?)", r"(\1*\2/100)", s)
    s = re.sub(r"racine(?: carr[ée]e)? (?:de |d')?(\d+(?:\.\d+)?)", r"(\1^0.5)", s)
    s = re.sub(r" au carr[ée]\b", "^2", s)
    s = re.sub(r" au cube\b", "^3", s)
    for pattern, op in ((r"\b(?:[àa] la )?puissance\b", "^"),
                        (r"\bmultipli[ée]e? par\b|\bfois\b|×|\*|(?<=\d) ?x ?(?=\d)", "*"),
                        (r"\bdivis[ée]e? par\b|\bsur\b|÷|/", "/"), (r"\bplus\b|\+", "+"), (r"\bmoins\b|−|-", "-")):
        s = re.sub(pattern, op, s)
    s = s.replace(" ", "")
    if not re.fullmatch(r"[\d.+\-*/()^]+", s) or not re.search(r"[\d)][-+*/^]", s):
        return None
    return s.replace("^", "**")


def _calc(t: str) -> str | None:
    m = _full(CALC_RE, t)
    if m and not (m["q"] or m["q2"]) and re.search(r"\d[/:-]\d", m["e"]):
        return None                                     # « 30/11/2026 », « 06-12-34-56 » : une date, un numéro
    expr = _expr(m["e"]) if m else None
    if not expr:
        return None
    try:
        value = _eval(ast.parse(expr, mode="eval").body)
    except ZeroDivisionError:
        return "On ne peut pas diviser par zéro."
    except (SyntaxError, ValueError, TypeError, OverflowError):
        return None
    if isinstance(value, complex) or abs(value) > 1e15:
        return None
    if abs(value - round(value)) < 1e-9:
        txt = str(int(round(value)))
    else:
        txt = f"{value:.4f}".rstrip("0").rstrip(".").replace(".", ",")
    return f"Ça fait {txt}."


# ----- météo -------------------------------------------------------------------------------------------------------
async def _weather(t: str) -> str | None:
    t = re.sub(r"\best ce qu", "est-ce qu", t, flags=re.I)
    for kind, head in WEATHER:
        m = _full("(?:" + head + ")" + W_TAIL, t)
        if m:
            break
    else:
        return None
    if m["c"]:
        loose = m["p2"] or (m["p"] or "").lower() in ("pour", "de")
        if loose and (kind != "temps" or not m["c"][0].isupper()):
            return None                                 # « quelle température pour cuire un poulet », « … de l'eau »
        words = m["c"].strip(" '-").split()
        if len(words) > 4 or any(w.lower() in CITY_STOP for w in words):
            return None                                 # « à Tokyo pendant les vacances » : l'IA s'en charge
        city = " ".join(words)
        prep = (m["p"] or "").lower()
        city = ("Le " if prep == "au" else "Les " if prep == "aux" else "") + city
    else:
        city = str(config.data.get("weather_city") or "").strip()
    if not city:
        return None                                     # pas de ville par défaut : l'IA répond
    when = (m["d1"] or m["d2"] or "").lower()
    day = 2 if when.startswith("apr") else 1 if when == "demain" else 0
    return await meteo.answer(kind, city, day, now=day == 0)


# ----- minuteurs, alarmes et rappels -------------------------------------------------------------------------------
def _hfmt(h: int, mi: int) -> str:
    return f"{h} h" + (f" {mi:02d}" if mi else "")


def _spoken(secs: int) -> str:
    """Durée à dire : « 4 minutes 12 secondes », « 1 heure 5 minutes », « 45 secondes »."""
    secs = max(0, int(secs))
    if secs < 1:
        return "quelques instants"
    h, r = divmod(secs, 3600)
    mi, s = divmod(r, 60)
    parts = []
    if h:
        parts.append(f"{h} heure{'s' if h > 1 else ''}")
    if mi:
        parts.append(f"{mi} minute{'s' if mi > 1 else ''}")
    if s and secs < 600:
        parts.append(f"{s} seconde{'s' if s > 1 else ''}")
    return " ".join(parts)


def _dur_text(s: str) -> str:
    """Durées dites en toutes lettres → forme comprise par timers.parse_duration."""
    s = s.strip().lower()
    fixed = {"une demi-heure": "30 min", "un quart d'heure": "15 min", "trois quarts d'heure": "45 min",
             "une heure et demie": "1 h 30", "une heure": "1 h"}
    if s in fixed:
        return fixed[s]
    s = re.sub(r"(\d+) ?h(?:eures?)? et demie?", r"\1 h 30", s)
    return re.sub(r"(\d+) ?min(?:utes?)? et demie?", r"\1 min 30 s", s)


def _hm(m: re.Match, n: str) -> tuple[int, int] | None:
    """Heure et minutes lues par _hour_re (avec « du soir », « et demie »…), ou None si incohérent."""
    if m[f"nm{n}"]:
        h, mi = (12 if m[f"nm{n}"].lower() == "midi" else 0), 0
    else:
        h, mi = int(m[f"hh{n}"]), int(m[f"mm{n}"] or 0)
    frac = (m[f"fr{n}"] or "").lower()
    if frac:
        if m[f"mm{n}"]:
            return None
        mi = 30 if frac.startswith("demi") else 15
    part = (m[f"pt{n}"] or "").lower()
    if ("soir" in part or "midi" in part) and h < 12:
        h += 12
    return (h, mi) if h < 24 and mi < 60 else None


def _when(day: str, h: int, mi: int, now: datetime) -> tuple[str | None, datetime] | None:
    """Jour dit (« demain », « lundi », « ce soir »…) + heure → (date pour timers, moment prévu)."""
    day = day.lower()
    if "soir" in day and h < 12:
        h += 12
    on = None if day in ("", "aujourd'hui", "ce soir", "ce matin") else day
    try:
        d = timers.parse_date(on, now.date())
    except timers.TimerError:
        return None
    when = datetime(d.year, d.month, d.day, h, mi)
    if when <= now:
        if on:
            return None                                 # moment passé : l'IA demandera ce qui est voulu
        when += timedelta(days=1)                       # « réveille-moi à 7 h » le soir : demain
    return on, when


def _say_when(when: datetime, now: datetime) -> str:
    delta = (when.date() - now.date()).days
    day = "aujourd'hui" if delta == 0 else "demain" if delta == 1 else \
        f"{JOURS[when.weekday()]} {when.day} {MOIS[when.month - 1]}"
    return f"{day} à {_hfmt(when.hour, when.minute)}"


def _label(x: dict[str, Any]) -> str:
    lab = str(x.get("label") or "")
    return "" if lab in ("Minuteur", "Alarme", "Réveil", "Rappel") else lab


async def _timers(t: str, source: str) -> dict[str, Any] | None:
    """Annuler, mettre en pause, temps restant, alarmes et rappels."""
    now = datetime.now()
    m = _full(CANCEL_RE, t)
    if m:
        w = m["w"].lower()
        kind = "sonnerie" if w.startswith("sonnerie") else "alarme" if re.match(A_NOUN, w) else "minuteur"
        plural = bool(m["all"]) or w.split()[0].endswith("s")
        kinds = {"minuteur": ("minuteur",), "alarme": ("alarme", "recurrent")}.get(kind, ())
        allk = [x for x in timers.items() if kind == "sonnerie" or x["kind"] in kinds]
        ringing = [x for x in allk if x.get("ringing")]
        for x in ringing:
            timers.stop_ring(x["id"])
        if kind == "sonnerie":
            return _result("Sonnerie arrêtée." if ringing else "Rien ne sonne en ce moment.", "timer_cancel")
        if ringing and not plural:
            return _result("Sonnerie arrêtée.", "timer_cancel")
        live = [x for x in allk if x["kind"] != "recurrent" and not x.get("ringing")]
        if not live:
            if any(x["kind"] == "recurrent" for x in allk):
                return None                             # rappel récurrent : l'IA demande ce qu'il faut faire
            if ringing:
                return _result("Sonnerie arrêtée.", "timer_cancel")
            return _result("Aucun minuteur en cours." if kind == "minuteur" else "Aucune alarme en cours.",
                           "timer_cancel")
        if not plural and len(live) > 1:
            return None                                 # lequel ? l'IA demande
        for x in live:
            timers.cancel(x["id"])
        if len(live) > 1:
            return _result(f"{len(live)} {'minuteurs annulés' if kind == 'minuteur' else 'alarmes annulées'}.",
                           "timer_cancel")
        x = live[0]
        if kind == "minuteur":
            return _result(f"Minuteur « {_label(x)} » annulé." if _label(x) else "Minuteur annulé.", "timer_cancel")
        h, mi = (int(v) for v in x.get("time", "0:0").split(":"))
        return _result(f"Alarme de {_hfmt(h, mi)} annulée.", "timer_cancel")

    m = _full(REMAIN_RE, t)
    if m and not ("en est" in m[0].lower() and not m["w"]):
        live = [x for x in timers.items() if x["kind"] == "minuteur" and x["status"] in ("actif", "pause")]
        if not live:
            return _result("Aucun minuteur en cours.", "timer_list") if m["w"] else None
        if len(live) > 3:
            return None
        if len(live) == 1:
            x = live[0]
            rest = _spoken(timers.public(x)["remaining"])
            name = f" sur « {_label(x)} »" if _label(x) else ""
            if x["status"] == "pause":
                return _result(f"Le minuteur{name} est en pause : il reste {rest}.", "timer_list")
            return _result(f"Il reste {rest}{name}.", "timer_list")
        parts = [f"{_spoken(timers.public(x)['remaining'])} sur « {_label(x) or 'minuteur'} »"
                 + (" (en pause)" if x["status"] == "pause" else "") for x in live]
        return _result("Il reste " + ", ".join(parts[:-1]) + " et " + parts[-1] + ".", "timer_list")

    for pattern, resume in ((TPAUSE_RE, False), (TRESUME_RE, True)):
        if _full(pattern, t):
            live = [x for x in timers.items() if x["kind"] == "minuteur" and x["status"] in ("actif", "pause")]
            if not live:
                return _result("Aucun minuteur en cours.", "timer_pause")
            if len(live) > 1:
                return None
            x = live[0]
            if resume and x["status"] != "pause":
                return _result("Le minuteur tourne déjà.", "timer_pause")
            if not resume and x["status"] == "pause":
                return _result("Le minuteur est déjà en pause.", "timer_pause")
            x = timers.pause(x["id"], resume=resume) or x
            rest = _spoken(timers.public(x)["remaining"])
            return _result(f"Minuteur relancé, il reste {rest}." if resume else
                           f"Minuteur en pause, il reste {rest}.", "timer_pause")

    m = _full(ALARM_RE, t)
    if m:
        hm = _hm(m, "a")
        day = (m["d1"] or m["d2"] or "").lower()
        if (m["p1"] or "").lower() in ("soir", "après-midi", "apres-midi") and hm and hm[0] < 12:
            hm = (hm[0] + 12, hm[1])
        found = _when(day, *hm, now) if hm else None
        if not found:
            return None
        on, when = found
        wake = bool(m["wake"])
        out = await timers.call_tool("timer_create", {"heure": f"{when.hour}h{when.minute:02d}", "date": on or "",
                                                      "libelle": "Réveil" if wake else "Alarme"}, source)
        if not out.startswith("Programmé"):
            return None
        return _result(("Réveil programmé " if wake else "Alarme programmée ") + _say_when(when, now) + ".",
                       "timer_create")

    for pattern in REMIND_RES:
        m = _full(pattern, t)
        if not m:
            continue
        msg = m["msg"].strip()
        if _BAD_MSG.search(msg):
            return None                                 # plusieurs demandes dans la phrase : l'IA
        args: dict[str, Any] = {"libelle": msg[:60], "message": f"Rappel : {msg}."}
        if m["durx"]:
            args["duree"] = _dur_text(m["durx"])
            said = f"dans {m['durx'].strip()}"
        else:
            hm = _hm(m, "x")
            found = _when(m["rdx"] or "", *hm, now) if hm else None
            if not found:
                return None
            on, when = found
            args.update(heure=f"{when.hour}h{when.minute:02d}", date=on or "")
            said = _say_when(when, now)
        out = await timers.call_tool("timer_create", args, source)
        if not out.startswith("Programmé"):
            return None
        return _result(f"Rappel programmé {said} : {msg}.", "timer_create")
    return None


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
    calc = _calc(t)
    if calc:
        return _result(calc)
    weather = await _weather(t)
    if weather:
        return _result(weather, "meteo")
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

    # téléphone, en arrière-plan : lampe torche et Ne pas déranger
    if "device_phone_action" in names and client_call:
        m = _full(r"(?P<v>allume|active|[ée]teins|[ée]teint|coupe|d[ée]sactive)(?: la)? (?:lampe(?: torche)?|torche|flash)", t)
        if m:
            on = m["v"].lower() in ("allume", "active")
            res = str(await client_call("device_phone_action", {"action": "lampe", "actif": on}))
            return _result(res if _failed(res) else ("Lampe allumée." if on else "Lampe éteinte."), "device_phone_action")
        m = _full(r"(?P<v>active|mets|met|coupe|d[ée]sactive|enl[eè]ve)(?: le)?(?: mode)? ne pas d[ée]ranger", t)
        if m:
            on = m["v"].lower() in ("active", "mets", "met")
            res = str(await client_call("device_phone_action", {"action": "ne_pas_deranger", "actif": on}))
            return _result(res if _failed(res) or res.startswith("Accès") else
                           ("Ne pas déranger activé." if on else "Ne pas déranger désactivé."), "device_phone_action")

    m = _full(TIMER_RE, t)
    if m:
        out = await timers.call_tool("timer_create", {"duree": _dur_text(m["d"])}, source)
        if out.startswith("Programmé"):
            return _result(f"Minuteur de {m['d'].strip()} lancé.", "timer_create")
        return None                                     # durée mal comprise : l'IA s'en charge
    res = await _timers(t, source)
    if res:
        return res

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
        m = _full(GENRE_RE, t)
        if m:
            genre = (m["g1"] or m["g2"] or "").strip()
            out = await apps.call_tool("app_action", {"service": "youtube_music", "action": "rechercher",
                                                      "cible": genre or "mix"}, ctx, source)
            if not out.startswith("Fait"):
                return None
            if not genre:
                return _result("J'ouvre YouTube Music.", "app_action")
            what = f"de la musique {genre}" if m["g1"] else f"{m['art'].lower()}{genre}"
            return _result(f"Je cherche {what} sur YouTube Music.", "app_action")
    return None
