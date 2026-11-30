"""Logiciel PC : volume par paliers, capture d'écran, fichiers de l'utilisateur et demande d'accord
(API Windows simulées, dossiers temporaires : aucun fichier réel touché, aucune vraie capture)."""
import base64
import io
import os
import queue
import sys
import threading
import time
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from jarvis_client import devicectl, fileops, voice  # noqa: E402


# ----- volume ---------------------------------------------------------------------------------------------
class FakeUser32:
    def __init__(self):
        self.keys = []

    def keybd_event(self, vk, scan, flags, extra):
        if flags == 0:
            self.keys.append(vk)


@pytest.fixture
def keys(monkeypatch):
    u = FakeUser32()
    monkeypatch.setattr(devicectl.sys, "platform", "win32")
    monkeypatch.setattr(devicectl.ctypes, "windll", type("W", (), {"user32": u})(), raising=False)
    monkeypatch.setattr(devicectl.time, "sleep", lambda s: None)
    return u.keys


def test_un_cran_de_volume_fait_6_pourcent(keys):
    out = devicectl.call("device_media", {"action": "volume_plus"})
    assert keys == [0xAF] * 3                       # 3 touches de 2 %
    assert "≈ 6 %" in out


def test_plusieurs_crans_et_plafond(keys):
    devicectl.call("device_media", {"action": "volume_moins", "fois": 2})
    assert keys == [0xAE] * 6
    keys.clear()
    out = devicectl.call("device_media", {"action": "volume_plus", "fois": 25})
    assert len(keys) == devicectl.MAX_PRESSES and "≈ 100 %" in out


def test_autres_touches_une_seule_pression(keys):
    devicectl.call("device_media", {"action": "suivant"})
    devicectl.call("device_media", {"action": "muet"})
    assert keys == [0xB0, 0xAD]


def test_definition_du_volume_inchangee():
    media = next(t for t in devicectl.TOOLS if t["function"]["name"] == "device_media")
    assert media["function"]["parameters"]["properties"]["action"]["enum"] == [
        "lecture_pause", "suivant", "precedent", "stop", "volume_plus", "volume_moins", "muet"]


# ----- capture d'écran --------------------------------------------------------------------------------
@pytest.fixture
def grab(monkeypatch):
    from PIL import ImageGrab
    calls = []

    def fake(bbox=None, all_screens=False):
        calls.append((bbox, all_screens))
        w, h = (bbox[2] - bbox[0], bbox[3] - bbox[1]) if bbox else (2560, 1440)
        return Image.new("RGB", (w, h), (30, 60, 90))
    monkeypatch.setattr(ImageGrab, "grab", fake)
    return calls


def _decode(b64):
    return Image.open(io.BytesIO(base64.b64decode(b64)))


def test_capture_ecran_reduite(grab):
    text, images = devicectl.run("device_screenshot", {})
    assert grab == [(None, False)]                  # écran principal
    assert "2560×1440" in text and len(images) == 1
    im = _decode(images[0])
    assert im.format == "JPEG" and max(im.size) == devicectl.SCREEN_SIDE


def test_capture_fenetre_active(grab, monkeypatch):
    monkeypatch.setattr(devicectl, "_foreground_window", lambda: ("Bloc-notes", (100, 50, 900, 650)))
    text, images = devicectl.run("device_screenshot", {"cible": "fenetre"})
    assert grab == [((100, 50, 900, 650), True)] and "Bloc-notes" in text
    assert _decode(images[0]).size == (800, 600)


def test_capture_fenetre_jarvis_donne_l_ecran(grab, monkeypatch):
    monkeypatch.setattr(devicectl, "_foreground_window", lambda: (devicectl.OWN_TITLE, (0, 0, 440, 700)))
    text, _ = devicectl.run("device_screenshot", {"cible": "fenetre"})
    assert grab == [(None, False)] and "écran principal" in text


def test_outil_ecran_seulement_sur_demande():
    shot = next(t for t in devicectl.TOOLS if t["function"]["name"] == "device_screenshot")
    assert "UNIQUEMENT" in shot["function"]["description"]
    assert {"device_screenshot", "device_file_search", "device_file_action"} <= devicectl.NAMES


