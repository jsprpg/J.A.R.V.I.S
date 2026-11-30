"""Accélération : consignes stables, taille de contexte fixe, mode léger, historique par blocs."""
import asyncio

from jarvis_server import llm
from jarvis_server.assistant import Assistant, assistant, light_select


def test_consignes_stables_dans_le_temps(monkeypatch):
    """Les consignes ne contiennent pas l'heure : identiques d'une minute à l'autre (cache d'Ollama réutilisé)."""
    a = assistant.system_message(None, True, "client")
    import jarvis_server.assistant as mod
    from datetime import datetime as real

    class Later(real):
        @classmethod
        def now(cls, tz=None):
            return real(2030, 1, 1, 23, 59)
    monkeypatch.setattr(mod, "datetime", Later)
    assert assistant.system_message(None, True, "client") == a
    assert "23:59" in Assistant.turn_note()


def test_outils_communs_en_premier():
    """Panel et PC partagent le même début de liste d'outils."""
    panel = [t["function"]["name"] for t in assistant.tools("panel")]
    pc = [t["function"]["name"] for t in assistant.tools("client")]
    assert pc[:len(panel) - 3] == panel[:len(panel) - 3]


def test_contexte_fixe(monkeypatch):
    llm.reset_contexts()
    assert llm.context_for("m", None) == llm.base_ctx()
    assert llm.context_for("m", 16384) == 16384
    assert llm.context_for("m", 8192) == 16384          # jamais plus petit : pas de rechargement
    llm.reset_contexts()
    assert llm.context_for("m", 4096) == llm.base_ctx()


def test_mode_leger():
    full = assistant.tools("mobile")
    simple = [t["function"]["name"] for t in light_select(full, "Bonjour", False)]
    assert set(simple) <= {"memory_save", "memory_forget", "web_search", "read_url"} and "read_url" in simple
    minuteur = [t["function"]["name"] for t in light_select(full, "Mets un minuteur pour les pâtes", False)]
    assert "timer_create" in minuteur and "app_action" not in minuteur
    garde = [t["function"]["name"] for t in light_select(full, "Merci", False, ["timer_create"])]
    assert "timer_create" in garde                       # la liste ne rétrécit pas dans une conversation


def test_profil_modele(monkeypatch):
    async def show(name):
        if name == "hybride":
            return {"model_info": {"qwen35.ssm.state_size": 128}, "template": ""}
        if name == "llama":
            return {"model_info": {}, "template": "{{- if and $.Tools $last }}"}
        return {"model_info": {"gemma4.attention.sliding_window": 1024}, "template": ""}
    monkeypatch.setattr(llm, "show_model", show)
    llm._PROFILES.clear()
    assert asyncio.run(llm.profile("hybride"))["recurrent"]
    assert asyncio.run(llm.profile("llama"))["tools_last"]
    p = asyncio.run(llm.profile("gemma"))
    assert not p["recurrent"] and not p["tools_last"]
    assert asyncio.run(llm.light_mode("hybride")) and not asyncio.run(llm.light_mode("gemma"))


def test_appel_outil_illisible():
    assert llm._bad_tool_call("expected element type <function> but have <parameter>")
    assert not llm._bad_tool_call("model not found")


def test_historique_par_blocs():
    from jarvis_server.db import db
    conv = "conv-blocs"
    starts = set()
    for i in range(30):
        db.add_message(conv, "panel", "user", f"q{i}")
        db.add_message(conv, "panel", "assistant", f"r{i}")
        h = Assistant._history(conv)
        assert h[0]["role"] == "user" and len(h) <= 20
        starts.add(h[0]["content"])
    assert len(starts) <= 9                              # le début n'avance que par blocs de 5 échanges
