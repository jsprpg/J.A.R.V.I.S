"""Logiciel PC : voix en continu (ordre des phrases) et « Hey Jarvis » pendant qu'il parle (sans son réel)."""
import queue
import sys
import threading
import time
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from jarvis_client import voice  # noqa: E402


class FakeOut:
    def __init__(self, *a, **k): pass
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def write(self, data): time.sleep(0.002)


class FakeWake:
    def __init__(self, scores): self.scores, self.resets = list(scores), 0
    def predict(self, frame): return {"hey": self.scores.pop(0) if self.scores else 0.0}
    def reset(self): self.resets += 1


class FakeUI:
    def state(self, *a): pass
    def level(self, *a): pass
    def error(self, *a): pass


def engine(scores=(), barge=True):
    e = voice.VoiceEngine.__new__(voice.VoiceEngine)
    e.settings = {"barge_in": barge, "wake_enabled": True, "wake_threshold": 0.5}
    e.ui = FakeUI()
    e.q = queue.Queue()
    e.interrupt, e.trigger, e.stop_flag = threading.Event(), threading.Event(), threading.Event()
    e.wake_model, e.wake_key = FakeWake(scores), "hey"
    e.speaking = False
    return e


@pytest.fixture(autouse=True)
def no_sound(monkeypatch):
    monkeypatch.setattr(voice.sd, "OutputStream", FakeOut)


AUDIO = np.zeros(22050, dtype=np.int16)            # 1 s de silence


def test_hey_jarvis_coupe_la_parole():
    e = engine(scores=[0.1, 0.95])
    for _ in range(2):
        e.q.put(np.zeros(1280, dtype=np.int16))
    assert e._play(AUDIO, 22050) is False           # interrompu
    assert e.interrupt.is_set() and e.trigger.is_set()   # il écoute la nouvelle demande


def test_sa_propre_voix_ne_declenche_pas():
    """Score 0.6 : déclencherait au repos (seuil 0.5) mais pas pendant qu'il parle (seuil 0.7)."""
    e = engine(scores=[0.6, 0.6])
    for _ in range(2):
        e.q.put(np.zeros(1280, dtype=np.int16))
    assert e._play(AUDIO, 22050) is True
    assert not e.trigger.is_set()


def test_option_desactivee():
    e = engine(scores=[0.99], barge=False)
    e.q.put(np.zeros(1280, dtype=np.int16))
    assert e._play(AUDIO, 22050) is True


def test_phrases_dites_dans_l_ordre():
    said = []

    class E:
        def _synth(self, text):
            time.sleep(0.05 if text == "un" else 0.0)  # la 1re phrase est la plus lente à synthétiser
            return text, 1

        def _play(self, audio, rate, last=True):
            said.append(audio)
            return True

        def _drain(self): pass

    sp = voice._Speaker(E())
    for t in ("un", "deux", "trois", "…"):
        sp.say(t)
    sp.finish()
    assert said == ["un", "deux", "trois"] and sp.count == 3


def test_interruption_arrete_la_suite():
    said = []

    class E:
        def _synth(self, text): return text, 1
        def _play(self, audio, rate, last=True):
            said.append(audio)
            return False                              # l'utilisateur a coupé la parole
        def _drain(self): pass

    sp = voice._Speaker(E())
    for t in ("un", "deux", "trois"):
        sp.say(t)
    sp.finish()
    assert said == ["un"]
