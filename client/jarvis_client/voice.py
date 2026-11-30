"""Moteur vocal : écoute du micro, mot d'activation « Hey Jarvis », enregistrement, synthèse et lecture."""
from __future__ import annotations

import io
import logging
import queue
import threading
import time
import wave
from typing import Callable

import numpy as np
import sounddevice as sd

from . import devicectl
from .blender3d import LABELS as BLENDER_LABELS, BlenderLink
from .server import JarvisServer, ServerError
from .settings import resource_path

log = logging.getLogger("jarvis.voice")

RATE = 16000
FRAME = 1280                     # 80 ms, taille attendue par openWakeWord
FRAME_S = FRAME / RATE
CONVERSATION_TTL = 600           # une conversation reste ouverte 10 min


def list_input_devices() -> list[dict]:
    try:
        default_api = sd.query_devices(kind="input")["hostapi"]
    except Exception:
        default_api = 0
    out = []
    for i, d in enumerate(sd.query_devices()):
        if d["max_input_channels"] > 0 and d["hostapi"] == default_api:
            out.append({"index": i, "name": d["name"]})
    return out


def list_local_voices() -> list[str]:
    try:
        import comtypes
        import comtypes.client
        comtypes.CoInitialize()
        v = comtypes.client.CreateObject("SAPI.SpVoice", dynamic=True)
        vs = v.GetVoices()
        return [vs.Item(i).GetDescription() for i in range(vs.Count)]
    except Exception:
        return []


def wav_bytes(samples: np.ndarray, rate: int = RATE) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(samples.astype(np.int16).tobytes())
    return buf.getvalue()


def read_wav(data: bytes) -> tuple[np.ndarray, int]:
    with wave.open(io.BytesIO(data), "rb") as wf:
        rate, ch, width = wf.getframerate(), wf.getnchannels(), wf.getsampwidth()
        raw = wf.readframes(wf.getnframes())
    if width != 2:
        raise ValueError("WAV 16 bits attendu")
    audio = np.frombuffer(raw, dtype=np.int16)
    if ch > 1:
        audio = audio.reshape(-1, ch).mean(axis=1).astype(np.int16)
    return audio, rate


def _thumb_b64(path: str, side: int = 768) -> str:
    """Miniature JPEG en base64 d'une image (rendu 3D montré au modèle)."""
    import base64
    try:
        from PIL import Image
        with Image.open(path) as im:
            im = im.convert("RGB")
            im.thumbnail((side, side))
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=85)
        return base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception as e:
        log.warning("Miniature impossible : %s", e)
        return ""


def level_of(chunk: np.ndarray) -> float:
    if chunk.size == 0:
        return 0.0
    rms = float(np.sqrt(np.mean((chunk.astype(np.float32) / 32768.0) ** 2)))
    return min(1.0, (rms / 0.12) ** 0.7)



class _Speaker:
    """Voix en continu : la phrase suivante est synthétisée pendant que la précédente est dite."""

    def __init__(self, engine) -> None:
        self.engine = engine
        self.texts: queue.Queue = queue.Queue()
        self.audio: queue.Queue = queue.Queue(maxsize=3)
        self.count = 0
        self.stopped = threading.Event()
        self.threads: list[threading.Thread] = []

    def say(self, text: str) -> None:
        if not any(ch.isalnum() for ch in text) or self.stopped.is_set():
            return
        if not self.threads:
            for target, name in ((self._synth, "jarvis-tts"), (self._play, "jarvis-voix")):
                t = threading.Thread(target=target, daemon=True, name=name)
                t.start()
                self.threads.append(t)
        self.count += 1
        self.texts.put(text)

    def _synth(self) -> None:
        while True:
            text = self.texts.get()
            if text is None or self.stopped.is_set():
                self.audio.put(None)
                return
            try:
                self.audio.put(self.engine._synth(text))
            except Exception as e:                       # une phrase ratée ne coupe pas la suite
                log.warning("Synthèse vocale impossible : %s", e)

    def _play(self) -> None:
        while True:
            item = self.audio.get()
            if item is None:
                return
            if self.stopped.is_set():
                continue
            if not self.engine._play(*item, last=False):
                self.stopped.set()                       # interrompu par l'utilisateur : on se tait

    def finish(self) -> None:
        """Attend la fin des phrases (appelé quand la réponse est complète)."""
        self.texts.put(None)
        for t in self.threads:
            t.join()
        self.engine._drain()

    def stop(self) -> None:
        self.stopped.set()
        if self.threads:
            self.finish()


