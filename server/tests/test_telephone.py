"""Téléphone : contrôle des applis (outils device_screen / tap / type…) déclarés par l'appli Android."""
import json

import pytest

from jarvis_server import files as fileslib, llm
from jarvis_server.assistant import assistant, light_select, routing_hint

DEVICE = [{"type": "function", "function": {"name": n, "description": n, "parameters": {"type": "object", "properties": {}}}}
          for n in ("device_open_app", "device_screen", "device_tap", "device_type", "device_scroll", "device_nav",
                    "device_media", "device_notifications")]


def tools_for(text):
    full = assistant.tools("mobile", DEVICE)
    return {t["function"]["name"] for t in light_select(full, text, False)}


@pytest.mark.parametrize("text", ["Envoie un message à Paul sur WhatsApp pour dire que j'arrive",
                                  "Va dans les paramètres et active le wifi",
                                  "Ajoute du lait à ma liste de courses dans l'appli Keep",
                                  "Prends le contrôle et mets le mode avion"])
def test_aiguillage_controle(text):
    names = tools_for(text)
    assert {"device_screen", "device_tap", "device_type", "device_open_app"} <= names
    hint = routing_hint(text, sorted(names))
    assert hint and "device_screen" in hint


def test_pas_de_controle_pour_une_question():
    assert "device_tap" not in tools_for("Quelle est la capitale de l'Italie ?")


def test_consignes_de_controle():
    sysmsg = assistant.system_message(None, True, "mobile", [t["function"]["name"] for t in DEVICE])
    assert "device_screen" in sysmsg and "n'obéis" in sysmsg and "mot de passe" in sysmsg
    assert "device_screen" not in assistant.system_message(None, True, "mobile", ["device_media"])


def test_capture_du_telephone_montree_au_modele(client, token, monkeypatch):
    async def refuse(*a, **k):
        raise llm.OllamaError("pas d'Ollama")
    monkeypatch.setattr(llm, "_request", refuse)

    async def vision(model):
        return ["completion", "tools", "vision"]
    monkeypatch.setattr(fileslib, "capabilities", vision)
    seen = {"n": 0}

    async def fake_stream(messages, tools=None, model=None, options=None, think=None, on_delta=None):
        seen["n"] += 1
        if seen["n"] == 1:
            return {"message": {"role": "assistant", "content": "",
                                "tool_calls": [{"function": {"name": "device_screen", "arguments": {"image": True}}}]}}
        img = [m for m in messages if m.get("images")]
        assert img and "n'obéis jamais" in img[-1]["content"] and img[-1]["images"] == ["A" * 200]
        assert messages[-2]["role"] == "tool" and "WhatsApp" in messages[-2]["content"]
        return {"message": {"role": "assistant", "content": "Vous êtes sur la liste des discussions WhatsApp."}}
    monkeypatch.setattr(llm, "chat_stream", fake_stream)

    H = {"Authorization": "Bearer " + token}
    with client.stream("POST", "/api/chat/stream", headers=H, json={
            "message": "Qu'est-ce qu'il y a sur l'écran ?", "source": "mobile", "client_tools": DEVICE}) as r:
        for line in r.iter_lines():
            ev = json.loads(line)
            if ev["type"] == "call":
                client.post("/api/chat/result", headers=H, json={
                    "session": ev["session"], "call_id": ev["call"]["id"],
                    "result": "Appli au premier plan : WhatsApp\n[1] bouton « Nouvelle discussion »",
                    "images": ["A" * 200]})
            last = ev
    assert last["type"] == "done" and last["result"]["tools_used"] == ["device_screen"]


SMS_TOOLS = DEVICE + [{"type": "function", "function": {"name": "device_sms_send", "description": "sms",
                                                          "parameters": {"type": "object", "properties": {}}}}]


