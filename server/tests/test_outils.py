"""Outils sans IA : durées des minuteurs, liens des applications."""
import asyncio

import pytest

from jarvis_server import apps, timers


@pytest.mark.parametrize("text,sec", [("10 min", 600), ("1h30", 5400), ("45 s", 45), ("2 heures", 7200),
                                      ("00:05:00", 300), (10, 600), ("1 h 30 min 15 s", 5415)])
def test_durees(text, sec):
    assert timers.parse_duration(text) == sec


def test_duree_invalide():
    with pytest.raises(timers.TimerError):
        timers.parse_duration("")


def run(args, source="mobile"):
    return asyncio.run(apps.build(args, source))


def test_itineraire():
    a = run({"service": "maps", "action": "itineraire", "cible": "Tour Eiffel", "mode": "pied"})
    assert a["url"].startswith("https://www.google.com/maps/dir/?api=1&destination=Tour+Eiffel")
    assert "travelmode=walking" in a["url"]


def test_appel_et_messages_prepares():
    assert run({"service": "telephone", "cible": "06 12 34 56 78"})["url"] == "tel:+33612345678"
    sms = run({"service": "sms", "cible": "0612345678", "texte": "J'arrive"})["url"]
    assert sms.startswith("sms:+33612345678") and "J%27arrive" in sms or "J'arrive" in sms
    assert run({"service": "whatsapp", "cible": "0612345678", "texte": "ok"})["url"].startswith("https://wa.me/33612345678")


def test_appareil_seulement():
    assert apps.available("mobile") and apps.available("client") and not apps.available("panel")
    out = asyncio.run(apps.call_tool("app_action", {"service": "maps", "cible": "x"}, {}, "panel"))
    assert out.startswith("Erreur")