class UI:
    """Pont vers l'interface (fonctions JS de la fenêtre pywebview)."""

    def __init__(self, call_js: Callable[[str], None]):
        self._call = call_js

    def js(self, fn: str, *args) -> None:
        import json
        try:
            self._call(f"window.jarvis && window.jarvis.{fn}({', '.join(json.dumps(a) for a in args)})")
        except Exception:
            pass

    def state(self, s: str, label: str = "") -> None:
        self.js("setState", s, label)

    def level(self, v: float) -> None:
        self.js("setLevel", round(v, 3))

    def message(self, role: str, text: str, meta: str = "", links: list[dict] | None = None) -> None:
        self.js("addMessage", role, text, meta, links or [])

    def actions(self, actions: list[dict]) -> None:
        """Onglets à ouvrir / fermer demandés par Jarvis (outil open_tab / close_tabs)."""
        self.js("applyActions", actions)

    def status(self, info: dict) -> None:
        self.js("setStatus", info)

    def error(self, text: str) -> None:
        self.js("showError", text)

    def attachments(self, items: list[dict]) -> None:
        self.js("setAttachments", items)


class VoiceEngine(threading.Thread):
    def __init__(self, settings: dict, ui: UI):
        super().__init__(daemon=True, name="jarvis-voice")
        self.settings = settings
        self.ui = ui
        self.q: queue.Queue[np.ndarray] = queue.Queue(maxsize=400)
        self.stop_flag = threading.Event()
        self.interrupt = threading.Event()
        self.trigger = threading.Event()
        self.texts: queue.Queue[str] = queue.Queue()
        self.attachments: list[dict] = []        # fichiers joints au prochain message (voix ou texte)
        self.local_paths: dict[str, str] = {}    # id serveur → chemin sur ce PC (affichage sans re-télécharger)
        self.blender = BlenderLink(settings)     # logiciel 3D piloté par Jarvis (outils blender_*)
        self.att_lock = threading.Lock()
        self.busy = False
        self.speaking = False
        self.wake_model = None
        self.wake_key = None
        self.vad = None
        self.stream = None
        self.server: JarvisServer | None = None
        self.server_info: dict = {}
        self.conv_id: str | None = None
        self.conv_last = 0.0
        self.confirms: dict[str, list] = {}       # accords demandés à l'utilisateur : id → [évènement, réponse]
        self.on_attention: Callable[[], None] | None = None   # ramène la fenêtre au premier plan
        self.reload_needed = threading.Event()

    # ----- initialisation ------------------------------------------------------------------
    def _load_models(self) -> None:
        models = resource_path("models")
        try:
            from openwakeword.model import Model
            from openwakeword.vad import VAD
            self.vad = VAD(model_path=str(models / "silero_vad.onnx"))
            self.wake_model = Model(
                wakeword_models=[str(models / "hey_jarvis_v0.1.onnx")],
                inference_framework="onnx",
                melspec_model_path=str(models / "melspectrogram.onnx"),
                embedding_model_path=str(models / "embedding_model.onnx"),
            )
            self.wake_key = next(iter(self.wake_model.models.keys()))
        except Exception as e:
            log.exception("openWakeWord indisponible")
            self.ui.error(f"Détection « Hey Jarvis » indisponible : {e}. Cliquez sur la boule pour parler.")

    def _connect(self) -> bool:
        if self.server:
            self.server.close()
        url, token = self.settings.get("server_url", ""), self.settings.get("token", "")
        if not url or not token:
            self.server = None
            self.ui.status({"online": False, "error": "Configurez l'adresse du serveur et le jeton (⚙)."})
            return False
        self.server = JarvisServer(url, token)
        try:
            self.server_info = self.server.status()
            self.ui.status({"online": True, "name": self.server_info.get("assistant_name", "Jarvis"),
                            "model": self.server_info.get("model"), "stt": self.server_info.get("stt"),
                            "tts": self.server_info.get("tts"), "wake": bool(self.wake_model)})
            if not self.server_info.get("stt"):
                self.ui.error("La reconnaissance vocale n'est pas installée sur le serveur : seule la saisie texte fonctionnera.")
            return True
        except ServerError as e:
            self.ui.status({"online": False, "error": str(e)})
            return False

    def _open_mic(self) -> None:
        if self.stream:
            try:
                self.stream.close()
            except Exception:
                pass

        def cb(indata, frames, t, status):
            try:
                self.q.put_nowait(indata[:, 0].copy())
            except queue.Full:
                pass

        try:
            self.stream = sd.InputStream(samplerate=RATE, channels=1, dtype="int16", blocksize=FRAME,
                                         device=self.settings.get("input_device"), callback=cb)
            self.stream.start()
        except Exception as e:
            self.stream = None
            self.ui.error(f"Micro inaccessible : {e}")

    def reload(self, settings: dict) -> None:
        self.settings = settings
        self.blender.settings = settings
        self.reload_needed.set()

    def shutdown(self) -> None:
        self.stop_flag.set()
        self.interrupt.set()

    # ----- boucle principale ----------------------------------------------------------------
    def run(self) -> None:
        try:
            import comtypes
            comtypes.CoInitialize()
        except Exception:
            pass
        self.ui.state("thinking", "initialisation")
        self._load_models()
        self._open_mic()
        online = self._connect()
        self._idle()
        last_retry = time.time()
        while not self.stop_flag.is_set():
            if self.reload_needed.is_set():
                self.reload_needed.clear()
                self._open_mic()
                online = self._connect()
            if not online and time.time() - last_retry > 15:
                last_retry = time.time()
                online = self._connect()
            if self.trigger.is_set():
                self.trigger.clear()
                self._converse()
                continue
            try:
                text = self.texts.get_nowait()
                self.interrupt.clear()
                self._answer(text)
                self._idle()
                continue
            except queue.Empty:
                pass
            try:
                frame = self.q.get(timeout=0.1)
            except queue.Empty:
                continue
            if self.wake_model is not None and self.settings.get("wake_enabled", True):
                scores = self.wake_model.predict(frame)
                if scores.get(self.wake_key, 0) >= float(self.settings.get("wake_threshold", 0.5)):
                    self.wake_model.reset()
                    self._converse()

    def _heard_wake(self) -> bool:
        """Écoute le micro pendant que Jarvis parle. Seuil plus exigeant qu'au repos : sa propre voix dans les
        haut-parleurs ne doit pas le déclencher."""
        thr = min(0.95, float(self.settings.get("wake_threshold", 0.5)) + 0.2)
        heard = False
        while True:
            try:
                frame = self.q.get_nowait()
            except queue.Empty:
                break
            try:
                if self.wake_model.predict(frame).get(self.wake_key, 0) >= thr:
                    heard = True
            except Exception:
                return False
        if heard:
            self.wake_model.reset()
        return heard

    def _idle(self) -> None:
        self.busy = False
        self._drain()
        if self.wake_model is not None:
            self.wake_model.reset()
        self.ui.level(0)
        label = "dites « Hey Jarvis »" if (self.wake_model and self.settings.get("wake_enabled", True)) else "cliquez pour parler"
        self.ui.state("idle", label)

    def _drain(self) -> None:
        while True:
            try:
                self.q.get_nowait()
            except queue.Empty:
                return

    # ----- conversation vocale -----------------------------------------------------------------
    def _converse(self) -> None:
        if not self.server:
            self.ui.error("Serveur non configuré.")
            return
        self.busy = True
        self.interrupt.clear()
        follow = False
        try:
            while not self.stop_flag.is_set():
                self.ui.state("wake" if not follow else "listening", "je vous écoute")
                if self.settings.get("chime", True) and not follow:
                    self._chime()
                audio = self._record(start_timeout=7 if not follow else 5)
                if audio is None or self.interrupt.is_set():
                    break
                self.ui.state("thinking", "transcription")
                text = self.server.transcribe(wav_bytes(audio))
                if not text:
                    break
                if not self._answer(text):
                    break
                if not self.settings.get("follow_up", True) or self.interrupt.is_set():
                    break
                follow = True
        except ServerError as e:
            self.ui.state("error", "erreur")
            self.ui.error(str(e))
            time.sleep(1.5)
        finally:
            self._idle()

    def _record(self, start_timeout: float) -> np.ndarray | None:
        if self.stream is None:
            self.ui.error("Aucun micro disponible.")
            return None
        self._drain()
        if self.vad is not None:
            self.vad.reset_states()
        frames: list[np.ndarray] = []
        started, silence, t0 = False, 0.0, time.time()
        noise = None
        while not self.stop_flag.is_set() and not self.interrupt.is_set():
            try:
                frame = self.q.get(timeout=1)
            except queue.Empty:
                continue
            frames.append(frame)
            lvl = level_of(frame)
            self.ui.level(lvl)
            if self.vad is not None:
                is_speech = self.vad.predict(frame, 640) > 0.5
            else:  # repli : seuil d'énergie adaptatif
                noise = lvl if noise is None else min(noise * 0.95 + lvl * 0.05, lvl + 0.02)
                is_speech = lvl > max(0.15, (noise or 0) * 2.5)
            if is_speech:
                started, silence = True, 0.0
            elif started:
                silence += FRAME_S
            elapsed = time.time() - t0
            if started and silence >= 1.1:
                break
            if not started and elapsed > start_timeout:
                self.ui.level(0)
                return None
            if elapsed > 25:
                break
        self.ui.level(0)
        if not started:
            return None
        return np.concatenate(frames)

    def _answer(self, text: str) -> bool:
        """Envoie une demande (voix ou texte) et lit la réponse. Renvoie False en cas d'échec."""
        if not self.server:
            self.ui.error("Serveur non configuré.")
            return False
        self.busy = True
        with self.att_lock:
            files = [a for a in self.attachments if a.get("id") and a.get("status") != "erreur"]
            self.attachments = [a for a in self.attachments if not a.get("id") and not a.get("error")]
        self.ui.attachments(self.attachments)
        self.ui.message("user", text, ("pièces jointes : " + ", ".join(a["name"] for a in files)) if files else "",
                        [{"label": a["name"], "spec": {"file": a["id"], "title": a["name"]}} for a in files])
        self.ui.state("thinking", "lecture du fichier" if any(a.get("status") != "prêt" for a in files)
                      else "réflexion")
        if time.time() - self.conv_last > CONVERSATION_TTL:
            self.conv_id = None
        speaker = _Speaker(self)
        try:
            tools = self.blender.schemas() + devicectl.TOOLS
            try:
                r = self._stream(text, [a["id"] for a in files], tools, speaker)
            except NotImplementedError:                  # serveur plus ancien : réponse d'un bloc
                r = self._client_tools(self.server.chat(text, self.conv_id, [a["id"] for a in files], tools))
        except ServerError as e:
            speaker.stop()
            self.ui.state("error", "erreur")
            self.ui.error(str(e))
            time.sleep(1.2)
            return False
        self.conv_id, self.conv_last = r["conversation_id"], time.time()
        meta = f"{r['usage']['total_tokens']} tokens"
        if r.get("tools_used"):
            meta += " · " + ", ".join(r["tools_used"])
        actions = [a for a in r.get("actions") or [] if isinstance(a, dict)]
        links = [{"label": a.get("title") or a.get("url") or "onglet", "spec": a} for a in actions
                 if a.get("type") == "open"]
        self.ui.message("assistant", r["reply"], meta, links)
        if actions:
            self.ui.actions(actions)
        if speaker.count:
            speaker.finish()                             # les phrases déjà reçues finissent d'être dites
        else:
            self.speak(r["reply"])
        return True

    def _run_tool(self, name: str, args: dict) -> tuple[str, list[str]]:
        """Outil exécuté sur ce PC à la demande du serveur (applis, lecture en cours, écran, fichiers, Blender)."""
        label = BLENDER_LABELS.get(name) or devicectl.LABELS.get(name, "outil du PC")
        self.ui.state("thinking", label)
        images: list[str] = []
        if name in devicectl.NAMES:
            result, images = devicectl.run(name, args, self._confirm)
            self.ui.state("thinking", label)             # après une éventuelle boîte de confirmation
            return result, images
        if name.startswith("blender_"):
            try:
                result, files = self.blender.call(name, args)
            except Exception as e:                       # jamais bloquer la conversation
                log.exception("Outil %s", name)
                result, files = f"Erreur : {e}", []
            if files:                                    # rendus et exports : affichés dans un onglet
                self.ui.actions([{"type": "open", "path": f} for f in files])
            if name == "blender_render":                 # Jarvis regarde son rendu pour le vérifier
                images = [b for b in (_thumb_b64(f) for f in files[:1]) if b]
            return result, images
        return f"Outil {name} non disponible sur ce PC.", images

    def _confirm(self, question: str, detail: str = "", timeout: float = devicectl.fileops.CONFIRM_TIMEOUT) -> bool:
        """Demande l'accord de l'utilisateur (boîte Confirmer / Annuler) et attend sa réponse.
        Pas de réponse à temps, clic sur la boule ou fermeture du logiciel : refus."""
        import uuid
        cid = uuid.uuid4().hex[:12]
        done = threading.Event()
        self.confirms[cid] = [done, False]
        self.ui.state("thinking", "en attente de votre accord")
        self.ui.js("askConfirm", cid, question, detail)
        if self.on_attention:
            try:
                self.on_attention()
            except Exception:
                pass
        t0 = time.time()
        try:
            while not done.wait(0.2):
                if self.stop_flag.is_set() or self.interrupt.is_set() or time.time() - t0 > timeout:
                    return False
            return bool(self.confirms[cid][1])
        finally:
            self.confirms.pop(cid, None)
            self.ui.js("closeConfirm", cid)

    def confirm_answer(self, cid: str, ok: bool) -> None:
        """Réponse de l'utilisateur à une demande d'accord (bouton Confirmer / Annuler)."""
        entry = self.confirms.get(str(cid))
        if entry:
            entry[1] = bool(ok)
            entry[0].set()

    def _stream(self, text: str, files: list[str], tools: list[dict], speaker: "_Speaker") -> dict:
        """Réponse en continu : chaque phrase est dite dès qu'elle arrive, pendant que la suite s'écrit."""
        for ev in self.server.chat_stream(text, self.conv_id, files, tools):
            kind = ev.get("type")
            if kind == "sentence":
                speaker.say(ev.get("text", ""))
            elif kind == "call":
                call = ev.get("call") or {}
                args = call.get("args") if isinstance(call.get("args"), dict) else {}
                result, images = self._run_tool(str(call.get("name", "")), args)
                self.server.chat_result(ev["session"], call.get("id", ""), result, images)
            elif kind == "done":
                return ev["result"]
            elif kind == "error":
                raise ServerError(ev.get("detail") or "Erreur du serveur")
        raise ServerError("Réponse interrompue : renvoyez votre demande.")

    def _client_tools(self, r: dict) -> dict:
        """Outils exécutés sur ce PC (Blender) à la demande du serveur, jusqu'à la réponse finale."""
        while isinstance(r, dict) and r.get("pending"):
            pend = r["pending"]
            call = pend.get("call") or {}
            name, args = str(call.get("name", "")), call.get("args") or {}
            result, images = self._run_tool(name, args if isinstance(args, dict) else {})
            r = self.server.chat_continue(pend["session"], call.get("id", ""), result, images)
        return r

    # ----- voix ----------------------------------------------------------------------------------
    def _synth(self, text: str) -> tuple[np.ndarray, int]:
        if self.settings.get("voice_engine", "server") == "server" and self.server_info.get("tts") and self.server:
            try:
                return read_wav(self.server.tts(text))
            except Exception as e:
                log.warning("TTS serveur indisponible, repli local : %s", e)
        return self._synth_local(text)

    def _synth_local(self, text: str) -> tuple[np.ndarray, int]:
        import comtypes.client
        v = comtypes.client.CreateObject("SAPI.SpVoice", dynamic=True)
        wanted = self.settings.get("local_voice") or ""
        vs = v.GetVoices()
        for i in range(vs.Count):
            desc = vs.Item(i).GetDescription()
            if (wanted and desc == wanted) or (not wanted and "French" in desc):
                v.Voice = vs.Item(i)
                break
        v.Rate = int(self.settings.get("local_rate", 0))
        stream = comtypes.client.CreateObject("SAPI.SpMemoryStream", dynamic=True)
        fmt = comtypes.client.CreateObject("SAPI.SpAudioFormat", dynamic=True)
        fmt.Type = 22  # 22 kHz, 16 bits, mono
        stream.Format = fmt
        v.AudioOutputStream = stream
        v.Speak(text, 0)
        data = np.array(stream.GetData(), dtype=np.uint8).tobytes()
        return np.frombuffer(data, dtype=np.int16), 22050

    def speak(self, text: str) -> None:
        if not any(ch.isalnum() for ch in text):          # « … » : rien à prononcer
            return
        try:
            audio, rate = self._synth(text)
        except Exception as e:
            self.ui.error(f"Synthèse vocale impossible : {e}")
            return
        self._play(audio, rate)

    def _play(self, audio: np.ndarray, rate: int, last: bool = True) -> bool:
        """Joue un son ; renvoie False si l'utilisateur a interrompu Jarvis."""
        self.speaking = True
        self.ui.state("speaking", "parle")
        chunk = int(rate * 0.04)
        stopped = False
        barge = (self.settings.get("barge_in", True) and self.wake_model is not None
                 and self.settings.get("wake_enabled", True))
        try:
            with sd.OutputStream(samplerate=rate, channels=1, dtype="int16") as out:
                for i in range(0, len(audio), chunk):
                    if self.interrupt.is_set() or self.stop_flag.is_set():
                        stopped = True
                        break
                    if barge and i % (chunk * 2) == 0 and self._heard_wake():
                        # « Hey Jarvis » pendant qu'il parle : il se tait et écoute la nouvelle demande
                        self.interrupt.set()
                        self.trigger.set()
                        stopped = True
                        break
                    part = audio[i:i + chunk]
                    self.ui.level(level_of(part) * 1.2)
                    out.write(part.reshape(-1, 1))
        except Exception as e:
            self.ui.error(f"Lecture audio impossible : {e}")
        finally:
            self.speaking = False
            self.ui.level(0)
            if last or stopped:
                self._drain()
        return not stopped

    def _chime(self) -> None:
        t = np.linspace(0, 0.09, int(22050 * 0.09), endpoint=False)
        env = np.sin(np.pi * t / 0.09)
        tone = np.concatenate([np.sin(2 * np.pi * 880 * t) * env, np.sin(2 * np.pi * 1320 * t) * env])
        try:
            sd.play((tone * 0.25 * 32767).astype(np.int16), 22050, blocking=True)
        except Exception:
            pass
        self._drain()

    # ----- commandes depuis l'interface --------------------------------------------------------------
    def press(self) -> None:
        """Clic sur la boule : écouter, ou interrompre Jarvis s'il parle / écoute."""
        if self.busy:
            self.interrupt.set()
        else:
            self.trigger.set()

    def ask(self, text: str) -> None:
        text = text.strip()
        if not text and any(a.get("id") for a in self.attachments):
            text = "Lis ce fichier et dis-moi ce qu'il contient."
        if text:
            self.texts.put(text)

    # ----- fichiers joints -----------------------------------------------------------------------
    def attach(self, path: str) -> None:
        """Envoie un fichier au serveur (dans un thread) ; il sera joint au prochain message."""
        import os
        item = {"key": f"{time.time():.6f}", "name": os.path.basename(path), "status": "envoi", "progress": 0,
                "path": path}
        with self.att_lock:
            self.attachments.append(item)
        self.ui.attachments(self.attachments)

        def work():
            try:
                if not self.server:
                    raise ServerError("Serveur non configuré.")
                row = self.server.upload(path)
                item.update(id=row["id"], status=row["status"], kind=row.get("kind", ""), progress=0)
                self.local_paths[row["id"]] = path
            except (ServerError, OSError) as e:
                item.update(status="erreur", error=str(e))
            self.ui.attachments(self.attachments)
            while item.get("id") and item["status"] not in ("prêt", "erreur") and item in self.attachments:
                time.sleep(1.5)
                try:
                    f = self.server.file_status(item["id"])
                    item.update(status=f["status"], progress=f["progress"], detail=f["detail"],
                                kind=f.get("kind", ""), name=f.get("name", item["name"]))
                except ServerError:
                    continue
                self.ui.attachments(self.attachments)

        threading.Thread(target=work, daemon=True, name="jarvis-upload").start()

    def attach_id(self, fid: str, name: str) -> None:
        """Joint au prochain message un fichier déjà lu par le serveur (depuis un onglet)."""
        with self.att_lock:
            if any(a.get("id") == fid for a in self.attachments):
                return
            self.attachments.append({"key": f"{time.time():.6f}", "id": fid, "name": name or "fichier",
                                     "status": "prêt", "progress": 1, "path": self.local_paths.get(fid)})
        self.ui.attachments(self.attachments)

    def detach(self, key: str) -> None:
        with self.att_lock:
            self.attachments = [a for a in self.attachments if a["key"] != key]
        self.ui.attachments(self.attachments)
