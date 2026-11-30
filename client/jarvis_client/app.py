"""Fenêtre du client PC (pywebview) : boule animée, transcription, réglages, onglets (visionneuse)."""
from __future__ import annotations

import logging
import os
import sys
import webbrowser
from urllib.parse import urlparse

import webview

from . import __version__, selfupdate, settings as cfg
from .server import JarvisServer, ServerError
from .timerwatch import TimerWatch
from .viewer import LocalServer, Viewer
from .voice import UI, VoiceEngine, list_input_devices, list_local_voices

log = logging.getLogger("jarvis")

WIDE = (1280, 800)               # taille de la fenêtre quand des onglets sont ouverts


def _web_url(url: str) -> str | None:
    url = str(url or "").strip()
    return url if urlparse(url).scheme in ("http", "https") and urlparse(url).hostname else None


class Api:
    """Méthodes appelables depuis le JavaScript (window.pywebview.api.*)."""

    def __init__(self):
        self._window: webview.Window | None = None
        self._engine: VoiceEngine | None = None
        self._timers: TimerWatch | None = None
        self._viewer: Viewer | None = None
        self._narrow: tuple[int, int] | None = None
        self._settings = cfg.load()

    def get_settings(self) -> dict:
        from .blender3d import find_blender
        return {"settings": self._settings, "devices": list_input_devices(), "voices": list_local_voices(),
                "version": __version__, "blender": find_blender(self._settings.get("blender_path") or "")}

    def save_settings(self, data: dict) -> dict:
        new = {**self._settings, **data}
        if new.get("input_device") in ("", "default"):
            new["input_device"] = None
        elif new.get("input_device") is not None:
            new["input_device"] = int(new["input_device"])
        new["wake_threshold"] = float(new.get("wake_threshold", 0.5))
        new["local_rate"] = int(new.get("local_rate", 0))
        self._settings = new
        cfg.save(new)
        if self._window:
            self._window.on_top = bool(new.get("always_on_top"))
        if self._engine:
            self._engine.reload(new)
        return {"ok": True}

    def test_connection(self, url: str, token: str) -> dict:
        srv = JarvisServer(url, token)
        try:
            info = srv.status()
            return {"ok": True, "message": f"Connecté à {info.get('assistant_name')} — modèle {info.get('model')}"}
        except ServerError as e:
            return {"ok": False, "message": str(e)}
        finally:
            srv.close()

    def press(self) -> None:
        if self._engine:
            self._engine.press()

    def send_text(self, text: str) -> None:
        if self._engine:
            self._engine.ask(text)

    def attach_files(self) -> None:
        """Bouton trombone : choisir des fichiers (documents, images, audio, vidéos) à joindre."""
        if not self._window or not self._engine:
            return
        paths = self._window.create_file_dialog(webview.FileDialog.OPEN, allow_multiple=True)
        for p in paths or []:
            self._engine.attach(p)

    def attach_path(self, path: str) -> None:
        """« Demander à Jarvis » depuis un onglet : le fichier affiché est joint au prochain message."""
        if self._engine and path:
            self._engine.attach(path)

    def attach_file_id(self, fid: str, name: str = "") -> None:
        if self._engine and fid:
            self._engine.attach_id(str(fid), str(name or ""))

    def detach(self, key: str) -> None:
        if self._engine:
            self._engine.detach(key)

    def confirm_answer(self, cid: str, ok: bool) -> None:
        """Boîte « Jarvis demande votre accord » (renommer, déplacer, Corbeille) : Confirmer ou Annuler."""
        if self._engine:
            self._engine.confirm_answer(str(cid), bool(ok))

    # ----- mise à jour du logiciel ----------------------------------------------------------------
    def check_update(self) -> dict:
        srv = self._engine.server if self._engine else None
        if not srv:
            return {"error": "Serveur non connecté.", "current": selfupdate.build_info()}
        try:
            return selfupdate.compare(srv.client_latest())
        except ServerError as e:
            return {"error": str(e), "current": selfupdate.build_info()}

    def install_update(self) -> None:
        """Télécharge la nouvelle version depuis le serveur, la met en place et relance le logiciel."""
        import threading
        ui = UI(lambda code: self._window and self._window.evaluate_js(code))

        def work():
            try:
                info = self.check_update()
                if info.get("error") or not info.get("available"):
                    ui.js("updateProgress", -1, info.get("error") or "Le logiciel est déjà à jour.")
                    return
                exe = selfupdate.install(self._engine.server, info["latest"],
                                         lambda p: ui.js("updateProgress", round(p, 3), ""))
                ui.js("updateProgress", 1, "Redémarrage…")
                selfupdate.relaunch(exe)
                if self._engine:
                    self._engine.shutdown()
                if self._window:
                    self._window.destroy()
            except Exception as e:
                log.exception("Mise à jour du logiciel")
                ui.js("updateProgress", -1, f"Mise à jour impossible : {e}")

        threading.Thread(target=work, daemon=True, name="jarvis-update").start()

    def timer_action(self, tid: str, what: str) -> dict:
        """Bandeau de sonnerie : arrêter (stop) ou repousser de 5 minutes (snooze)."""
        if not self._timers:
            return {"ok": False}
        return self._timers.action(str(tid), "snooze" if what == "snooze" else "stop")

    def open_panel(self) -> None:
        webbrowser.open(self._settings.get("server_url", ""))

    # ----- onglets ----------------------------------------------------------------------------------
    def resolve(self, spec: dict) -> dict:
        """Décrit ce qu'un onglet doit afficher (fichier du PC, fichier lu par Jarvis, page web, vidéo…)."""
        if not self._viewer:
            return {"mode": "error", "title": "Erreur", "error": "Visionneuse indisponible."}
        try:
            return self._viewer.resolve(dict(spec or {}))
        except ServerError as e:
            return {"mode": "error", "title": (spec or {}).get("title") or "Erreur", "error": str(e)}

    def pick_files(self) -> list[str]:
        """Bouton « + » des onglets : choisir des fichiers du PC à afficher."""
        if not self._window:
            return []
        return list(self._window.create_file_dialog(webview.FileDialog.OPEN, allow_multiple=True) or [])

    def open_external(self, key: str) -> dict:
        """Ouvre le fichier de l'onglet avec l'application Windows associée (Word, Excel, lecteur…)."""
        if not self._viewer:
            return {"ok": False, "message": "Visionneuse indisponible."}
        try:
            return self._viewer.open_external(key)
        except (ServerError, OSError) as e:
            return {"ok": False, "message": str(e)}

    def open_link(self, url: str, fallback: str = "") -> dict:
        """Action « launch » de Jarvis : ouvre un lien d'application (Maps, YouTube Music, Spotify, mailto:…)."""
        from . import devicectl
        return {"ok": devicectl.open_link(str(url or ""), str(fallback or ""))}

    def open_browser(self, url: str) -> None:
        if _web_url(url):
            webbrowser.open(url)

    def open_window(self, url: str, title: str = "") -> None:
        """Sites qui refusent l'affichage intégré : fenêtre de navigation séparée."""
        url = _web_url(url)
        if url:
            webview.create_window(title or url, url, width=1200, height=820, background_color="#ffffff")

    def set_layout(self, tabs: bool) -> None:
        """Agrandit la fenêtre à l'ouverture du premier onglet, la rétrécit quand le dernier est fermé."""
        w = self._window
        if not w:
            return
        try:
            if tabs and self._narrow is None and w.width < 900:
                self._narrow = (w.width, w.height)
                scr = webview.screens[0] if webview.screens else None
                sw, sh = (scr.width, scr.height) if scr else WIDE
                width, height = min(WIDE[0], sw - 40), min(max(WIDE[1], w.height), sh - 60)
                w.resize(width, height)
                if w.x + width > sw or w.y + height > sh:
                    w.move(max(0, min(w.x, sw - width - 20)), max(0, min(w.y, sh - height - 40)))
            elif not tabs and self._narrow:
                w.resize(*self._narrow)
                self._narrow = None
        except Exception as e:                       # taille non modifiable (fenêtre maximisée…) : sans gravité
            log.info("Redimensionnement ignoré : %s", e)


