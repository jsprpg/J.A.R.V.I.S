"""Sauvegardes : contenu, exclusions, rotation, restauration, archives piégées, accès réservé au panel."""
import json
import sqlite3
import stat
import zipfile
from pathlib import Path

import pytest


@pytest.fixture
def bk(data_dir):
    from jarvis_server import backup
    from jarvis_server.config import config
    old = config.get("backups")
    mem = data_dir / "memories.json"
    mem_before = mem.read_bytes() if mem.exists() else None
    yield backup
    config.set("backups", old or {})
    if mem_before is None:
        mem.unlink(missing_ok=True)
    else:
        mem.write_bytes(mem_before)
    for p in (data_dir / "backups").glob("*.zip"):
        p.unlink()
    backup.cancel_restore()


def _write(path: Path, text: str = "x") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _names(info, data_dir) -> set[str]:
    with zipfile.ZipFile(data_dir / "backups" / info["name"]) as z:
        return set(z.namelist())


def test_contenu_et_exclusions(bk, data_dir, tmp_path):
    from jarvis_server.db import db
    db.log("test", "marqueur-sauvegarde")
    _write(data_dir / "memories.json", '[{"id": "m1", "fact": "souvenir A"}]')
    keep = ["code/.goals/t-test.json", "code/projet-test/main.py", "tasks/t-test/plan.md"]
    skip = ["blender/blender.bin", "whisper/modele.bin", "voices/voix.onnx", "downloads/Jarvis.exe",
            "update/status-test.json", "code/.graphs/g.json", "code/projet-test/node_modules/a.js",
            "code/projet-test/__pycache__/a.pyc", "studio3d/blender-user/prefs.txt", "brouillon.tmp",
            "files/f-test/original.txt", "jarvis-test.log"]
    for rel in keep + skip:
        _write(data_dir / rel)
    try:
        info = bk.create("manuelle", projects=True, files=False)
        names = _names(info, data_dir)
        assert {"config.json", "jarvis.db", "memories.json", "jarvis-backup.json", *keep} <= names
        assert not names & set(skip), names & set(skip)
        assert not any(n.startswith("backups/") or n.endswith(("-wal", "-shm", "-journal")) for n in names)
        # base copiée par l'API de sauvegarde : lisible et à jour
        with zipfile.ZipFile(data_dir / "backups" / info["name"]) as z:
            (tmp_path / "copie.db").write_bytes(z.read("jarvis.db"))
            man = json.loads(z.read("jarvis-backup.json"))
        c = sqlite3.connect(str(tmp_path / "copie.db"))
        assert c.execute("SELECT count(*) FROM events WHERE message='marqueur-sauvegarde'").fetchone()[0] == 1
        c.close()
        assert man["app"] == "jarvis" and man["projects"] is True and man["files"] is False

        # sans les projets : l'état des objectifs reste, le code des projets non ; fichiers lus en option
        info2 = bk.create("manuelle", projects=False, files=True)
        names2 = _names(info2, data_dir)
        assert "code/.goals/t-test.json" in names2 and "code/projet-test/main.py" not in names2
        assert "files/f-test/original.txt" in names2
    finally:
        for rel in keep + skip:
            (data_dir / rel).unlink(missing_ok=True)


def test_rotation(bk, data_dir):
    bk.save_settings({"keep": 2})
    manual = bk.create("manuelle")
    autos = [bk.create("auto")["name"] for _ in range(4)]
    left = {b["name"] for b in bk.list_backups()}
    assert left == {manual["name"], autos[-1], autos[-2]}      # les deux automatiques les plus récentes + la manuelle
    with pytest.raises(bk.BackupError):
        bk.save_settings({"hour": "midi"})


