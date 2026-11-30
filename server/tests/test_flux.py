"""Voix en continu : découpage en phrases et route /api/chat/stream (avec un outil de l'appareil)."""
import json

from jarvis_server import llm
from jarvis_server.chatstream import SentenceSplitter, speakable


def split(chunks):
    out = []
    sp = SentenceSplitter(out.append)
    for c in chunks:
        sp.feed(c)
    sp.flush()
    return out


def test_premiere_phrase_tout_de_suite():
    out = []
    sp = SentenceSplitter(out.append)
    sp.feed("Bonjour Monsieur. Je ")
    assert out == ["Bonjour Monsieur."]               # partie avant la fin de la réponse


def test_phrases_regroupees_et_propres():
    out = split(["Voici. ", "La **capitale** est Canberra. Elle compte ", "450 000 habitants, voir https://x.org. ",
                 "M. Dupont confirme. Fin"])
    assert out[0] == "Voici. La capitale est Canberra."   # « Voici. » seul est trop court pour partir seul
    assert all("**" not in s and "http" not in s for s in out)
    assert "M." not in [s[-2:] for s in out]          # pas de coupure après « M. »
    assert " ".join(out).endswith("Fin")


def test_long_debut_coupe_a_la_virgule():
    out = split(["Érigée par Gustave Eiffel pour l'Exposition universelle de 1889, cette tour ",
                 "de fer devait être démontée vingt ans plus tard. Elle est restée."])
    assert out[0] == "Érigée par Gustave Eiffel pour l'Exposition universelle de 1889,"


def test_nombres_non_coupes():
    assert split(["Il fait 3.5 degrés dehors ce matin."]) == ["Il fait 3.5 degrés dehors ce matin."]


def test_speakable():
    assert speakable("- **Pâtes** au `pesto`\n- voir www.site.fr") == "Pâtes au pesto voir"


DEVICE = [{"type": "function", "function": {"name": "device_media", "description": "lecture",
                                              "parameters": {"type": "object", "properties": {}}}}]


def test_flux_avec_outil_de_l_appareil(client, token, monkeypatch):
    async def refuse(*a, **k):
        raise llm.OllamaError("pas d'Ollama")
    monkeypatch.setattr(llm, "_request", refuse)
    calls = {"n": 0}

    async def fake_stream(messages, tools=None, model=None, options=None, think=None, on_delta=None):
        calls["n"] += 1
        if calls["n"] == 1:                           # 1er tour : le modèle appelle l'outil du téléphone
            assert any(t["function"]["name"] == "device_media" for t in tools)
            return {"message": {"role": "assistant", "content": "",
                                "tool_calls": [{"function": {"name": "device_media", "arguments": {"action": "suivant"}}}]}}
        assert messages[-1]["role"] == "tool" and "Morceau suivant" in messages[-1]["content"]
        text = "C'est fait, Monsieur. Le morceau suivant est lancé sur votre téléphone. Autre chose ?"
        for i in range(0, len(text), 7):
            await on_delta("text", text[i:i + 7])
        return {"message": {"role": "assistant", "content": text}}
    monkeypatch.setattr(llm, "chat_stream", fake_stream)

    H = {"Authorization": "Bearer " + token}
    events = []
    with client.stream("POST", "/api/chat/stream", headers=H,
                       json={"message": "Teste le flux s'il te plaît", "source": "mobile", "client_tools": DEVICE}) as r:
        assert r.status_code == 200
        for line in r.iter_lines():
            ev = json.loads(line)
            events.append(ev)
            if ev["type"] == "call":
                assert ev["call"]["name"] == "device_media"
                ok = client.post("/api/chat/result", headers=H, json={"session": ev["session"],
                                 "call_id": ev["call"]["id"], "result": "Morceau suivant (volume 8/15)."})
                assert ok.status_code == 200
    kinds = [e["type"] for e in events]
    assert kinds[0] == "call" and kinds[-1] == "done"
    sentences = [e["text"] for e in events if e["type"] == "sentence"]
    assert sentences[0] == "C'est fait, Monsieur." and len(sentences) >= 2
    assert events[-1]["result"]["tools_used"] == ["device_media"]


def test_flux_reponse_instantanee(client, token, no_ollama):
    with client.stream("POST", "/api/chat/stream", headers={"Authorization": "Bearer " + token},
                       json={"message": "Quelle heure est-il ?", "source": "panel"}) as r:
        events = [json.loads(line) for line in r.iter_lines()]
    assert events[0]["type"] == "sentence" and events[0]["text"].startswith("Il est")
    assert events[-1]["type"] == "done" and events[-1]["result"]["fast"]


def test_flux_erreur_ollama(client, token, no_ollama):
    with client.stream("POST", "/api/chat/stream", headers={"Authorization": "Bearer " + token},
                       json={"message": "Raconte une histoire", "source": "panel"}) as r:
        events = [json.loads(line) for line in r.iter_lines()]
    assert events[-1]["type"] == "error" and "Ollama" in events[-1]["detail"]
