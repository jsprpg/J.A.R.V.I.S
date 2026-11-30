"""Tests du serveur Jarvis : dossier de données temporaire, jamais les vraies données (server/data)."""
import json
import os
import sys
import tempfile
from pathlib import Path

import pytest

_DATA = Path(tempfile.mkdtemp(prefix="jarvis-tests-"))
os.environ["JARVIS_DATA"] = str(_DATA)
# configuration de test : rien ne se télécharge ni ne se lance tout seul
(_DATA / "config.json").write_text(json.dumps({
    "model": "modele-de-test", "warmup": False, "studio3d": {"auto_install": False},
    "web": {"enabled": False},
}), encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def pytest_sessionfinish(session, exitstatus):
    """Le dossier temporaire créé pour cette série de tests est retiré à la fin."""
    import shutil
    try:
        from jarvis_server.db import db
        db.conn.close()
    except Exception:
        pass
    shutil.rmtree(_DATA, ignore_errors=True)


@pytest.fixture(scope="session")
def data_dir() -> Path:
    return _DATA


@pytest.fixture(scope="session")
def token() -> str:
    from jarvis_server import auth
    return auth.create_api_token("tests")


@pytest.fixture(scope="session")
def client():
    """Client HTTP de l'API, sans démarrer les tâches de fond (pas de « with » : lifespan non lancé)."""
    from fastapi.testclient import TestClient
    from jarvis_server.main import app
    return TestClient(app)


@pytest.fixture
def no_ollama(monkeypatch):
    """Toute requête vers Ollama échoue : un test qui passe ne dépend donc pas de l'IA."""
    from jarvis_server import llm

    async def refuse(*a, **k):
        raise llm.OllamaError("Ollama indisponible pendant les tests")
    monkeypatch.setattr(llm, "_request", refuse)
    monkeypatch.setattr(llm, "chat", refuse)
    monkeypatch.setattr(llm, "chat_stream", refuse)
