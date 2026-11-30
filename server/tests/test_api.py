"""API HTTP : authentification, santé, réponses instantanées de bout en bout (sans Ollama)."""


def test_sante(client):
    assert client.get("/api/health").json()["ok"] is True


def test_jeton_obligatoire(client):
    assert client.post("/api/chat", json={"message": "Quelle heure est-il ?"}).status_code == 401


def test_reponse_instantanee(client, token, no_ollama):
    r = client.post("/api/chat", json={"message": "Quelle heure est-il ?", "source": "panel"},
                    headers={"Authorization": "Bearer " + token})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["reply"].startswith("Il est") and body["fast"] is True


def test_sans_ollama_erreur_claire(client, token, no_ollama):
    r = client.post("/api/chat", json={"message": "Raconte-moi une histoire", "source": "panel"},
                    headers={"Authorization": "Bearer " + token})
    assert r.status_code == 502 and "Ollama" in r.json()["detail"]


def test_vitesse(client, token, no_ollama):
    r = client.get("/api/speed", headers={"Authorization": "Bearer " + token})
    assert r.status_code == 200 and "fast_intents" in r.json()
