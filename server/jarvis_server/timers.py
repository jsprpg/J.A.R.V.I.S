"""Minuteurs programmables : compte à rebours, alarmes à une heure donnée, rappels récurrents (jours de la semaine).

Un minuteur peut simplement sonner, faire dire un message, ou donner une consigne que Jarvis exécute au moment voulu
(« à 7 h, résume-moi mes e-mails »). La sonnerie est diffusée en direct (canal « timer ») au logiciel PC, au panel et
à l'appli mobile, et peut aussi partir en notification (Discord, Telegram, e-mail…). Sauvegardés dans
data/timers.json : ils survivent à un redémarrage du serveur (un minuteur échu pendant l'arrêt sonne au retour).
"""
from __future__ import annotations

import asyncio
import json
import re
import secrets
import time
from datetime import date, datetime, timedelta
from typing import Any

from .bus import bus
from .config import DATA_DIR, config
from .db import db

PATH = DATA_DIR / "timers.json"
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
JOURS_EN = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
RING_SECONDS = 300               # une sonnerie non arrêtée s'éteint seule au bout de 5 minutes
_items: list[dict[str, Any]] = []
_loaded = False


class TimerError(ValueError):
    pass


# ----- stockage ---------------------------------------------------------------------------------------
def _load() -> None:
    global _items, _loaded
    if _loaded:
        return
    try:
        _items = json.loads(PATH.read_text(encoding="utf-8")) if PATH.exists() else []
    except (OSError, ValueError):
        _items = []
    _loaded = True


