"""Initiatives : briefing du matin (contenu, programmation, annonce), échéances du courrier, tâche bloquée annoncée."""
import asyncio
import json
from datetime import date, datetime, timedelta

import pytest

from jarvis_server import initiatives, llm, maildigest
from jarvis_server.bus import bus
from jarvis_server.config import config
from jarvis_server.db import db

LUNDI = datetime(2026, 11, 30, 7, 31)            # le 30/11/2026 est un lundi


@pytest.fixture(autouse=True)
def propre(monkeypatch):
    initiatives.DEADLINES_PATH.unlink(missing_ok=True)
    initiatives.STATE_PATH.unlink(missing_ok=True)
    monkeypatch.setitem(config.data, "initiatives", {"briefing": {
        "enabled": True, "time": "07:30", "days": [0, 1, 2, 3, 4], "city": "Lorient", "last_auto": ""}})
    yield
    initiatives.DEADLINES_PATH.unlink(missing_ok=True)
    initiatives.STATE_PATH.unlink(missing_ok=True)


# ----- programmation horaire -------------------------------------------------------------------------------
def test_heure_du_briefing():
    c = config.data["initiatives"]["briefing"]
    assert initiatives.due(LUNDI, c)
    assert not initiatives.due(LUNDI.replace(hour=7, minute=29), c)          # trop tôt
    assert not initiatives.due(LUNDI.replace(hour=10, minute=0), c)          # serveur éteint : trop tard (> 2 h)
    assert not initiatives.due(LUNDI + timedelta(days=5), c)                 # samedi non coché
    assert not initiatives.due(LUNDI, {**c, "last_auto": "2026-11-30"})      # déjà fait aujourd'hui
    assert not initiatives.due(LUNDI, {**c, "enabled": False})
    assert initiatives.due(LUNDI + timedelta(days=5), {**c, "days": []})     # aucun jour coché = tous les jours


def test_prochain_briefing():
    assert initiatives.next_run(LUNDI.replace(hour=6)) == "2026-11-30T07:30"
    assert initiatives.next_run(datetime(2026, 12, 4, 10, 0)) == "2026-12-07T07:30"   # vendredi matin, déjà passé → lundi


# ----- échéances repérées dans le courrier ---------------------------------------------------------------------
def test_echeances_notees_et_filtrees():
    today = LUNDI.date()
    n = initiatives.note_deadlines([
        {"key": "g:1", "date": "2026-12-01", "what": "Payer la facture d'électricité", "sender": "EDF"},
        {"key": "g:2", "date": "2026-11-01", "what": "Échéance passée"},
        {"key": "g:3", "date": "pas une date", "what": "Illisible"},
        {"key": "g:4", "date": "2026-12-20", "what": "Renouveler le passeport"},
    ], today=today)
    assert n == 2
    proches = initiatives.upcoming(today)
    assert [d["key"] for d in proches] == ["g:1"]                            # dans les 7 jours seulement
    assert "demain : Payer la facture d'électricité (e-mail de EDF)" in initiatives._deadlines_text(today)


def test_tri_des_mails_repere_l_echeance(monkeypatch):
    class Boite:
        id, name, account = "boite", "Gmail", "moi@exemple.fr"

        def c(self, k):
            return ""
    reponse = {"mails": [{"n": 1, "categorie": "important", "suspect": False, "resume": "Facture à régler avant le 3 décembre",
                          "raison": "paiement", "reponse_utile": False, "proposition_reponse": "",
                          "echeance": "2026-12-03"}]}
    vu = {}

    async def chat(messages, tools=None, model=None, options=None, fmt=None, think=None):
        vu["fmt"], vu["prompt"] = fmt, messages[1]["content"]
        return {"message": {"content": json.dumps(reponse)}, "model": "m"}
    monkeypatch.setattr(llm, "chat", chat)
    mail = {"id": "x1", "ts": datetime.now().timestamp(), "sender": "Free <factures@free.fr>", "subject": "Votre facture",
            "body": "Merci de régler votre facture avant le 3 décembre."}
    verdicts = asyncio.run(maildigest._llm_batch(Boite(), [mail]))
    assert "echeance" in vu["fmt"]["properties"]["mails"]["items"]["required"]
    assert str(datetime.now().year) in vu["prompt"]                          # l'année aide à dater « vendredi »
    assert verdicts[0]["deadline"] == "2026-12-03"
    maildigest._note_deadlines(Boite(), [mail], verdicts)
    assert initiatives.deadlines()[0]["key"] == "boite:x1" and initiatives.deadlines()[0]["sender"] == "Free"


