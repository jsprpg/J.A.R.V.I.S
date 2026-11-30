"""Navigateur piloté par l'IA : règles de sécurité (sans navigateur) et, si Playwright et Chromium sont installés,
un essai réel sur une page publique et un contrôle des redirections vers le réseau local."""
import asyncio
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from jarvis_server import approvals, browser, files as fileslib


# ----- adresses ---------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("ip", ["127.0.0.1", "10.0.0.5", "192.168.1.1", "172.16.3.4", "169.254.169.254", "::1",
                                "::ffff:127.0.0.1", "100.64.0.1", "0.0.0.0", "fe80::1"])
def test_adresses_privees(ip):
    assert fileslib.private_ip(ip)


@pytest.mark.parametrize("ip", ["93.184.216.34", "8.8.8.8", "2606:4700:4700::1111"])
def test_adresses_publiques(ip):
    assert not fileslib.private_ip(ip)


def test_relais_refuse_le_reseau_local():
    for host in ("localhost", "127.0.0.1", "[::1]".strip("[]")):
        with pytest.raises(browser.BrowserError):
            asyncio.run(browser.resolve_public(host, 80))


def test_ouverture_refusee_pour_une_adresse_locale(monkeypatch):
    monkeypatch.setattr(browser, "available", lambda: True)
    for url in ("http://127.0.0.1:8765/", "http://192.168.1.1/admin", "file:///C:/Windows/win.ini", "localhost"):
        out = asyncio.run(browser.call_tool("browser_open", {"url": url}, "c-test", {"source": "panel"}))
        assert out.startswith("Erreur"), url


def test_hote_et_port():
    assert browser._split_hostport("example.com:443", 80) == ("example.com", 443)
    assert browser._split_hostport("[::1]:8080", 80) == ("::1", 8080)
    assert browser._split_hostport("example.com", 443) == ("example.com", 443)


# ----- saisies interdites ---------------------------------------------------------------------------------------------
@pytest.mark.parametrize("info", [
    {"tag": "input", "type": "password"},
    {"tag": "input", "type": "text", "name": "username"},
    {"tag": "input", "type": "text", "labels": "Identifiant"},
    {"tag": "input", "type": "text", "autocomplete": "one-time-code"},
    {"tag": "input", "type": "text", "placeholder": "Code de vérification"},
    {"tag": "input", "type": "tel", "autocomplete": "cc-number"},
    {"tag": "input", "type": "text", "labels": "Numéro de carte"},
    {"tag": "input", "type": "text", "aria": "CVV"},
    {"tag": "input", "type": "email", "form": {"password": True, "method": "post"}},
])
def test_champs_interdits(info):
    assert browser.sensitive_field(info)


@pytest.mark.parametrize("info", [
    {"tag": "input", "type": "search", "name": "q"},
    {"tag": "input", "type": "text", "labels": "Ville de départ"},
    {"tag": "textarea", "labels": "Votre message"},
    {"tag": "input", "type": "email", "labels": "E-mail", "form": {"password": False}},
])
def test_champs_autorises(info):
    assert browser.sensitive_field(info) is None


def test_valeurs_interdites():
    assert browser.secret_value("4111 1111 1111 1111")           # carte de test (clé de Luhn valide)
    assert browser.secret_value("FR76 3000 6000 0112 3456 7890 189")
    assert browser.secret_value("Lorient") is None
    assert browser.secret_value("06 12 34 56 78") is None


# ----- actions qui engagent l'utilisateur -------------------------------------------------------------------------------
@pytest.mark.parametrize("info", [
    {"tag": "button", "el": "button", "text": "Acheter maintenant"},
    {"tag": "button", "el": "button", "text": "Réserver"},
    {"tag": "button", "el": "button", "text": "Publier"},
    {"tag": "button", "el": "button", "text": "Se connecter"},
    {"tag": "button", "el": "button", "text": "S'inscrire"},
    {"tag": "input", "el": "input", "type": "submit", "text": "Envoyer"},
    {"tag": "button", "el": "button", "text": "Tout accepter"},
    {"tag": "button", "el": "button", "type": "submit", "text": "Suivant", "form": {"method": "post"}},
    {"tag": "input", "el": "label", "type": "checkbox", "text": "J'accepte les conditions générales"},
    {"tag": "a", "el": "a", "text": "Commander", "href": "/panier/commande"},
    {"tag": "a", "el": "a", "text": "Envoyer", "href": "#"},
])
def test_actions_engageantes(info):
    assert browser.engaging(info)