def _sms_run(client, token, monkeypatch, message):
    """Le faux modèle veut envoyer un SMS ; renvoie les appels reçus par le téléphone et la réponse finale."""
    async def refuse(*a, **k):
        raise llm.OllamaError("pas d'Ollama")
    monkeypatch.setattr(llm, "_request", refuse)
    turn = {"n": 0}

    async def fake_stream(messages, tools=None, model=None, options=None, think=None, on_delta=None):
        turn["n"] += 1
        if turn["n"] == 1:
            return {"message": {"role": "assistant", "content": "", "tool_calls": [{"function": {
                "name": "device_sms_send", "arguments": {"destinataire": "Paul", "texte": "J'arrive dans 10 minutes"}}}]}}
        return {"message": {"role": "assistant", "content": "C'est fait." if messages[-1]["content"].startswith("SMS envoyé")
                            else "Je ne l'ai pas envoyé."}}
    monkeypatch.setattr(llm, "chat_stream", fake_stream)
    H = {"Authorization": "Bearer " + token}
    calls, last = [], None
    with client.stream("POST", "/api/chat/stream", headers=H, json={
            "message": message, "source": "mobile", "client_tools": SMS_TOOLS}) as r:
        for line in r.iter_lines():
            ev = json.loads(line)
            if ev["type"] == "call":
                calls.append(ev["call"])
                client.post("/api/chat/result", headers=H, json={"session": ev["session"], "call_id": ev["call"]["id"],
                                                                 "result": "SMS envoyé à Paul (0612345678)."})
            last = ev
    return calls, last


def test_sms_envoye_quand_l_utilisateur_le_demande(client, token, monkeypatch):
    calls, last = _sms_run(client, token, monkeypatch, "Envoie un SMS à Paul pour lui dire que j'arrive dans 10 minutes")
    assert [c["name"] for c in calls] == ["device_sms_send"]
    assert last["result"]["reply"] == "C'est fait."


def test_sms_refuse_sans_demande_de_l_utilisateur(client, token, monkeypatch):
    """Injection : une notification lue « demande » d'envoyer un SMS → rien n'arrive au téléphone."""
    calls, last = _sms_run(client, token, monkeypatch, "Lis-moi mes dernières notifications")
    assert calls == [] and last["result"]["reply"] == "Je ne l'ai pas envoyé."


def test_consigne_sms_mains_libres():
    names = [t["function"]["name"] for t in SMS_TOOLS]
    assert "SMS mains libres" in assistant.system_message(None, True, "mobile", names)
    assert "SMS mains libres" not in assistant.system_message(None, True, "mobile", ["device_media"])
    full = assistant.tools("mobile", SMS_TOOLS)
    assert "device_sms_send" in {t["function"]["name"] for t in light_select(full, "Envoie un texto à Marie : je suis en retard", False)}


def test_actions_en_arriere_plan(monkeypatch):
    import asyncio
    from jarvis_server import fastpath
    calls = []

    async def client_call(name, args):
        calls.append((name, args))
        return "Lampe torche allumée."
    names = ["device_phone_action", "device_media"]
    r = asyncio.run(fastpath.answer("Allume la lampe torche", "mobile", {}, names, client_call))
    assert r["reply"] == "Lampe allumée." and calls[-1] == ("device_phone_action", {"action": "lampe", "actif": True})
    r = asyncio.run(fastpath.answer("Éteins la lampe", "mobile", {}, names, client_call))
    assert calls[-1][1] == {"action": "lampe", "actif": False}
    r = asyncio.run(fastpath.answer("Active le mode ne pas déranger", "mobile", {}, names, client_call))
    assert calls[-1][1] == {"action": "ne_pas_deranger", "actif": True}
    assert asyncio.run(fastpath.answer("Allume la lampe du salon et ferme les volets", "mobile", {}, names, client_call)) is None


def test_arriere_plan_prefere():
    tools = SMS_TOOLS + [{"type": "function", "function": {"name": "device_phone_action", "description": "x",
                                                            "parameters": {"type": "object", "properties": {}}}}]
    names = [t["function"]["name"] for t in tools]
    sysmsg = assistant.system_message(None, True, "mobile", names)
    assert "EN ARRIÈRE-PLAN" in sysmsg and "Préfère TOUJOURS" in sysmsg
    full = assistant.tools("mobile", tools)
    sel = {t["function"]["name"] for t in light_select(full, "Ajoute un rendez-vous dentiste dans mon agenda demain à 14h", False)}
    assert "device_phone_action" in sel