def _save() -> None:
    PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(_items, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(PATH)


def cfg() -> dict[str, Any]:
    return config.data.get("timers", {})


# ----- lecture des durées, heures et jours (en français) ----------------------------------------------------
def parse_duration(text: Any) -> int:
    """« 10 min », « 1h30 », « 1 h 30 min 15 s », « 90 s », « 00:05:00 », « 2 heures », 10 (minutes) → secondes."""
    if isinstance(text, (int, float)):
        return int(float(text) * 60)
    s = str(text or "").strip().lower().replace(",", ".")
    if not s:
        raise TimerError("Durée manquante.")
    if re.fullmatch(r"\d+(\.\d+)?", s):
        return int(float(s) * 60)
    m = re.fullmatch(r"(\d+):(\d{1,2})(?::(\d{1,2}))?", s)
    if m:
        a, b, c = int(m[1]), int(m[2]), m[3]
        return a * 3600 + b * 60 + int(c) if c is not None else a * 60 + b
    total, found = 0.0, False
    units = [(r"(\d+(?:\.\d+)?)\s*(?:heures?|hours?|hrs?|h)(?:\s*(\d{1,2})(?!\d)(?!\s*(?:min|mn|m\b|s\b|sec)))?", 3600),
             (r"(\d+(?:\.\d+)?)\s*(?:minutes?|mins?|mn|m)\b", 60),
             (r"(\d+(?:\.\d+)?)\s*(?:secondes?|secs?|s)\b", 1),
             (r"(\d+(?:\.\d+)?)\s*(?:jours?|days?|j)\b", 86400)]
    for pattern, mult in units:
        for m in re.finditer(pattern, s):
            found = True
            total += float(m[1]) * mult
            if mult == 3600 and m.lastindex and m.lastindex >= 2 and m[2]:
                total += int(m[2]) * 60          # « 1h30 »
    if "demi" in s and "heure" in s:
        total += 1800
        found = True
    if not found or total <= 0:
        raise TimerError(f"Durée incompréhensible : « {text} » (exemples : 10 min, 1h30, 45 s).")
    if total > 31 * 86400:
        raise TimerError("Durée trop longue (31 jours au plus) : utilisez une alarme avec une date.")
    return int(round(total))


def parse_time(text: Any) -> tuple[int, int]:
    """« 18h », « 18:30 », « 7h05 », « 7 h 5 », « midi », « minuit » → (heure, minute)."""
    s = str(text or "").strip().lower()
    if s in ("midi", "noon"):
        return 12, 0
    if s in ("minuit", "midnight"):
        return 0, 0
    m = re.fullmatch(r"(\d{1,2})\s*(?:h|:|heures?)\s*(\d{1,2})?\s*(?:min)?\s*(am|pm)?", s) or \
        re.fullmatch(r"(\d{1,2})()\s*(am|pm)", s) or re.fullmatch(r"(\d{1,2})()()", s)
    if not m:
        raise TimerError(f"Heure incompréhensible : « {text} » (exemples : 7h30, 18:00).")
    h, mi = int(m[1]), int(m[2] or 0)
    if m.lastindex and m.lastindex >= 3 and m[3] == "pm" and h < 12:
        h += 12
    if m.lastindex and m.lastindex >= 3 and m[3] == "am" and h == 12:
        h = 0
    if not (0 <= h < 24 and 0 <= mi < 60):
        raise TimerError(f"Heure invalide : « {text} ».")
    return h, mi


def parse_days(value: Any) -> list[int]:
    """["lundi", "mercredi"], « semaine », « week-end », « tous les jours » → [0, 2] (lundi = 0)."""
    if not value:
        return []
    items = value if isinstance(value, list) else re.split(r"[,;/]| et ", str(value))
    out: set[int] = set()
    for raw in items:
        s = str(raw).strip().lower()
        if not s:
            continue
        if isinstance(raw, int) or s.isdigit():
            out.add(int(s) % 7)
        elif s in ("tous les jours", "chaque jour", "quotidien", "daily", "tous", "every day", "jours"):
            out.update(range(7))
        elif s in ("semaine", "en semaine", "jours ouvrés", "weekdays", "du lundi au vendredi"):
            out.update(range(5))
        elif s in ("week-end", "weekend", "le week-end"):
            out.update((5, 6))
        else:
            for i, (fr, en) in enumerate(zip(JOURS, JOURS_EN)):
                if s.startswith(fr[:3]) or s.startswith(en[:3]):
                    out.add(i)
                    break
            else:
                raise TimerError(f"Jour inconnu : « {raw} ».")
    return sorted(out)


def parse_date(text: Any, today: date) -> date:
    s = str(text or "").strip().lower()
    if s in ("", "aujourd'hui", "today"):
        return today
    if s in ("demain", "tomorrow"):
        return today + timedelta(days=1)
    if s in ("après-demain", "apres-demain"):
        return today + timedelta(days=2)
    for i, (fr, en) in enumerate(zip(JOURS, JOURS_EN)):
        if s.startswith(fr[:3]) or s.startswith(en[:3]):
            delta = (i - today.weekday()) % 7 or 7
            return today + timedelta(days=delta)
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", s) or re.fullmatch(r"(\d{1,2})[/.](\d{1,2})(?:[/.](\d{2,4}))?", s)
    if not m:
        raise TimerError(f"Date incompréhensible : « {text} » (AAAA-MM-JJ, 25/12, demain, lundi…).")
    if "-" in s:
        return date(int(m[1]), int(m[2]), int(m[3]))
    year = int(m[3]) if m[3] else today.year
    year += 2000 if year < 100 else 0
    d = date(year, int(m[2]), int(m[1]))
    return d if m[3] or d >= today else date(year + 1, d.month, d.day)


def _next_occurrence(h: int, mi: int, days: list[int], after: datetime) -> datetime:
    for add in range(0, 8):
        d = after.date() + timedelta(days=add)
        cand = datetime(d.year, d.month, d.day, h, mi)
        if cand > after and (not days or d.weekday() in days):
            return cand
    raise TimerError("Aucune prochaine date trouvée.")


# ----- création et gestion ---------------------------------------------------------------------------------
def public(t: dict[str, Any]) -> dict[str, Any]:
    out = dict(t)
    now = time.time()
    out["remaining"] = max(0, round(t["due"] - now)) if t["status"] == "actif" else t.get("remaining", 0)
    out["due_text"] = datetime.fromtimestamp(t["due"]).strftime("%d/%m %H:%M:%S") if t.get("due") else ""
    if t.get("days"):
        out["days_text"] = "tous les jours" if len(t["days"]) == 7 else ", ".join(JOURS[d] for d in t["days"])
    return out


def _describe(t: dict[str, Any]) -> str:
    what = f"« {t['label']} »" if t.get("label") else "sans nom"
    when = datetime.fromtimestamp(t["due"])
    if t["kind"] == "minuteur":
        rest = max(0, int(t["due"] - time.time()))
        h, r = divmod(rest, 3600)
        base = f"minuteur {what} : sonne dans " + (f"{h} h {r // 60:02d} min" if h else
                                                   f"{r // 60} min {r % 60:02d} s") + f" (à {when:%H:%M:%S})"
    elif t["kind"] == "recurrent":
        base = f"rappel récurrent {what} : {public(t).get('days_text', '')} à {t['time']}, prochain le " \
               f"{JOURS[when.weekday()]} {when:%d/%m à %H:%M}"
    else:
        base = f"alarme {what} : le {JOURS[when.weekday()]} {when:%d/%m à %H:%M}"
    if t.get("task"):
        base += f" ; consigne : {t['task']}"
    elif t.get("say"):
        base += f" ; message : {t['say']}"
    return f"[{t['id']}] {base}" + ("" if t["status"] == "actif" else f" ({t['status']})")


def create(*, duration: Any = None, at: Any = None, on: Any = None, days: Any = None, label: str = "",
           say: str = "", task: str = "", source: str = "api") -> dict[str, Any]:
    _load()
    now = datetime.now()
    t: dict[str, Any] = {"id": secrets.token_hex(3), "label": str(label or "").strip()[:80],
                         "say": str(say or "").strip()[:500], "task": str(task or "").strip()[:1000],
                         "status": "actif", "ringing": False, "created": now.isoformat(timespec="seconds"),
                         "source": source}
    day_list = parse_days(days)
    if duration not in (None, "") and not at:
        secs = parse_duration(duration)
        t.update(kind="minuteur", duration=secs, due=time.time() + secs)
    elif at:
        h, mi = parse_time(at)
        t["time"] = f"{h:02d}:{mi:02d}"
        if day_list:
            t.update(kind="recurrent", days=day_list, due=_next_occurrence(h, mi, day_list, now).timestamp())
        else:
            d = parse_date(on, now.date())
            when = datetime(d.year, d.month, d.day, h, mi)
            if when <= now:
                if on in (None, "", "aujourd'hui", "today"):
                    when += timedelta(days=1)            # « réveille-moi à 7 h » le soir : demain
                else:
                    raise TimerError(f"Ce moment est déjà passé : {when:%d/%m/%Y %H:%M}.")
            t.update(kind="alarme", date=when.date().isoformat(), due=when.timestamp())
    else:
        raise TimerError("Indiquez une durée (minuteur) ou une heure (alarme, rappel).")
    if not t["label"]:
        t["label"] = (t["task"] or t["say"])[:60] or {"minuteur": "Minuteur", "alarme": "Alarme",
                                                        "recurrent": "Rappel"}[t["kind"]]
    _items.append(t)
    _save()
    bus.publish("timer", {"type": "changed"})
    db.log("timers", f"Créé : {_describe(t)}")
    return t


def find(ref: str) -> list[dict[str, Any]]:
    _load()
    ref = str(ref or "").strip().lower()
    live = [t for t in _items if t["status"] in ("actif", "pause") or t.get("ringing")]
    if ref in ("", "tous", "all", "tout"):
        return live
    exact = [t for t in live if t["id"] == ref]
    return exact or [t for t in live if ref in t["label"].lower() or ref in (t.get("task") or "").lower()]


def items(include_done: bool = False) -> list[dict[str, Any]]:
    _load()
    keep = [t for t in _items if include_done or t["status"] in ("actif", "pause") or t.get("ringing")]
    return sorted(keep, key=lambda t: (t["status"] != "actif", t["due"]))


def cancel(ref: str) -> list[dict[str, Any]]:
    done = find(ref)
    for t in done:
        t["status"], t["ringing"] = "annulé", False
    if done:
        _prune()
        _save()
        bus.publish("timer", {"type": "changed"})
    return done


def stop_ring(tid: str) -> dict[str, Any] | None:
    _load()
    t = next((x for x in _items if x["id"] == tid), None)
    if t and t.get("ringing"):
        t["ringing"] = False
        if t["kind"] != "recurrent":
            t["status"] = "terminé"
        _save()
        bus.publish("timer", {"type": "stopped", "id": tid})
        bus.publish("timer", {"type": "changed"})
    return t


def snooze(tid: str, minutes: float = 5) -> dict[str, Any] | None:
    _load()
    t = next((x for x in _items if x["id"] == tid), None)
    if not t:
        return None
    t["ringing"] = False
    if t["kind"] == "recurrent":         # rappel récurrent : un minuteur ponctuel en plus, la série continue
        bus.publish("timer", {"type": "stopped", "id": tid})
        create(duration=f"{minutes} min", label=f"{t['label']} (rappel)", say=t.get("say", ""),
               source="snooze")
    else:
        t.update(status="actif", due=time.time() + minutes * 60)
        _save()
        bus.publish("timer", {"type": "stopped", "id": tid})
        bus.publish("timer", {"type": "changed"})
    return t


def pause(tid: str, resume: bool = False) -> dict[str, Any] | None:
    _load()
    t = next((x for x in _items if x["id"] == tid and x["kind"] == "minuteur"), None)
    if not t:
        return None
    if resume and t["status"] == "pause":
        t.update(status="actif", due=time.time() + t.get("remaining", 0))
    elif not resume and t["status"] == "actif":
        t.update(status="pause", remaining=max(0, round(t["due"] - time.time())))
    _save()
    bus.publish("timer", {"type": "changed"})
    return t


def _prune() -> None:
    """Garde l'historique court : les 50 derniers minuteurs terminés ou annulés."""
    global _items
    live = [t for t in _items if t["status"] in ("actif", "pause") or t.get("ringing")]
    old = [t for t in _items if t not in live][-50:]
    _items = old + live


# ----- sonnerie -------------------------------------------------------------------------------------------
async def _fire(t: dict[str, Any]) -> None:
    t["ringing"] = True
    t["fired_at"] = time.time()
    text = t.get("say") or (f"{t['label']} : c'est l'heure." if t["kind"] != "minuteur"
                            else f"Le minuteur {t['label']} est terminé.")
    if t["kind"] == "recurrent":
        h, mi = parse_time(t["time"])
        t["due"] = _next_occurrence(h, mi, t["days"], datetime.now() + timedelta(seconds=1)).timestamp()
    else:
        t["status"] = "sonne"
    _save()
    bus.publish("timer", {"type": "ring", "id": t["id"], "label": t["label"], "kind": t["kind"],
                          "say": "" if t.get("task") else text, "task": bool(t.get("task"))})
    bus.publish("timer", {"type": "changed"})
    db.log("timers", f"Sonne : {t['label']}")
    result = ""
    if t.get("task"):                                   # consigne programmée : Jarvis l'exécute maintenant
        from .assistant import assistant
        try:
            res = await assistant.ask(t["task"], source="timer", conversation_id=f"timer-{t['id']}")
            result = res.get("reply", "")
        except Exception as e:
            result = f"La consigne programmée « {t['label']} » a échoué : {e}"
        t["last_result"] = result[:4000]
        _save()
        bus.publish("timer", {"type": "result", "id": t["id"], "label": t["label"], "say": result})
    targets = cfg().get("notify") or []
    if targets:
        from .integrations import manager
        await manager.notify(targets, f"⏰ {t['label']}" + (f"\n{result or text}" if (result or text) else ""))


async def loop() -> None:
    """Boucle de fond : vérifie chaque seconde les minuteurs échus et éteint les sonneries oubliées."""
    _load()
    while True:
        try:
            now = time.time()
            for t in list(_items):
                if t["status"] == "actif" and t["due"] <= now and not (t["kind"] != "recurrent" and t.get("ringing")):
                    await _fire(t)
                elif t.get("ringing") and now - t.get("fired_at", now) > RING_SECONDS:
                    stop_ring(t["id"])
        except Exception as e:
            db.log("timers", f"Boucle des minuteurs : {e}", "error")
        await asyncio.sleep(1)


# ----- outils pour Jarvis ---------------------------------------------------------------------------------------
TOOLS = [
    {"type": "function", "function": {
        "name": "timer_create",
        "description": "Programme un minuteur (durée), une alarme (heure, éventuellement date) ou un rappel récurrent "
                       "(heure + jours). Peut faire dire un message, ou donner une consigne que tu exécuteras à ce "
                       "moment-là (ex. « résume mes e-mails », « donne la météo »).",
        "parameters": {"type": "object", "properties": {
            "duree": {"type": "string", "description": "Minuteur : « 10 min », « 1h30 », « 45 s »"},
            "heure": {"type": "string", "description": "Alarme ou rappel : « 7h30 », « 18:00 »"},
            "date": {"type": "string", "description": "Jour de l'alarme : AAAA-MM-JJ, « demain », « lundi » "
                                                      "(défaut : aujourd'hui, ou demain si l'heure est passée)"},
            "jours": {"type": "array", "items": {"type": "string"},
                      "description": "Rappel récurrent : [« lundi », « vendredi »], [« semaine »], [« tous les jours »]"},
            "libelle": {"type": "string", "description": "Nom court : « pâtes », « réveil », « médicament »"},
            "message": {"type": "string", "description": "Phrase à dire quand ça sonne (optionnel)"},
            "consigne": {"type": "string", "description": "Ce que tu dois faire quand ça sonne (optionnel)"},
        }, "required": []}}},
    {"type": "function", "function": {
        "name": "timer_list",
        "description": "Liste les minuteurs, alarmes et rappels en cours (temps restant, prochaine sonnerie).",
        "parameters": {"type": "object", "properties": {}, "required": []}}},
    {"type": "function", "function": {
        "name": "timer_cancel",
        "description": "Annule un minuteur, une alarme ou un rappel (identifiant, nom, ou « tous »). Arrête aussi "
                       "une sonnerie en cours.",
        "parameters": {"type": "object", "properties": {"quoi": {"type": "string"}}, "required": ["quoi"]}}},
    {"type": "function", "function": {
        "name": "timer_pause",
        "description": "Met en pause ou relance un minuteur (compte à rebours).",
        "parameters": {"type": "object", "properties": {
            "quoi": {"type": "string", "description": "Identifiant ou nom du minuteur"},
            "reprendre": {"type": "boolean", "description": "true pour relancer"}}, "required": ["quoi"]}}},
]
TOOL_NAMES = {t["function"]["name"] for t in TOOLS}


async def call_tool(name: str, args: dict[str, Any], source: str = "api") -> str:
    try:
        if name == "timer_create":
            t = create(duration=args.get("duree"), at=args.get("heure"), on=args.get("date"), days=args.get("jours"),
                       label=args.get("libelle") or "", say=args.get("message") or "", task=args.get("consigne") or "",
                       source=source)
            return "Programmé : " + _describe(t)
        if name == "timer_list":
            live = items()
            return "\n".join(_describe(t) for t in live) or "Aucun minuteur, alarme ou rappel en cours."
        if name == "timer_cancel":
            done = cancel(str(args.get("quoi") or ""))
            return ("Annulé : " + ", ".join(f"« {t['label']} »" for t in done)) if done else \
                "Rien à annuler sous ce nom (timer_list pour voir la liste)."
        if name == "timer_pause":
            found = find(str(args.get("quoi") or ""))
            found = [t for t in found if t["kind"] == "minuteur"]
            if not found:
                return "Aucun minuteur (compte à rebours) sous ce nom."
            t = pause(found[0]["id"], resume=bool(args.get("reprendre")))
            return _describe(t) if t else "Impossible."
    except TimerError as e:
        return f"Erreur : {e}"
    return "Outil inconnu."
