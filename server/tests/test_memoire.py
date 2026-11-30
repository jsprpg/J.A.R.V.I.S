"""Mémoire automatique : extraction (modèle simulé), filtrage des secrets, doublons, mises à jour, file d'attente."""
import asyncio
import json
import time

import pytest

from jarvis_server import llm, memauto
from jarvis_server.assistant import load_memories, save_memories
from jarvis_server.db import db


@pytest.fixture(autouse=True)
def propre():
    """Chaque test part d'une mémoire vide et d'une file d'attente vide."""
    save_memories([])
    memauto._state.clear()
    memauto.STATE_PATH.unlink(missing_ok=True)
    memauto._last_activity = 0.0
    memauto._open = 0
    yield
    save_memories([])
    memauto._state.clear()
    memauto.STATE_PATH.unlink(missing_ok=True)


def modele(monkeypatch, reponses, delai=0.0):
    """Modèle simulé : renvoie les réponses JSON données, dans l'ordre, et garde les appels reçus."""
    appels = []

    async def chat(messages, tools=None, model=None, options=None, fmt=None, think=None):
        appels.append({"messages": messages, "fmt": fmt, "think": think, "options": options})
        if delai:
            await asyncio.sleep(delai)
        rep = reponses[min(len(appels), len(reponses)) - 1]
        return {"message": {"content": json.dumps(rep, ensure_ascii=False)}, "model": "modele-de-test"}
    monkeypatch.setattr(llm, "chat", chat)
    return appels


def fait(texte, remplace="", sensible=False, type_="autre"):
    return {"fait": texte, "type": type_, "remplace": remplace, "sensible": sensible}


# ----- filtres ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("texte", [
    "Le mot de passe de sa box est Soleil42",
    "Son code PIN est 4589",
    "Le digicode de l'immeuble est A1234",
    "Sa carte bancaire : 4970 1234 5678 9012",
    "Son IBAN est FR76 3000 6000 0112 3456 7890 189",
    "Sa clé API est sk_live_abcdef1234567890XYZ",
    "Le numéro de téléphone de sa mère est le 06 12 34 56 78",
])
def test_secrets_refuses(texte):
    assert memauto.is_secret(texte)
    items, bilan = memauto.merge([fait(texte)], [])
    assert items == [] and bilan["rejected"] == 1


def test_faits_ordinaires_acceptes():
    for texte in ("L'utilisateur habite à Lorient depuis 2019", "Sa sœur s'appelle Marie",
                  "L'utilisateur préfère des réponses courtes"):
        assert not memauto.is_secret(texte)


def test_information_sensible_sur_un_tiers_refusee():
    items, bilan = memauto.merge([fait("Son collègue Paul est en dépression", sensible=True)], [])
    assert items == [] and bilan["rejected"] == 1


# ----- doublons et mises à jour ----------------------------------------------------------------------------
def test_doublon_formule_autrement():
    connus = [{"id": "a1", "fact": "Je m'appelle Tony", "created": "2026-01-01T10:00:00"}]
    items, bilan = memauto.merge([fait("L'utilisateur s'appelle Tony.")], connus)
    assert items == connus and bilan["duplicates"] == 1 and not bilan["added"]


def test_doublons_dans_la_meme_reponse():
    items, bilan = memauto.merge([fait("L'utilisateur a un chat nommé Félix"),
                                  fait("L'utilisateur a un chat nommé Felix")], [])
    assert len(items) == 1 and bilan["duplicates"] == 1


def test_mise_a_jour_d_un_fait_qui_change():
    connus = [{"id": "b2", "fact": "L'utilisateur habite à Rennes", "created": "2026-01-01T10:00:00"}]
    items, bilan = memauto.merge([fait("L'utilisateur habite désormais à Lorient", remplace="b2")], connus,
                                 now="2026-11-30T09:00:00")
    assert len(items) == 1 and items[0]["id"] == "b2"
    assert items[0]["fact"] == "L'utilisateur habite désormais à Lorient"
    assert items[0]["auto"] is True and items[0]["updated"] == "2026-11-30T09:00:00"
    assert items[0]["created"] == "2026-01-01T10:00:00"
    assert bilan["updated"][0]["before"] == "L'utilisateur habite à Rennes"