def main() -> None:
    cfg.APP_DIR.mkdir(parents=True, exist_ok=True)
    selfupdate.on_start(sys.argv)                    # après une mise à jour : attendre l'ancienne version
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s",
                        filename=str(cfg.APP_DIR / "client.log"), encoding="utf-8")
    api = Api()
    s = api._settings
    ui_dir = cfg.resource_path("jarvis_client", "ui")
    try:
        local = LocalServer(ui_dir, lambda: (api._settings.get("server_url", ""), api._settings.get("token", "")))
        url = local.ui_url
    except OSError as e:                              # repli : interface en fichier local, sans visionneuse
        log.error("Serveur local de la visionneuse indisponible : %s", e)
        local, url = None, str(ui_dir / "index.html")
    window = webview.create_window(
        "J.A.R.V.I.S", url=url, js_api=api,
        width=440, height=700, min_size=(360, 520), background_color="#060a12",
        on_top=bool(s.get("always_on_top")), minimized=bool(s.get("start_minimized")),
    )
    api._window = window

    def call_js(code: str) -> None:
        runner = getattr(window, "run_js", None)
        (runner or window.evaluate_js)(code)

    engine = VoiceEngine(s, UI(call_js))
    api._engine = engine

    reduced = {"on": bool(s.get("start_minimized"))}

    def attention() -> None:                         # une demande d'accord doit être vue : fenêtre ré-affichée
        try:
            if reduced["on"]:
                window.restore()
            window.show()
        except Exception:
            pass

    engine.on_attention = attention
    try:
        window.events.minimized += lambda *a: reduced.update(on=True)
        window.events.restored += lambda *a: reduced.update(on=False)
        window.events.maximized += lambda *a: reduced.update(on=False)
    except Exception:                                # ancienne version de pywebview : sans gravité
        pass
    api._timers = TimerWatch(engine, UI(call_js))
    if local:
        api._viewer = Viewer(local, lambda: engine.server, engine.local_paths)
    started = {"done": False}

    def on_drop(event: dict) -> None:
        # glisser-déposer de fichiers : sur les onglets → affichage ; ailleurs → joint au prochain message
        paths = [f["pywebviewFullPath"] for f in (event.get("dataTransfer") or {}).get("files") or []
                 if f.get("pywebviewFullPath")]
        if not paths:
            return
        zone = ""
        try:
            zone = window.evaluate_js("document.body.dataset.dropzone || ''") or ""
        except Exception:
            pass
        if zone == "viewer" and api._viewer:
            UI(call_js).js("openPaths", paths)
        else:
            for p in paths:
                engine.attach(p)

    def watch_updates():
        # une nouvelle version du logiciel est-elle proposée par le serveur ? (au démarrage puis toutes les 6 h)
        import time as _t
        _t.sleep(25)
        while True:
            info = api.check_update()
            if info.get("available"):
                UI(call_js).js("showUpdate", info)
            _t.sleep(6 * 3600)

    def on_loaded():
        if not started["done"]:
            started["done"] = True
            engine.start()
            api._timers.start()                  # sonneries des minuteurs (canal en direct)
            if selfupdate.frozen():
                import threading
                threading.Thread(target=watch_updates, daemon=True, name="jarvis-update-watch").start()
            try:
                from webview.dom import DOMEventHandler
                window.dom.document.events.drop += DOMEventHandler(on_drop, True, True)
            except Exception as e:                       # glisser-déposer indisponible : le trombone suffit
                log.warning("Glisser-déposer indisponible : %s", e)

    window.events.loaded += on_loaded
    def on_closed():
        engine.shutdown()
        for w in list(webview.windows):              # fenêtres de navigation ouvertes depuis les onglets
            if w is not window:
                try:
                    w.destroy()
                except Exception:
                    pass
        if local:
            local.close()

    window.events.closed += on_closed
    # vidéos lancées par Jarvis : lecture automatique sans clic (les arguments par défaut de pywebview sont repris)
    os.environ.setdefault("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS",
                          "--disable-features=ElasticOverscroll --autoplay-policy=no-user-gesture-required")
    webview.start(debug="--debug" in sys.argv, private_mode=False)
