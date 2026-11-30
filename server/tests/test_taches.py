"""Tâches de fond : actions sensibles mises en attente, validation, cycle complet, routes du panel."""
import asyncio

import pytest

from jarvis_server import agents, approvals, goalmode, llm
from jarvis_server.bus import bus


def test_actions_sensibles():
    for name in ("google_send", "telegram_send_message", "discord_send_dm", "google_add_event",
                 "homeassistant_call_service", "webhook_trigger", "microsoft_mark_read"):
        assert approvals.needs_approval(name), name
    for name in ("web_search", "google_list_unread", "google_agenda", "timer_create", "read_url"):
        assert not approvals.needs_approval(name), name


def test_envoi_mis_en_attente_puis_valide(monkeypatch):
    sent = []

    async def fake_call_tool(name, args):
        sent.append((name, args))
        return "Message envoyé."
    from jarvis_server.integrations import manager
    monkeypatch.setattr(manager, "call_tool", fake_call_tool)
    st = {"goal": "Prévenir Paul", "status": "paused", "cycle": 1, "history": [], "notes": []}
    goalmode.save("t-test01", st)
    run = goalmode.TaskUnit("t-test01").executor()
    out = asyncio.run(run("telegram_send_message", {"chat_id": "paul", "text": "J'arrive à 19 h"}))
    assert "attente" in out and not sent                       # rien n'est parti tout seul
    item = approvals.items("pending")[0]
    assert item["tool"] == "telegram_send_message" and "paul" in item["label"]
    done = asyncio.run(approvals.decide(item["id"], True))
    assert done["status"] == "done" and sent == [("telegram_send_message", {"chat_id": "paul", "text": "J'arrive à 19 h"})]
    assert "VALIDÉE" in goalmode.load("t-test01")["notes"][-1]  # l'objectif le saura au cycle suivant
    with pytest.raises(ValueError):
        asyncio.run(approvals.decide(item["id"], True))          # pas deux fois


def test_refus(monkeypatch):
    goalmode.save("t-test02", {"goal": "x", "status": "paused", "cycle": 1, "history": [], "notes": []})
    run = goalmode.TaskUnit("t-test02").executor()
    asyncio.run(run("google_add_event", {"title": "Dîner"}))
    item = next(a for a in approvals.items("pending") if a["goal"] == "t-test02")
    assert asyncio.run(approvals.decide(item["id"], False))["status"] == "refused"
    assert "REFUSÉE" in goalmode.load("t-test02")["notes"][-1]


def test_cycle_complet_jusqu_a_l_objectif(monkeypatch):
    """Faux modèle : écrit le plan, cherche sur le web, déclare l'objectif atteint ; la fin est annoncée."""
    steps = iter([
        {"tool_calls": [{"function": {"name": "goal_plan", "arguments": {"contenu": "- [ ] chercher"}}}]},
        {"tool_calls": [{"function": {"name": "get_datetime", "arguments": {}}}]},
        {"tool_calls": [{"function": {"name": "goal_done", "arguments": {"resume": "Voici le comparatif."}}}]},
        {"content": "Terminé : comparatif prêt."},
    ])

    async def fake_stream(messages, tools=None, model=None, options=None, think=None, on_delta=None):
        assert any(t["function"]["name"] == "goal_done" for t in tools)
        assert not any(t["function"]["name"].startswith("task_goal") for t in tools)   # pas de tâche dans la tâche
        return {"message": {"role": "assistant", **next(steps)}}
    monkeypatch.setattr(llm, "chat_stream", fake_stream)
    seen = []
    monkeypatch.setattr(bus, "publish", lambda topic, ev: seen.append((topic, ev)))

    async def scenario():
        t = goalmode.new_task("Compare trois aspirateurs robots")
        await asyncio.wait_for(agents._tasks[goalmode.unit(t["slug"]).key], 10)
        return t["slug"]
    slug = asyncio.run(scenario())
    st = goalmode.load(slug)
    assert st["status"] == "done" and st["result"] == "Voici le comparatif."
    assert goalmode.unit(slug).plan_get() == "- [ ] chercher"
    assert ("timer", {"type": "result", "id": "task-" + slug, "label": "Tâche terminée",
                      "say": "Voici le comparatif."}) in seen


def test_routes(client, token):
    H = {"Authorization": "Bearer " + token}
    d = client.get("/api/tasks", headers=H).json()
    assert {"tasks", "approvals", "pending", "journal"} <= set(d)
    assert client.post("/api/tasks", headers=H, json={"goal": "court"}).status_code == 400
    assert client.post("/api/agents/stop-all", headers=H).status_code == 200
    assert client.post("/api/approvals/inconnu", headers=H, json={"approve": True}).status_code == 409


def test_modele_injoignable_n_est_pas_un_cycle_vide(monkeypatch):
    """Ollama ne répond pas : la tâche s'arrête avec la bonne explication (pas « l'IA tourne en rond »)."""
    async def down(*a, **k):
        raise llm.OllamaError("Ollama injoignable : délai dépassé")
    monkeypatch.setattr(llm, "chat_stream", down)
    real_sleep = asyncio.sleep
    monkeypatch.setattr(goalmode.asyncio, "sleep", lambda s: real_sleep(0))

    async def scenario():
        t = goalmode.new_task("Trouve les horaires du Louvre")
        await asyncio.wait_for(agents._tasks[goalmode.unit(t["slug"]).key], 10)
        return t["slug"]
    st = goalmode.load(asyncio.run(scenario()))
    assert st["status"] == "blocked" and st["cycle"] == 3
    assert "n'a pas répondu" in st["result"]