def test_nouveau_fait_marque_auto_et_date():
    items, bilan = memauto.merge([fait("L'utilisateur joue du piano le dimanche", remplace="inconnu")], [],
                                 now="2026-11-30T09:00:00")
    assert items[0]["auto"] is True and items[0]["created"] == "2026-11-30T09:00:00" and len(items[0]["id"]) == 6


def test_fait_oublie_pas_reappris():
    items, bilan = memauto.merge([fait("L'utilisateur aime le jazz")], [],
                                 [memauto._norm("L'utilisateur aime le jazz.")])
    assert items == [] and bilan["duplicates"] == 1


def test_au_plus_cinq_faits():
    items, bilan = memauto.merge([fait(f"L'utilisateur collectionne les objets numéro {c}") for c in "ABCDEFGH"], [])
    assert len(bilan["added"]) <= memauto.MAX_FACTS


# ----- extraction de bout en bout (modèle simulé) ----------------------------------------------------------------
def test_extraction_d_une_conversation(monkeypatch):
    conv = "conv-memoire-1"
    db.add_message(conv, "panel", "user", "Ma sœur Julie vient dîner samedi, elle est végétarienne. "
                                          "Mon code de carte est 1234 5678 9012 3456.")
    db.add_message(conv, "panel", "assistant", "Voici votre e-mail de la banque : votre conseiller s'appelle Bernard.")
    memauto.note(conv, "panel")
    assert conv in memauto._st()["pending"]
    appels = modele(monkeypatch, [{"faits": [
        fait("Sa sœur s'appelle Julie", type_="proche"),
        fait("Sa sœur Julie est végétarienne", type_="proche"),
        fait("Le code de sa carte est 1234 5678 9012 3456"),
    ]}])
    bilan = asyncio.run(memauto.process(conv))
    mems = load_memories()
    assert [m["fact"] for m in mems] == ["Sa sœur s'appelle Julie", "Sa sœur Julie est végétarienne"]
    assert all(m["auto"] for m in mems) and bilan["rejected"] == 1
    # sortie structurée, sans réflexion ; seuls les messages de l'utilisateur, nombres masqués
    assert appels[0]["fmt"] == memauto.SCHEMA and appels[0]["think"] is False
    prompt = appels[0]["messages"][1]["content"]
    assert "Julie" in prompt and "Bernard" not in prompt and "9012" not in prompt
    assert conv not in memauto._st()["pending"]
    # rien de nouveau dans la conversation : pas de nouvel appel au modèle
    memauto.note(conv, "panel")
    db.add_message(conv, "panel", "user", "ok")
    asyncio.run(memauto.process(conv))
    assert len(appels) == 1 and len(load_memories()) == 2


def test_souvenirs_connus_donnes_au_modele(monkeypatch):
    save_memories([{"id": "c3", "fact": "L'utilisateur travaille chez Airbus", "created": "2026-01-01T10:00:00"}])
    conv = "conv-memoire-2"
    db.add_message(conv, "mobile", "user", "J'ai quitté Airbus, je travaille maintenant chez Naval Group.")
    memauto.note(conv, "mobile")
    appels = modele(monkeypatch, [{"faits": [fait("L'utilisateur travaille chez Naval Group", remplace="c3")]}])
    asyncio.run(memauto.process(conv))
    assert "[c3] L'utilisateur travaille chez Airbus" in appels[0]["messages"][1]["content"]
    mems = load_memories()
    assert len(mems) == 1 and mems[0]["id"] == "c3" and "Naval Group" in mems[0]["fact"]


def test_reponse_illisible_sans_degat(monkeypatch):
    conv = "conv-memoire-3"
    db.add_message(conv, "panel", "user", "J'adore les randonnées en montagne l'été.")
    memauto.note(conv, "panel")

    async def chat(*a, **k):
        return {"message": {"content": "pas du JSON"}, "model": "m"}
    monkeypatch.setattr(llm, "chat", chat)
    asyncio.run(memauto.process(conv))
    assert load_memories() == []