# ----- moteur : l'image de l'outil part avec le résultat ----------------------------------------------------
class RecUI:
    def __init__(self):
        self.calls = []

    def state(self, *a):
        self.calls.append(("state",) + a)

    def js(self, fn, *a):
        self.calls.append((fn,) + a)

    def actions(self, *a):
        pass


def engine():
    e = voice.VoiceEngine.__new__(voice.VoiceEngine)
    e.ui = RecUI()
    e.stop_flag, e.interrupt = threading.Event(), threading.Event()
    e.confirms, e.on_attention = {}, None
    return e


def test_run_tool_renvoie_la_capture(grab):
    text, images = engine()._run_tool("device_screenshot", {})
    assert len(images) == 1 and "Capture" in text


def test_stream_envoie_l_image_au_serveur(grab):
    sent = []

    class Srv:
        def chat_stream(self, *a):
            yield {"type": "call", "session": "s1", "call": {"id": "c1", "name": "device_screenshot", "args": {}}}
            yield {"type": "done", "result": {"reply": "ok"}}

        def chat_result(self, session, call_id, result, images):
            sent.append((session, call_id, result, images))

    e = engine()
    e.server, e.conv_id = Srv(), None
    assert e._stream("regarde mon écran", [], devicectl.TOOLS, None) == {"reply": "ok"}
    assert sent[0][:2] == ("s1", "c1") and len(sent[0][3]) == 1


def test_accord_confirme_et_refuse():
    e = engine()

    def answer(ok):
        for _ in range(100):
            ask = [c for c in e.ui.calls if c[0] == "askConfirm"]
            if ask:
                e.confirm_answer(ask[-1][1], ok)
                return
            time.sleep(0.01)

    threading.Thread(target=answer, args=(True,)).start()
    assert e._confirm("Renommer ?", "C:/x") is True
    assert any(c[0] == "closeConfirm" for c in e.ui.calls) and not e.confirms
    e.ui.calls.clear()
    threading.Thread(target=answer, args=(False,)).start()
    assert e._confirm("Corbeille ?", "") is False


def test_accord_sans_reponse_ou_interrompu():
    e = engine()
    assert e._confirm("Déplacer ?", "", timeout=0.3) is False
    e.interrupt.set()                               # clic sur la boule : on annule
    assert e._confirm("Déplacer ?", "") is False


# ----- fichiers -----------------------------------------------------------------------------------------------
OPENED = []


@pytest.fixture
def profil(tmp_path, monkeypatch):
    """Profil factice : C:/…/Uti avec Bureau, Documents, Téléchargements ; un faux « Windows » à côté."""
    home = tmp_path / "Uti"
    dirs = {"Bureau": home / "Desktop", "Documents": home / "Documents", "Téléchargements": home / "Downloads"}
    for d in dirs.values():
        d.mkdir(parents=True)
    (home / "AppData" / "Roaming").mkdir(parents=True)
    (tmp_path / "Windows").mkdir()
    (tmp_path / "Autre").mkdir()
    monkeypatch.setattr(fileops, "home", lambda: Path(os.path.realpath(home)))
    monkeypatch.setattr(fileops, "_roots", {k: Path(os.path.realpath(v)) for k, v in dirs.items()})
    monkeypatch.setattr(fileops, "system_dirs", lambda: [home / "AppData", tmp_path / "Windows"])
    OPENED.clear()
    monkeypatch.setattr(fileops, "_startfile", lambda p: OPENED.append(p))

    def fake_recycle(p):                            # Corbeille simulée : l'élément est mis de côté
        trash = tmp_path / "Corbeille"
        trash.mkdir(exist_ok=True)
        os.replace(p, trash / p.name)
    monkeypatch.setattr(fileops, "_recycle", fake_recycle)
    return Path(os.path.realpath(home))


def write(p: Path, text="x"):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def yes(q, d):
    return True


def no(q, d):
    return False


