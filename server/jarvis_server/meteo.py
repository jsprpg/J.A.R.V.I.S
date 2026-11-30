"""Météo sans IA pour les réponses instantanées : Open-Meteo (gratuit, sans compte ni clé).

Seul le nom de la ville part sur Internet (géocodage), puis ses coordonnées (prévisions). Réponse courte en français.
Délai court : au-delà de 4 secondes ou en cas d'erreur réseau, on renvoie None et la question part à l'IA.
"""
from __future__ import annotations

import asyncio
import time
from typing import Any

import httpx

GEO_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
TIMEOUT = 4.0                    # secondes, géocodage et prévisions compris
FORECAST_TTL = 600               # prévisions gardées 10 minutes par lieu

_geo_cache: dict[str, dict[str, Any] | None] = {}
_fc_cache: dict[tuple[float, float], tuple[float, dict[str, Any]]] = {}

# codes météo WMO renvoyés par Open-Meteo
CODES = {0: "ciel dégagé", 1: "temps plutôt dégagé", 2: "partiellement nuageux", 3: "ciel couvert",
         45: "brouillard", 48: "brouillard givrant", 51: "bruine légère", 53: "bruine", 55: "bruine dense",
         56: "bruine verglaçante", 57: "bruine verglaçante", 61: "pluie faible", 63: "pluie", 65: "forte pluie",
         66: "pluie verglaçante", 67: "pluie verglaçante", 71: "neige faible", 73: "neige", 75: "forte neige",
         77: "grésil", 80: "quelques averses", 81: "averses", 82: "fortes averses", 85: "averses de neige",
         86: "fortes averses de neige", 95: "orage", 96: "orage avec grêle", 99: "orage avec grêle"}
WET = set(range(51, 68)) | {80, 81, 82, 95, 96, 99}
DAYS = ["Aujourd'hui", "Demain", "Après-demain"]


async def _get(url: str, params: dict[str, Any]) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=httpx.Timeout(3.0, connect=2.0)) as c:
        r = await c.get(url, params=params)
        r.raise_for_status()
        return r.json()


async def geocode(city: str) -> dict[str, Any] | None:
    key = city.strip().lower()
    if key not in _geo_cache:
        data = await _get(GEO_URL, {"name": city.strip(), "count": 1, "language": "fr", "format": "json"})
        found = (data.get("results") or [None])[0]
        _geo_cache[key] = found and {"name": found.get("name") or city, "lat": found["latitude"],
                                     "lon": found["longitude"]}
    return _geo_cache[key]


async def forecast(lat: float, lon: float) -> dict[str, Any]:
    key = (round(lat, 2), round(lon, 2))
    hit = _fc_cache.get(key)
    if hit and time.time() - hit[0] < FORECAST_TTL:
        return hit[1]
    data = await _get(FORECAST_URL, {
        "latitude": key[0], "longitude": key[1], "timezone": "auto", "forecast_days": 3,
        "current": "temperature_2m,apparent_temperature,weather_code,precipitation",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,precipitation_sum"})
    _fc_cache[key] = (time.time(), data)
    return data


def _place(name: str) -> str:
    """« Paris » → « à Paris », « Le Havre » → « au Havre », « Les Sables-d'Olonne » → « aux Sables-d'Olonne »."""
    if name.startswith("Le "):
        return "au " + name[3:]
    if name.startswith("Les "):
        return "aux " + name[4:]
    return "à " + name


def _deg(x: float) -> str:
    n = round(x)
    return f"{n} degré{'s' if abs(n) >= 2 else ''}"


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def _day(data: dict[str, Any], i: int) -> dict[str, Any]:
    d = data.get("daily") or {}

    def pick(k: str) -> Any:
        v = d.get(k) or []
        return v[i] if i < len(v) else None
    return {"code": pick("weather_code"), "max": pick("temperature_2m_max"), "min": pick("temperature_2m_min"),
            "prob": pick("precipitation_probability_max"), "mm": pick("precipitation_sum") or 0}


def _rain_clause(prob: Any, mm: float) -> str:
    if (prob is not None and prob >= 60) or mm >= 2:
        return ", pluie probable"
    if (prob is not None and prob >= 30) or mm >= 0.5:
        return f", risque de pluie de {prob} %" if prob is not None else ", quelques gouttes possibles"
    return ", sans pluie prévue"


def reply(data: dict[str, Any], kind: str, name: str, day: int, now: bool) -> str | None:
    """Phrase courte à partir de la réponse Open-Meteo. kind : temps, temperature, pluie, pleut."""
    place = _place(name)
    cur = data.get("current") or {}
    d = _day(data, day)
    if d["max"] is None or d["min"] is None:
        return None
    span = f"entre {round(d['min'])} et {_deg(d['max'])}"
    when = DAYS[day].lower()
    if kind == "pleut":
        wet = (cur.get("precipitation") or 0) > 0 or cur.get("weather_code") in WET
        return (f"Oui, il pleut en ce moment {place}." if wet else f"Non, il ne pleut pas en ce moment {place}.")
    if kind == "pluie":
        prob, mm = d["prob"], d["mm"]
        risk = f"{prob} % de risque" if prob is not None else ""
        if (prob is not None and prob >= 50) or mm >= 1:
            extra = ", ".join(x for x in (risk, f"environ {mm:.0f} mm" if mm >= 1 else "") if x)
            return f"Oui, il risque de pleuvoir {when} {place}" + (f" ({extra})." if extra else ".")
        if (prob is not None and prob >= 25) or mm >= 0.2:
            return f"Peut-être : {risk or 'un peu'} de pluie {when} {place}."
        return f"Non, pas de pluie prévue {when} {place}."
    if kind == "temperature":
        if now and cur.get("temperature_2m") is not None:
            t, app = cur["temperature_2m"], cur.get("apparent_temperature")
            felt = f", ressenti {round(app)}" if app is not None and abs(round(app) - round(t)) >= 2 else ""
            return f"Il fait {_deg(t)} {place}{felt}."
        return f"{DAYS[day]} {place}, {span}."
    # temps : conditions du moment (aujourd'hui) puis tendance de la journée
    sky = CODES.get(d["code"], "")
    if now and cur.get("temperature_2m") is not None:
        now_sky = CODES.get(cur.get("weather_code"), "")
        head = f"{_cap(place)}, {_deg(cur['temperature_2m'])}" + (f" et {now_sky}" if now_sky else "") + \
            " en ce moment."
        return f"{head} Aujourd'hui, {span}{_rain_clause(d['prob'], d['mm'])}."
    return f"{DAYS[day]} {place} : " + (f"{sky}, " if sky else "") + f"{span}{_rain_clause(d['prob'], d['mm'])}."


async def _answer(kind: str, city: str, day: int, now: bool) -> str | None:
    geo = await geocode(city)
    if not geo:
        return None
    data = await forecast(geo["lat"], geo["lon"])
    return reply(data, kind, geo["name"], day, now)


async def answer(kind: str, city: str, day: int = 0, now: bool = True) -> str | None:
    """Réponse météo courte, ou None (ville inconnue, réseau lent ou coupé : l'IA prend le relais)."""
    try:
        return await asyncio.wait_for(_answer(kind, city, day, now), TIMEOUT)
    except (asyncio.TimeoutError, httpx.HTTPError, ValueError, KeyError, TypeError, IndexError):
        return None
