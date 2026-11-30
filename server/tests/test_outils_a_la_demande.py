"""Mode léger : le modèle charge lui-même une famille d'outils qui ne lui avait pas été envoyée."""
import asyncio

from jarvis_server import llm
from jarvis_server.assistant import FAMILIES, assistant, more_tools


def test_more_tools():
    full = assistant.tools("panel")
    base = [t for t in full if t["function"]["name"] == "read_url"]
    tools, added = more_tools(full, base, "minuteurs")
    assert "timer_create" in added and len(tools) == 1 + len(added)
    assert more_tools(full, tools, "minuteurs")[1] == []          # rien en double
    assert more_tools(full, base, "inconnue") == (base, [])
    assert {"minuteurs", "code", "taches"} <= set(FAMILIES)


def test_le_modele_charge_les_minuteurs(monkeypatch):
    async def light(model):
        return True
    monkeypatch.setattr(llm, "light_mode", light)
    seen = []
    replies = iter([
        {"tool_calls": [{"function": {"name": "tools_more", "arguments": {"famille": "minuteurs"}}}]},
        {"tool_calls": [{"function": {"name": "timer_list", "arguments": {}}}]},
        {"content": "Vous n'avez aucun minuteur."},
    ])

    async def fake_chat(messages, tools=None, model=None, options=None, **k):
        seen.append({t["function"]["name"] for t in tools or []})
        return {"message": {"role": "assistant", **next(replies)}}
    monkeypatch.setattr(llm, "chat", fake_chat)
    r = asyncio.run(assistant.ask("Bonjour, tu vas bien ?", source="panel"))
    assert "timer_list" not in seen[0] and "tools_more" in seen[0]     # premier tour : liste réduite
    assert "timer_list" in seen[1]                                     # ajouté à la demande du modèle
    assert r["tools_used"] == ["tools_more", "timer_list"] and r["reply"] == "Vous n'avez aucun minuteur."