def test_restauration(bk, data_dir, tmp_path):
    from jarvis_server.restore import apply_pending
    _write(data_dir / "memories.json", '[{"id": "m1", "fact": "souvenir A"}]')
    archive = data_dir / "backups" / bk.create("manuelle")["name"]

    # application sur un dossier de données séparé (celui des tests a sa base ouverte)
    other = tmp_path / "data"
    _write(other / "memories.json", '[{"id": "m2", "fact": "souvenir B"}]')
    _write(other / "jarvis.db-journal", "ancien journal")
    _write(other / "a-garder.json", "{}")
    info = bk.stage(archive, "test", make_safety=lambda: "securite-test.zip", data_dir=other)
    assert info["safety"] == "securite-test.zip" and (other / ".restore" / "info.json").exists()
    assert "souvenir B" in (other / "memories.json").read_text(encoding="utf-8")   # rien d'appliqué avant redémarrage
    assert apply_pending(other) is True
    assert "souvenir A" in (other / "memories.json").read_text(encoding="utf-8")
    assert not (other / "jarvis.db-journal").exists() and (other / "a-garder.json").exists()
    assert not (other / ".restore").exists()
    c = sqlite3.connect(str(other / "jarvis.db"))
    assert c.execute("PRAGMA quick_check").fetchone()[0] == "ok"
    c.close()
    res = json.loads((other / ".restore-result.json").read_text(encoding="utf-8"))
    assert res["ok"] and res["restored"] >= 3
    assert apply_pending(other) is False                          # appliquée une seule fois

    # depuis le panel : sauvegarde de sécurité d'abord, puis restauration en attente, annulable
    before = {b["name"] for b in bk.list_backups()}
    pend = bk.prepare_restore(archive, "test")
    created = {b["name"] for b in bk.list_backups()} - before
    assert len(created) == 1 and pend["safety"] in created and pend["safety"].endswith("-securite.zip")
    assert bk.status()["pending"]["source"] == "test"
    assert bk.cancel_restore() and bk.status()["pending"] is None


def _evil_zip(path: Path, name: str, symlink: bool = False) -> Path:
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("jarvis-backup.json", json.dumps({"app": "jarvis", "format": 1}))
        z.writestr("config.json", "{}")
        zi = zipfile.ZipInfo(name)
        if symlink:
            zi.external_attr = (stat.S_IFLNK | 0o777) << 16
        z.writestr(zi, "piège")
    return path


@pytest.mark.parametrize("name,symlink", [
    ("../evil.txt", False), ("..\\evil.txt", False), ("code/../../evil.txt", False), ("/tmp/evil.txt", False),
    ("C:/evil.txt", False), ("C:evil.txt", False), ("update/request", False), ("backups/evil.zip", False),
    (".restore/data/evil.txt", False), ("jarvis.db-journal", False), ("lien-evil", True),
])
def test_archive_piegee(bk, tmp_path, name, symlink):
    root = tmp_path / "data"
    root.mkdir()
    archive = _evil_zip(tmp_path / "piege.zip", name, symlink)
    with pytest.raises(bk.BackupError):
        bk.stage(archive, "piège", data_dir=root)
    written = {p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*")}
    assert written == {"data", "piege.zip"}, written                # rien d'écrit, ni dedans ni à côté


def test_archive_etrangere(bk, tmp_path):
    root = tmp_path / "data"
    root.mkdir()
    with zipfile.ZipFile(tmp_path / "autre.zip", "w") as z:
        z.writestr("config.json", "{}")
    with pytest.raises(bk.BackupError, match="pas une sauvegarde"):
        bk.stage(tmp_path / "autre.zip", "autre", data_dir=root)
    (tmp_path / "abime.zip").write_bytes(b"pas un zip")
    with pytest.raises(bk.BackupError, match="illisible"):
        bk.stage(tmp_path / "abime.zip", "abîmé", data_dir=root)


def test_api_reservee_au_panel(bk, client, token):
    from fastapi.testclient import TestClient
    from jarvis_server import auth
    from jarvis_server.main import app
    h = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/backups", headers=h).status_code == 403          # un jeton d'API ne suffit pas
    assert client.post("/api/backups", json={}, headers=h).status_code == 403
    assert client.get("/api/backups").status_code == 401

    panel = TestClient(app, cookies={auth.COOKIE_NAME: auth.make_session()})
    r = panel.post("/api/backups", json={"projects": False})
    assert r.status_code == 200, r.text
    name = r.json()["name"]
    st = panel.get("/api/backups").json()
    assert name in [b["name"] for b in st["backups"]] and st["settings"]["keep"] >= 1
    d = panel.get(f"/api/backups/{name}/download")
    assert d.status_code == 200 and d.content[:2] == b"PK"
    assert panel.get("/api/backups/..%2Fconfig.json/download").status_code == 404
    assert panel.put("/api/backups/settings", json={"hour": 4, "minute": 15}).json()["hour"] == 4
    bad = panel.post("/api/backups/upload-restore", files={"file": ("x.zip", b"pas un zip", "application/zip")})
    assert bad.status_code == 400 and "illisible" in bad.json()["detail"]
    assert panel.delete(f"/api/backups/{name}").json()["ok"]
    assert panel.delete(f"/api/backups/{name}").status_code == 404