def test_recherche_par_mots_sans_accents(profil):
    write(profil / "Downloads" / "Facture_EDF_Mars-2026.pdf")
    write(profil / "Documents" / "Impôts" / "facture edf février.pdf")
    write(profil / "Documents" / "autre.txt")
    out = fileops.call("device_file_search", {"nom": "facture edf"})
    assert "2 résultat(s)" in out and "Facture_EDF_Mars-2026.pdf" in out and "février" in out
    assert "autre.txt" not in out
    out = fileops.call("device_file_search", {"nom": "impots"})            # dossier trouvé aussi
    assert "Impôts" in out and "[dossier" in out


def test_recherche_motif_et_dossier(profil):
    write(profil / "Downloads" / "a.pdf")
    write(profil / "Documents" / "b.pdf")
    out = fileops.call("device_file_search", {"nom": "*.pdf", "dossier": "Téléchargements"})
    assert "a.pdf" in out and "b.pdf" not in out


def test_recherche_ignore_caches_et_systeme(profil):
    write(profil / "Documents" / "node_modules" / "secret.txt")
    write(profil / "Documents" / ".git" / "secret.txt")
    write(profil / "AppData" / "Roaming" / "secret.txt")
    assert "Aucun fichier" in fileops.call("device_file_search", {"nom": "secret"})
    out = fileops.call("device_file_search", {"nom": "secret", "dossier": str(profil / "AppData")})
    assert "dossier système" in out


def test_recherche_limitee(profil):
    for i in range(40):
        write(profil / "Documents" / f"note {i}.txt")
    out = fileops.search("note", limit=5)
    assert "40 résultat(s)" in out and out.count("\n- ") == 5
    assert "partielle" in fileops.search("note", budget=-1) or "Aucun" in fileops.search("note", budget=-1)


def test_lister_un_dossier(profil):
    write(profil / "Downloads" / "rapport.pdf", "x" * 2048)
    (profil / "Downloads" / "Photos").mkdir()
    out = fileops.call("device_file_list", {"dossier": "Téléchargements"})
    assert "1 dossier(s), 1 fichier(s)" in out and "[dossier] Photos" in out and "rapport.pdf — 2,0 Ko" in out
    assert "Bureau" in fileops.call("device_file_list", {})
    assert "dossier système" in fileops.call("device_file_list", {"dossier": str(profil.parent / "Windows")})


def test_ouvrir(profil):
    f = write(profil / "Documents" / "cv.docx")
    assert "est ouvert" in fileops.call("device_file_open", {"chemin": "Documents/cv.docx"})
    assert OPENED == [f]
    write(profil / "Downloads" / "setup.exe")
    assert "ne lance pas" in fileops.call("device_file_open", {"chemin": str(profil / "Downloads" / "setup.exe")})
    assert "Introuvable" in fileops.call("device_file_open", {"chemin": "Documents/absent.pdf"})
    assert len(OPENED) == 1


def test_renommer_avec_accord(profil):
    f = write(profil / "Downloads" / "scan001.pdf")
    asked = []
    out = fileops.call("device_file_action", {"action": "renommer", "chemin": str(f), "nouveau_nom": "Carte grise"},
                       lambda q, d: asked.append(q) or True)
    assert (profil / "Downloads" / "Carte grise.pdf").exists() and not f.exists()   # extension gardée
    assert asked == ["Renommer « scan001.pdf » en « Carte grise.pdf » ?"] and "renommé" in out


def test_refus_de_l_utilisateur(profil):
    f = write(profil / "Downloads" / "a.txt")
    out = fileops.call("device_file_action", {"action": "renommer", "chemin": str(f), "nouveau_nom": "b.txt"}, no)
    assert "Refusé par l'utilisateur" in out and f.exists()
    out = fileops.call("device_file_action", {"action": "corbeille", "chemin": str(f)}, no)
    assert "Refusé par l'utilisateur" in out and f.exists()
    out = fileops.call("device_file_action", {"action": "corbeille", "chemin": str(f)}, None)   # pas d'interface
    assert "rien n'a été modifié" in out and f.exists()


