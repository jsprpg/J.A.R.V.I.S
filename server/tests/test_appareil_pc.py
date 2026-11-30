"""Logiciel PC : regarder l'écran (sur demande) et fichiers de l'utilisateur — aiguillage, mode léger, consignes et
capture montrée au modèle (sans Ollama)."""
import json

import pytest

from jarvis_server import files as fileslib, llm
from jarvis_server.assistant import assistant, light_select, routing_hint


def tool(name):
    return {"type": "function", "function": {"name": name, "description": name,
                                             "parameters": {"type": "object", "properties": {}}}}


PC = [tool(n) for n in ("device_open_app", "device_list_apps", "device_media", "device_screenshot",
                        "device_file_search", "device_file_list", "device_file_open", "device_file_action")]
NAMES = [t["function"]["name"] for t in PC]


@pytest.mark.parametrize("text", [
    "Regarde mon écran", "Qu'est-ce qui ne va pas sur mon écran ?", "Tu peux lire l'erreur affichée sur l'écran ?",
    "Aide-moi avec cette fenêtre", "Fais une capture d'écran", "Sur mon écran, que se passe-t-il ?"])
def test_ecran_aiguille(text):
    hint = routing_hint(text, NAMES + ["app_action"])
    assert hint and "device_screenshot" in hint
    names = [t["function"]["name"] for t in light_select(PC, text, False)]
    assert "device_screenshot" in names and "device_file_action" not in names


@pytest.mark.parametrize("text", ["Éteins l'écran du salon", "Quelle taille d'écran choisir pour un PC ?",
                                  "Bonjour", "Monte le son"])
def test_ecran_pas_sans_demande(text):
    assert "device_screenshot" not in (routing_hint(text, NAMES + ["app_action"]) or "")
    assert "device_screenshot" not in [t["function"]["name"] for t in light_select(PC, text, False)]


@pytest.mark.parametrize("text", [
    "Cherche le fichier facture EDF", "Qu'est-ce qu'il y a dans mes téléchargements ?",
    "Renomme scan001.pdf en carte grise", "Déplace la photo dans Documents", "Mets ce fichier à la corbeille",
    "Crée un nouveau dossier Factures sur le bureau", "Supprime le fichier brouillon.txt"])
def test_fichiers_du_pc_aiguilles(text):
    hint = routing_hint(text, NAMES + ["files_list", "file_search", "file_read"])
    assert hint and "device_file_search" in hint
    assert "files_list" not in hint                   # pas les fichiers reçus par le serveur
    names = [t["function"]["name"] for t in light_select(PC, text, False)]
    assert "device_file_action" in names and "device_screenshot" not in names


def test_mode_leger_applis_sans_fichiers():
    names = [t["function"]["name"] for t in light_select(PC, "Monte le son", False)]
    assert "device_media" in names and not any(n.startswith(("device_file_", "device_screenshot")) for n in names)


def test_fichiers_recus_inchanges():
    hint = routing_hint("Résume ce PDF", ["files_list", "file_search", "file_read"] + NAMES)
    assert "files_list" in hint and "device_file" not in hint


def test_consignes_pc():
    pc = assistant.system_message(None, True, "client", NAMES)
    assert "device_screenshot" in pc and "Corbeille" in pc
    mobile = assistant.system_message(None, True, "mobile", ["device_open_app", "device_media"])
    assert "device_screenshot" not in mobile and "device_file" not in mobile


SHOT = "/9j/" + "A" * 400                                # « image » base64 factice


def _flux(client, token, monkeypatch, vision):
    async def caps(model):
        return ["completion", "tools"] + (["vision"] if vision else [])
    monkeypatch.setattr(fileslib, "capabilities", caps)

    async def refuse(*a, **k):
        raise llm.OllamaError("pas d'Ollama")
    monkeypatch.setattr(llm, "_request", refuse)
    seen = {}

    async def fake_stream(messages, tools=None, model=None, options=None, think=None, on_delta=None):
        if "n" not in seen:
            seen["n"] = 1
            return {"message": {"role": "assistant", "content": "", "tool_calls": [
                {"function": {"name": "device_screenshot", "arguments": {}}}]}}
        seen["messages"] = messages
        text = "Je vois votre bureau, Monsieur."
        await on_delta("text", text)
        return {"message": {"role": "assistant", "content": text}}
    monkeypatch.setattr(llm, "chat_stream", fake_stream)
    H = {"Authorization": "Bearer " + token}
    with client.stream("POST", "/api/chat/stream", headers=H,
                       json={"message": "Regarde mon écran", "source": "client", "client_tools": PC}) as r:
        for line in r.iter_lines():
            ev = json.loads(line)
            if ev["type"] == "call":
                assert ev["call"]["name"] == "device_screenshot"
                client.post("/api/chat/result", headers=H, json={
                    "session": ev["session"], "call_id": ev["call"]["id"],
                    "result": "Capture de l'écran principal (2560×1440 px).", "images": [SHOT]})
    return seen["messages"]


def test_capture_montree_au_modele(client, token, monkeypatch):
    messages = _flux(client, token, monkeypatch, vision=True)
    assert messages[-2]["role"] == "tool" and "Capture" in messages[-2]["content"]
    assert messages[-1]["role"] == "user" and messages[-1]["images"] == [SHOT]
    assert "Capture de mon écran" in messages[-1]["content"] and "blender" not in messages[-1]["content"]


def test_capture_sans_vision(client, token, monkeypatch):
    messages = _flux(client, token, monkeypatch, vision=False)
    assert messages[-1]["role"] == "tool" and "ne voit pas les images" in messages[-1]["content"]
    assert not any(m.get("images") for m in messages)