@pytest.mark.parametrize("info", [
    {"tag": "button", "el": "button", "text": "Rechercher", "type": "submit", "form": {"method": "get", "search": True}},
    {"tag": "a", "el": "a", "text": "Plus d'informations", "href": "https://www.iana.org/domains/example"},
    {"tag": "a", "el": "a", "text": "Connexion", "href": "/login"},     # ouvre seulement la page de connexion
    {"tag": "button", "el": "button", "text": "Tout refuser"},
    {"tag": "input", "el": "input", "type": "text", "labels": "Envoyer à"},
    {"tag": "select", "el": "select", "text": "Pays"},
    {"tag": "input", "el": "input", "type": "checkbox", "text": "Afficher les prix TTC"},
])
def test_actions_libres(info):
    assert browser.engaging(info) is None


def test_entree_dans_un_champ():
    assert browser.enter_engaging({"tag": "input", "type": "search"}) is None
    assert browser.enter_engaging({"tag": "input", "type": "text", "name": "q"}) is None
    assert browser.enter_engaging({"tag": "textarea", "labels": "Message", "form": {"method": "post"}})
    assert browser.enter_engaging({"tag": "div", "editable": True, "aria": "Écrire un message"})


def test_confirmation_a_un_tour_suivant():
    act = {"n": 4, "url": "https://example.com/", "text": "Réserver", "how": "click"}
    now = 1000.0
    pending = {**act, "turn": "t1", "time": now}
    assert not browser.check_confirmation(None, act, "t2", "oui", now)
    assert not browser.check_confirmation(pending, act, "t1", "oui", now)          # même tour : la page a pu pousser
    assert not browser.check_confirmation(pending, act, "t2", "non, attends", now)
    assert not browser.check_confirmation(pending, act, "t2", "c'est quoi ce site ?", now)
    assert not browser.check_confirmation(pending, {**act, "n": 5}, "t2", "oui", now)
    assert not browser.check_confirmation(pending, act, "t2", "oui", now + 3600)   # trop ancien
    assert browser.check_confirmation(pending, act, "t2", "Oui vas-y, réserve", now)


def test_validation_detectee_pour_les_taches():
    assert approvals.needs_approval("browser_submit")
    assert not approvals.needs_approval("browser_click")
    assert not approvals.needs_approval("browser_type")


def test_validation_decrit_l_action_reelle(monkeypatch):
    class Fake:
        url, title = "https://resto.example/reserver", "Réservation"
        elements = {7: {"tag": "button", "el": "button", "text": "Confirmer la réservation"}}
        hold_until = 0.0
    monkeypatch.setitem(browser.engine.sessions, "task-t-abc", Fake())
    args = browser.approval_args("t-abc", {"numero": 7, "ref": "invente-par-le-modele"})
    assert args["ref"] != "invente-par-le-modele" and args["ref"] in browser._refs
    assert args["to"] == "resto.example" and "Confirmer la réservation" in args["title"]
    label = approvals.describe("browser_submit", args)
    assert "resto.example" in label and "Confirmer la réservation" in label
    browser._refs.pop(args["ref"], None)


def test_jeton_de_validation_invalide(monkeypatch):
    monkeypatch.setattr(browser, "available", lambda: True)
    out = asyncio.run(browser.call_tool("browser_submit", {"numero": 1, "ref": "faux"}, None, {"source": "task"}))
    assert out.startswith("Erreur")


# ----- sessions ---------------------------------------------------------------------------------------------------
def test_sessions_limitees():
    used = {"a": 10.0, "b": 20.0, "c": 30.0}
    assert browser.lru_victims(used, {}, 3, 100) == ["a"]
    assert browser.lru_victims(used, {"a": 500}, 3, 100) == ["b"]           # « a » attend une validation
    assert browser.lru_victims(used, {}, 5, 100) == []
    assert browser.idle_victims(used, {}, 75, 100) == ["a", "b"]
    assert browser.idle_victims(used, {"a": 500}, 75, 100) == ["b"]


def test_fermeture_apres_inactivite(monkeypatch):
    closed = []

    class Fake:
        def __init__(self, k, used):
            self.k, self.used, self.hold_until = k, used, 0.0

        async def close(self):
            closed.append(self.k)
    eng = browser.Engine()
    eng.sessions = {"vieille": Fake("vieille", 0.0), "recente": Fake("recente", 950.0)}
    monkeypatch.setitem(browser.config.data, "browser", {"idle_minutes": 10})
    asyncio.run(eng.reap(1000.0))
    assert closed == ["vieille"] and list(eng.sessions) == ["recente"]


