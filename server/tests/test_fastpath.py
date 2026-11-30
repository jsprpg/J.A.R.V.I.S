"""Réponses instantanées : les ordres simples sont reconnus, tout le reste part à l'IA."""
import asyncio

import pytest

from jarvis_server import apps, fastpath, timers

CASES = [
    ("Quelle heure est-il ?", "texte"),
    ("Jarvis, il est quelle heure", "texte"),
    ("On est quel jour aujourd'hui ?", "texte"),
    ("Mets en pause", "device_media"),
    ("pause", "device_media"),
    ("Jarvis, mets la musique en pause s'il te plaît", "device_media"),
    ("Reprends la musique", "device_media"),
    ("Musique suivante", "device_media"),
    ("Passe à la chanson suivante", "device_media"),
    ("Chanson précédente", "device_media"),
    ("Monte le son de 3 crans", "device_media"),
    ("Baisse le volume un peu", "device_media"),
    ("Plus fort", "device_media"),
    ("Coupe le son", "device_media"),
    ("Arrête la musique", "device_media"),
    ("Mets un minuteur de 10 minutes", "timer_create"),
    ("Lance un chrono de 1h30", "timer_create"),
    ("Ouvre l'application Calculatrice", "device_open_app"),
    ("Itinéraire à pied vers la tour Eiffel", "app_action"),
    ("Emmène-moi à la plage avec Waze", "app_action"),
    ("Mets Get Lucky sur YouTube Music", "app_action"),
    # doivent aller à l'IA
    ("Quelle heure est-il à Tokyo ?", None),
    ("Mets en pause puis envoie un message à Paul", None),
    ("Stop", None),
    ("Silence", None),
    ("Pourquoi le ciel est bleu ?", None),
    ("Ouvre youtube", None),
    ("Mets un minuteur pour les pâtes", None),
    ("Monte le son et mets la chanson suivante", None),
    ("Appelle maman", None),
]


@pytest.fixture
def fakes(monkeypatch):
    calls = []

    async def client_call(name, args):
        calls.append((name, args))
        return "« Calculatrice » est ouvert sur le PC." if name == "device_open_app" else "Volume monté."

    async def fake_build(args, source):
        return {"url": "https://exemple.test", "label": str(args)}

    async def fake_timer(name, args, source="api"):
        return "Programmé : " + str(args)

    monkeypatch.setattr(apps, "build", fake_build)
    monkeypatch.setattr(timers, "call_tool", fake_timer)
    return calls, client_call


@pytest.mark.parametrize("text,want", CASES)
def test_reconnaissance(text, want, fakes):
    calls, client_call = fakes
    ctx = {"actions": []}
    r = asyncio.run(fastpath.answer(text, "mobile", ctx, ["device_media", "device_open_app"], client_call))
    got = None if r is None else (r["tools_used"][0] if r["tools_used"] else "texte")
    assert got == want, (text, r)


def test_arguments(fakes):
    calls, client_call = fakes
    ctx = {"actions": []}
    asyncio.run(fastpath.answer("Itinéraire à pied vers la tour Eiffel", "mobile", ctx, [], client_call))
    assert "'mode': 'pied'" in ctx["actions"][0]["label"] and "la tour Eiffel" in ctx["actions"][0]["label"]
    asyncio.run(fastpath.answer("Monte le son de 3 crans", "mobile", {}, ["device_media"], client_call))
    assert calls[-1] == ("device_media", {"action": "volume_plus", "fois": 3})


def test_desactive(fakes, monkeypatch):
    from jarvis_server.config import config
    monkeypatch.setitem(config.data, "fast_intents", False)
    assert asyncio.run(fastpath.answer("Quelle heure est-il ?", "panel", {})) is None


def test_sans_appareil_pas_de_media(fakes):
    """Depuis le panel (pas d'appareil), « pause » part à l'IA."""
    assert asyncio.run(fastpath.answer("pause", "panel", {}, [], None)) is None


def test_appli_introuvable(fakes):
    async def absent(name, args):
        return "Application « Truc » introuvable sur ce PC."
    r = asyncio.run(fastpath.answer("Ouvre l'application Truc", "client", {}, ["device_open_app"], absent))
    assert "ne trouve pas" in r["reply"]