# ----- contenu du briefing ----------------------------------------------------------------------------------
@pytest.fixture
def sources(monkeypatch):
    """Agenda, météo, e-mails et minuteurs simulés."""
    from jarvis_server import timers, websearch
    from jarvis_server.integrations import manager

    class Agenda:
        enabled, name = True, "Google"

        async def agenda(self):
            return "lun. 30/11 10:00 : Dentiste — Lorient"
    monkeypatch.setitem(manager.instances, "agenda-test", Agenda())

    async def run(q, n=6, read=True, lang=None, override=None):
        assert "Lorient" in q
        return {"results": [{"title": "Météo Lorient", "url": "https://meteo.exemple", "snippet": "Pluie, 11 °C"}],
                "engines": ["test"], "issues": [], "pages": []}
    monkeypatch.setattr(websearch, "enabled", lambda: True)
    monkeypatch.setattr(websearch, "run", run)
    monkeypatch.setattr(maildigest, "sources", lambda: [object()])
    mail = {"category": "important", "suspect": 0, "ts": LUNDI.timestamp() - 3600, "sender": "Claire <claire@exemple.fr>",
            "subject": "Réunion", "summary": "Claire demande de décaler la réunion", "reply": "Bien reçu"}
    arnaque = {**mail, "suspect": 1, "subject": "Votre colis bloqué", "summary": "Payer 2 € de frais"}
    monkeypatch.setattr(db, "digest_items", lambda period: [mail, arnaque])
    due = (LUNDI + timedelta(hours=4)).timestamp()
    monkeypatch.setattr(timers, "items", lambda include_done=False: [
        {"status": "actif", "due": due, "kind": "alarme", "label": "Appeler le garage"},
        {"status": "actif", "due": due + 86400 * 2, "kind": "alarme", "label": "Pas aujourd'hui"}])
    initiatives.note_deadlines([{"key": "g:1", "date": "2026-12-01", "what": "Payer la facture d'électricité"}],
                               today=LUNDI.date())


def test_contenu_rassemble(sources):
    s = asyncio.run(initiatives.gather(LUNDI))
    assert "Dentiste" in s["agenda"] and "11 °C" in s["meteo"]
    assert "Claire demande de décaler la réunion" in s["mails"] and "colis" not in s["mails"]   # arnaque écartée
    assert "demain" in s["echeances"] and "11:31 : alarme « Appeler le garage »" in s["minuteurs"]
    assert "Pas aujourd'hui" not in s["minuteurs"]


def test_briefing_annonce_et_garde(sources, monkeypatch):
    vu = {}

    async def chat(messages, tools=None, model=None, options=None, fmt=None, think=None):
        vu["prompt"] = messages[1]["content"]
        return {"message": {"content": "Bonjour monsieur. Dentiste à 10 h, pluie et 11 degrés."}, "model": "m"}
    monkeypatch.setattr(llm, "chat", chat)
    seq = bus.seq
    res = asyncio.run(initiatives.briefing(now=LUNDI))
    for attendu in ("Dentiste", "11 °C", "Payer la facture", "Claire", "Appeler le garage", "lundi 30/11/2026"):
        assert attendu in vu["prompt"]
    ev = [e for e in bus.events if e["seq"] > seq and e["topic"] == "timer"]
    assert ev and ev[-1]["type"] == "result" and ev[-1]["label"] == "Briefing du matin"
    assert ev[-1]["say"] == res["text"] == "Bonjour monsieur. Dentiste à 10 h, pluie et 11 degrés."
    hist = db.conversation("briefing-2026-11-30")
    assert hist[-1]["role"] == "assistant" and hist[-1]["content"] == res["text"]
    assert initiatives.last_briefing()["text"] == res["text"]


def test_briefing_sans_ollama(sources, no_ollama):
    res = asyncio.run(initiatives.briefing(announce=False, now=LUNDI))
    assert "Dentiste" in res["text"] and "Appeler le garage" in res["text"]   # version simple, sans IA


def test_bouton_tester_maintenant(client, token, monkeypatch):
    async def chat(*a, **k):
        return {"message": {"content": "Bonjour monsieur, rien de particulier aujourd'hui."}, "model": "m"}
    monkeypatch.setattr(llm, "chat", chat)
    h = {"Authorization": "Bearer " + token}
    monkeypatch.setitem(config.data["initiatives"]["briefing"], "city", "")
    r = client.post("/api/initiatives/briefing/test", headers=h)
    assert r.status_code == 200 and r.json()["text"].startswith("Bonjour monsieur")
    o = client.get("/api/initiatives", headers=h).json()
    assert o["last"]["text"] == r.json()["text"] and o["briefing"]["time"] == "07:30"


# ----- tâche de fond bloquée : annoncée sur le PC et le téléphone ------------------------------------------------
def test_tache_bloquee_annoncee(monkeypatch):
    from jarvis_server import agents, goalmode

    async def echec(*a, **k):
        raise RuntimeError("modèle introuvable")
    monkeypatch.setattr(agents, "run", echec)
    vraie_pause = asyncio.sleep
    monkeypatch.setattr(asyncio, "sleep", lambda *_a, **_k: vraie_pause(0))
    slug = "t-test01"
    goalmode.save(slug, {"goal": "Comparer trois aspirateurs", "status": "running", "cycle": 0, "history": [],
                         "notes": []})
    seq = bus.seq
    asyncio.run(goalmode._loop(slug))
    ev = [e for e in bus.events if e["seq"] > seq and e["topic"] == "timer" and e.get("type") == "result"]
    assert ev and ev[-1]["label"] == "Tâche bloquée" and "Comparer trois aspirateurs" in ev[-1]["say"]
    assert goalmode.load(slug)["status"] == "blocked"
    goalmode.clear(slug)