def test_outils_proposes(monkeypatch):
    from jarvis_server.assistant import assistant
    monkeypatch.setattr(browser, "available", lambda: True)
    names = {t["function"]["name"] for t in assistant.tools("panel")}
    assert "browser_open" in names and "browser_submit" in names
    names = {t["function"]["name"] for t in assistant.tools("discord")}          # d'autres personnes y écrivent
    assert "browser_open" not in names
    monkeypatch.setattr(browser, "available", lambda: False)
    assert "browser_open" not in {t["function"]["name"] for t in assistant.tools("panel")}


def test_aiguillage():
    from jarvis_server.assistant import light_select, routing_hint
    names = ["browser_open", "browser_read", "read_url", "open_tab"]
    assert "browser_open" in (routing_hint("ouvre example.com et dis-moi ce qu'il y a", names[:3]) or "")
    assert "browser_open" in (routing_hint("clique sur le deuxième lien", names) or "")
    tools = [{"function": {"name": n}} for n in ("browser_open", "browser_click", "timer_create", "memory_save")]
    kept = {t["function"]["name"] for t in light_select(tools, "remplis le formulaire du site", False)}
    assert {"browser_open", "browser_click"} <= kept and "timer_create" not in kept


def test_mise_en_forme():
    snap = {"url": "https://example.com/", "title": "Exemple", "text": "Bonjour\n\n\n  le monde  ", "scroll": 100,
            "total": 2, "elements": [
                {"n": 1, "el": "a", "tag": "a", "text": "Plus", "href": "https://www.iana.org/"},
                {"n": 2, "el": "input", "tag": "input", "type": "password", "labels": "Mot de passe"}]}
    out = browser.format_snapshot(snap)
    assert "« Exemple »" in out and "DONNÉES" in out and "[1] lien « Plus »" in out
    assert "SAISIE INTERDITE" in out


# ----- essai réel (Playwright et Chromium installés) ------------------------------------------------------------------
def _chromium_ready() -> bool:
    if not browser.installed():
        return False
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            import os
            return os.path.exists(p.chromium.executable_path)
    except Exception:
        return False


real = pytest.mark.skipif(not _chromium_ready(), reason="Playwright ou Chromium non installé")


@pytest.fixture(scope="module")
def nav():
    yield browser
    asyncio.run(browser.shutdown())


@real
def test_redirection_vers_le_reseau_local_bloquee(nav, monkeypatch):
    """Une page « publique » qui redirige vers une adresse locale : la redirection n'aboutit pas."""
    seen = []

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append(self.path)
            if self.path == "/r":
                self.send_response(302)
                self.send_header("Location", f"http://localhost:{self.server.server_port}/secret")
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(f"<html><body><p>page {self.path}</p></body></html>".encode())

        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    real_resolve = browser.resolve_public

    async def fake_resolve(host, port):              # 127.0.0.1 joue le site public, « localhost » le réseau local
        if host == "127.0.0.1":
            return host
        return await real_resolve(host, port)
    monkeypatch.setattr(browser, "resolve_public", fake_resolve)
    monkeypatch.setattr(fileslib, "_check_public", lambda url: None)
    try:
        out = asyncio.run(browser.call_tool("browser_open", {"url": f"http://127.0.0.1:{srv.server_port}/r"},
                                            "c-redir", {"source": "panel"}))
        assert "/secret" not in seen
        assert "page /secret" not in out
        asyncio.run(browser.call_tool("browser_close", {}, "c-redir", {"source": "panel"}))
    finally:
        srv.shutdown()


@real
def test_page_publique(nav):
    ctx = {"source": "panel"}
    out = asyncio.run(browser.call_tool("browser_open", {"url": "example.com"}, "c-reel", ctx))
    if "Erreur" in out[:40] and ("introuvable" in out or "ouvrir" in out):
        pytest.skip("pas d'accès à internet : " + out[:120])
    assert "Example Domain" in out and "[1]" in out
    out = asyncio.run(browser.call_tool("browser_read", {"cherche": "domain"}, "c-reel", ctx))
    assert "domain" in out.lower()
    shot = asyncio.run(browser.call_tool("browser_screenshot", {}, "c-reel", ctx))
    assert isinstance(shot, tuple) and len(shot[1][0]) > 1000
    assert asyncio.run(browser.call_tool("browser_close", {}, "c-reel", ctx)) == "Navigateur fermé."