def test_messageries_exclues():
    memauto.note("discord:1:bob", "discord")
    memauto.note("timer-x", "timer")
    assert memauto._st()["pending"] == {}


def test_desactivee(monkeypatch):
    from jarvis_server.config import config
    monkeypatch.setitem(config.data, "memory_auto", {"enabled": False, "idle_minutes": 3})
    memauto.note("conv-off", "panel")
    assert memauto._st()["pending"] == {}


# ----- file d'attente : jamais pendant une conversation ------------------------------------------------------------
def test_attend_le_calme(monkeypatch):
    conv = "conv-memoire-4"
    db.add_message(conv, "panel", "user", "Je me lève tous les jours à 6 h pour courir.")
    memauto.note(conv, "panel")                     # vient de parler : Jarvis n'est pas inactif
    appels = modele(monkeypatch, [{"faits": [fait("L'utilisateur court tous les matins à 6 h")]}])
    assert asyncio.run(memauto.tick()) is False and appels == []
    memauto._last_activity = time.time() - 600      # 10 minutes plus tard
    memauto._st()["pending"][conv] = time.time() - 600
    assert asyncio.run(memauto.tick()) is True and len(appels) == 1
    assert load_memories()[0]["fact"] == "L'utilisateur court tous les matins à 6 h"


def test_jamais_pendant_une_reponse_longue(monkeypatch):
    """Une réponse qui dure plus longtemps que le délai d'inactivité (modèle lent) : pas d'extraction en parallèle."""
    conv = "conv-memoire-6"
    db.add_message(conv, "panel", "user", "Je joue de la guitare depuis vingt ans.")
    memauto.note(conv, "panel")
    memauto._st()["pending"][conv] = time.time() - 600
    appels = modele(monkeypatch, [{"faits": []}])
    memauto.touch()                                  # une autre question est en cours…
    memauto._last_activity = time.time() - 600       # … depuis 10 minutes
    assert memauto.busy() and asyncio.run(memauto.tick()) is False and appels == []
    memauto.release()                                # réponse terminée : on attend de nouveau le calme
    assert not memauto.busy() and asyncio.run(memauto.tick()) is False
    memauto._last_activity = time.time() - 600
    assert asyncio.run(memauto.tick()) is True and len(appels) == 1


def test_une_question_interrompt_l_extraction(monkeypatch):
    conv = "conv-memoire-5"
    db.add_message(conv, "panel", "user", "Je prépare un voyage au Japon pour avril.")
    memauto.note(conv, "panel")
    memauto._last_activity = time.time() - 600
    memauto._st()["pending"][conv] = time.time() - 600
    modele(monkeypatch, [{"faits": [fait("L'utilisateur prépare un voyage au Japon en avril")]}], delai=0.5)

    async def scenario():
        t = asyncio.ensure_future(memauto.tick())
        await asyncio.sleep(0.1)
        memauto.touch()                             # l'utilisateur pose une question
        return await t
    assert asyncio.run(scenario()) is False
    assert load_memories() == [] and conv in memauto._st()["pending"]   # reprise plus tard


# ----- panel ---------------------------------------------------------------------------------------------------
def test_oublier_les_faits_automatiques(client, token):
    save_memories([{"id": "m1", "fact": "Je préfère le thé", "created": "2026-01-01T10:00:00"},
                   {"id": "m2", "fact": "L'utilisateur aime le jazz", "created": "2026-01-02T10:00:00", "auto": True}])
    h = {"Authorization": "Bearer " + token}
    assert [m.get("auto", False) for m in client.get("/api/memories", headers=h).json()] == [False, True]
    r = client.post("/api/memories/forget-auto", headers=h)
    assert r.status_code == 200 and r.json()["removed"] == 1
    assert [m["id"] for m in load_memories()] == ["m1"]
    assert memauto._norm("L'utilisateur aime le jazz") in memauto._st()["forgotten"]


def test_reglage_modifiable(client, token):
    h = {"Authorization": "Bearer " + token}
    assert client.get("/api/config", headers=h).json()["memory_auto"]["enabled"] is True
    assert client.get("/api/initiatives", headers=h).json()["memory"]["enabled"] is True