def test_jamais_d_ecrasement_ni_nom_invalide(profil):
    a, b = write(profil / "Documents" / "a.txt", "A"), write(profil / "Documents" / "b.txt", "B")
    out = fileops.call("device_file_action", {"action": "renommer", "chemin": str(a), "nouveau_nom": "b.txt"}, yes)
    assert "existe déjà" in out and b.read_text() == "B"
    out = fileops.call("device_file_action", {"action": "renommer", "chemin": str(a),
                                              "nouveau_nom": "../../Windows/x.txt"}, yes)
    assert "Nom invalide" in out and a.exists()


def test_deplacer(profil):
    f = write(profil / "Downloads" / "photo.jpg")
    out = fileops.call("device_file_action", {"action": "deplacer", "chemin": str(f), "destination": "Documents"}, yes)
    assert (profil / "Documents" / "photo.jpg").exists() and not f.exists() and "déplacé" in out
    g = profil / "Documents" / "photo.jpg"
    out = fileops.call("device_file_action", {"action": "deplacer", "chemin": str(g),
                                              "destination": str(profil.parent / "Autre")}, yes)
    assert "refusé" in out and g.exists()               # hors du profil : refusé
    d = profil / "Documents" / "Projet"
    d.mkdir()
    out = fileops.call("device_file_action", {"action": "deplacer", "chemin": str(d),
                                              "destination": str(d / "sous")}, yes)
    assert d.exists()


def test_creer_dossier_sans_accord(profil):
    out = fileops.call("device_file_action", {"action": "creer_dossier", "chemin": "Documents/Factures 2026"}, None)
    assert (profil / "Documents" / "Factures 2026").is_dir() and "créé" in out
    out = fileops.call("device_file_action", {"action": "creer_dossier", "chemin": str(profil.parent / "Autre" / "x")})
    assert "refusé" in out and not (profil.parent / "Autre" / "x").exists()


def test_corbeille(profil):
    f = write(profil / "Desktop" / "brouillon.txt")
    asked = []
    out = fileops.call("device_file_action", {"action": "corbeille", "chemin": "Bureau/brouillon.txt"},
                       lambda q, d: asked.append((q, d)) or True)
    assert "Corbeille" in out and not f.exists() and (profil.parent / "Corbeille" / "brouillon.txt").exists()
    assert asked[0][0] == "Mettre « brouillon.txt » à la Corbeille ?"


def test_zones_protegees(profil):
    for chemin in (str(profil / "Documents"), str(profil), str(profil / "AppData" / "Roaming"),
                   str(profil.parent / "Windows"), "Documents/../../Windows"):
        out = fileops.call("device_file_action", {"action": "corbeille", "chemin": chemin}, yes)
        assert "Corbeille" not in out or "refus" in out.lower() or "ne le modifie pas" in out, chemin
        assert not (profil.parent / "Corbeille").exists(), chemin
    write(profil / ".ssh" / "id_rsa")
    out = fileops.call("device_file_action", {"action": "corbeille", "chemin": "~/.ssh/id_rsa"}, yes)
    assert "caché" in out and (profil / ".ssh" / "id_rsa").exists()


def test_dossiers_connus_reels():
    """Sous Windows, les dossiers de l'utilisateur sont trouvés (lecture seule)."""
    if sys.platform != "win32":
        pytest.skip("Windows seulement")
    assert fileops._known_folder("{FDD39AD0-238F-46AF-ADB4-6C85480369C7}")       # Documents


def test_modification_hors_profil_refusee(profil, monkeypatch):
    """Même hors des dossiers système, rien n'est modifié en dehors du profil."""
    monkeypatch.setattr(fileops, "SYSTEM_PARTS", ())     # le dossier temporaire est lui-même sous AppData
    f = write(profil.parent / "Autre" / "doc.txt")
    out = fileops.call("device_file_action", {"action": "corbeille", "chemin": str(f)}, yes)
    assert "que les fichiers de votre profil" in out and f.exists()
    g = write(profil / "Documents" / "g.txt")
    out = fileops.call("device_file_action", {"action": "deplacer", "chemin": str(g),
                                              "destination": str(profil.parent / "Autre")}, yes)
    assert "que les fichiers de votre profil" in out and g.exists()
    assert "doc.txt" in fileops.call("device_file_list", {"dossier": str(profil.parent / "Autre")})  # lecture : oui
