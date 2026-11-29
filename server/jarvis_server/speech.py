"""Voix côté serveur : reconnaissance (faster-whisper) et synthèse (Piper, Kokoro, Edge Neural)."""
from __future__ import annotations

import asyncio
import io
import threading
import wave
from pathlib import Path

import httpx
import numpy as np

from .config import DATA_DIR, config
from .db import db

VOICES_DIR = DATA_DIR / "voices"
KOKORO_DIR = DATA_DIR / "kokoro"
HF_BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main"
KOKORO_BASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0"

PIPER_VOICES = {
    "fr_FR-siwis-medium": "fr/fr_FR/siwis/medium",
    "fr_FR-tom-medium": "fr/fr_FR/tom/medium",
    "fr_FR-upmc-medium": "fr/fr_FR/upmc/medium",
    "fr_FR-mls-medium": "fr/fr_FR/mls/medium",
    "fr_FR-gilles-low": "fr/fr_FR/gilles/low",
    "en_GB-alan-medium": "en/en_GB/alan/medium",
    "en_US-ryan-high": "en/en_US/ryan/high",
}

# Catalogue présenté dans le panel. id = "<moteur>:<voix>"
VOICE_CATALOG = [
    # Edge Neural : qualité studio, nécessite Internet (le texte est envoyé à Microsoft)
    {"id": "edge:fr-FR-RemyMultilingualNeural", "label": "Rémy — homme, très naturel", "lang": "fr", "engine": "edge"},
    {"id": "edge:fr-FR-HenriNeural", "label": "Henri — homme, posé", "lang": "fr", "engine": "edge"},
    {"id": "edge:fr-FR-VivienneMultilingualNeural", "label": "Vivienne — femme, très naturelle", "lang": "fr", "engine": "edge"},
    {"id": "edge:fr-FR-DeniseNeural", "label": "Denise — femme", "lang": "fr", "engine": "edge"},
    {"id": "edge:fr-FR-EloiseNeural", "label": "Éloïse — femme, jeune", "lang": "fr", "engine": "edge"},
    {"id": "edge:fr-CA-ThierryNeural", "label": "Thierry — homme, québécois", "lang": "fr", "engine": "edge"},
    {"id": "edge:fr-BE-GerardNeural", "label": "Gérard — homme, belge", "lang": "fr", "engine": "edge"},
    {"id": "edge:fr-CH-FabriceNeural", "label": "Fabrice — homme, suisse", "lang": "fr", "engine": "edge"},
    {"id": "edge:en-GB-RyanNeural", "label": "Ryan — British male (JARVIS)", "lang": "en", "engine": "edge"},
    {"id": "edge:en-GB-ThomasNeural", "label": "Thomas — British male", "lang": "en", "engine": "edge"},
    # Kokoro : neuronal haute qualité, 100 % local (modèle 350 Mo téléchargé au premier usage)
    {"id": "kokoro:ff_siwis", "label": "Siwis HD — femme", "lang": "fr", "engine": "kokoro"},
    {"id": "kokoro:bm_george", "label": "George — British male (JARVIS)", "lang": "en", "engine": "kokoro"},
    {"id": "kokoro:bm_lewis", "label": "Lewis — British male", "lang": "en", "engine": "kokoro"},
    {"id": "kokoro:bm_daniel", "label": "Daniel — British male", "lang": "en", "engine": "kokoro"},
    {"id": "kokoro:bm_fable", "label": "Fable — British male", "lang": "en", "engine": "kokoro"},
    # Piper : léger et rapide, 100 % local (idéal Raspberry Pi)
    {"id": "piper:fr_FR-tom-medium", "label": "Tom — homme", "lang": "fr", "engine": "piper"},
    {"id": "piper:fr_FR-siwis-medium", "label": "Siwis — femme", "lang": "fr", "engine": "piper"},
    {"id": "piper:fr_FR-upmc-medium", "label": "UPMC — femme", "lang": "fr", "engine": "piper"},
    {"id": "piper:fr_FR-mls-medium", "label": "MLS — homme", "lang": "fr", "engine": "piper"},
    {"id": "piper:fr_FR-gilles-low", "label": "Gilles — homme (basse qualité)", "lang": "fr", "engine": "piper"},
    {"id": "piper:en_GB-alan-medium", "label": "Alan — British male", "lang": "en", "engine": "piper"},
]
ENGINES = {
    "edge": {"label": "Edge Neural (en ligne, qualité maximale)", "module": "edge_tts", "local": False},
    "kokoro": {"label": "Kokoro (local, haute qualité)", "module": "kokoro_onnx", "local": True},
    "piper": {"label": "Piper (local, léger)", "module": "piper", "local": True},
}
FALLBACK_VOICE = "piper:fr_FR-siwis-medium"

_stt_model = None
_stt_lock = threading.Lock()
_voices: dict[str, object] = {}
_tts_lock = threading.Lock()


# ----- STT --------------------------------------------------------------------------------
def stt_available() -> bool:
    try:
        import faster_whisper  # noqa: F401
        return bool(config.data["stt"].get("enabled", True))
    except ImportError:
        return False


def _load_stt():
    global _stt_model
    with _stt_lock:
        if _stt_model is None:
            from faster_whisper import WhisperModel
            cfg = config.data["stt"]
            device = cfg.get("device", "auto")
            try:
                _stt_model = WhisperModel(cfg.get("model", "small"), device=device,
                                          compute_type=cfg.get("compute_type", "int8"),
                                          download_root=str(DATA_DIR / "whisper"))
            except Exception:
                _stt_model = WhisperModel(cfg.get("model", "small"), device="cpu", compute_type="int8",
                                          download_root=str(DATA_DIR / "whisper"))
            db.log("stt", f"Modèle Whisper « {cfg.get('model')} » chargé")
    return _stt_model


def reset_stt() -> None:
    global _stt_model
    with _stt_lock:
        _stt_model = None


def _decode(data: bytes, target_rate: int = 16000) -> np.ndarray:
    """Décode un fichier audio en float32 mono (WAV natif, sinon PyAV : webm/ogg/mp3...)."""
    try:
        with wave.open(io.BytesIO(data), "rb") as wf:
            rate, ch, width = wf.getframerate(), wf.getnchannels(), wf.getsampwidth()
            raw = wf.readframes(wf.getnframes())
        if width == 2:
            audio = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
            if ch > 1:
                audio = audio.reshape(-1, ch).mean(axis=1)
            if rate != target_rate:
                n = int(len(audio) * target_rate / rate)
                audio = np.interp(np.linspace(0, len(audio) - 1, n), np.arange(len(audio)), audio)
            return audio.astype(np.float32)
    except (wave.Error, EOFError):
        pass
    import av
    out = []
    with av.open(io.BytesIO(data), mode="r") as container:
        resampler = av.AudioResampler(format="s16", layout="mono", rate=target_rate)
        for frame in container.decode(audio=0):
            for f in resampler.resample(frame):
                out.append(f.to_ndarray().reshape(-1))
        for f in resampler.resample(None):
            out.append(f.to_ndarray().reshape(-1))
    if not out:
        return np.zeros(0, dtype=np.float32)
    return (np.concatenate(out).astype(np.float32) / 32768.0)


def _transcribe(data: bytes, suffix: str) -> str:
    model = _load_stt()
    audio = _decode(data)
    if audio.size < 1600:
        return ""
    lang = config.data.get("language", "fr")
    segments, _ = model.transcribe(audio, language=lang, vad_filter=True, beam_size=5)
    return " ".join(s.text.strip() for s in segments).strip()


async def transcribe(data: bytes, filename: str = "audio.wav") -> str:
    suffix = Path(filename).suffix or ".wav"
    return await asyncio.to_thread(_transcribe, data, suffix)


# ----- TTS --------------------------------------------------------------------------------
def _engine_installed(engine: str) -> bool:
    import importlib.util
    return importlib.util.find_spec(ENGINES[engine]["module"]) is not None


def tts_available() -> bool:
    return bool(config.data["tts"].get("enabled", True)) and any(_engine_installed(e) for e in ENGINES)


def normalize_voice(voice: str | None) -> str:
    voice = voice or FALLBACK_VOICE
    return voice if ":" in voice else f"piper:{voice}"     # compatibilité anciennes configs


def voices_info() -> dict:
    installed = {e: _engine_installed(e) for e in ENGINES}
    cfg = config.data["tts"]
    return {
        "current": normalize_voice(cfg.get("voice")),
        "rate": cfg.get("rate", 1.0),
        "pitch": cfg.get("pitch", 0),
        "engines": {e: {"label": info["label"], "local": info["local"], "installed": installed[e]}
                    for e, info in ENGINES.items()},
        "voices": [v for v in VOICE_CATALOG if installed[v["engine"]]],
    }


def _wav(samples: np.ndarray, rate: int) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes((np.clip(samples, -1, 1) * 32767).astype(np.int16).tobytes())
    return buf.getvalue()


def _download(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    with httpx.stream("GET", url, follow_redirects=True, timeout=600) as r:
        r.raise_for_status()
        expected = int(r.headers.get("content-length") or 0)
        with open(tmp, "wb") as f:
            for chunk in r.iter_bytes():
                f.write(chunk)
    if expected and tmp.stat().st_size != expected:
        tmp.unlink(missing_ok=True)
        raise IOError(f"Téléchargement incomplet de {dest.name} (disque plein ?)")
    tmp.replace(dest)


# -- Piper (local, léger) ----------------------------------------------------------------------
def _piper_path(name: str) -> Path:
    path = VOICES_DIR / f"{name}.onnx"
    if path.exists() and Path(str(path) + ".json").exists():
        return path
    sub = PIPER_VOICES.get(name)
    if not sub:
        raise ValueError(f"Voix Piper inconnue : {name}")
    for ext in (".onnx", ".onnx.json"):
        _download(f"{HF_BASE}/{sub}/{name}{ext}", VOICES_DIR / f"{name}{ext}")
    db.log("tts", f"Voix Piper « {name} » téléchargée")
    return path


def _piper(text: str, name: str, rate: float) -> bytes:
    from piper import PiperVoice
    voice = _voices.get(f"piper:{name}")
    if voice is None:
        voice = PiperVoice.load(str(_piper_path(name)))
        _voices[f"piper:{name}"] = voice
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        try:
            from piper import SynthesisConfig
            voice.synthesize_wav(text, wf, syn_config=SynthesisConfig(length_scale=1.0 / max(rate, 0.3)))
        except ImportError:
            voice.synthesize_wav(text, wf)
    return buf.getvalue()


# -- Kokoro (local, haute qualité) ------------------------------------------------------------
def _kokoro_model():
    model = _voices.get("kokoro")
    if model is None:
        from kokoro_onnx import Kokoro
        for name in ("kokoro-v1.0.onnx", "voices-v1.0.bin"):
            if not (KOKORO_DIR / name).exists():
                db.log("tts", f"Téléchargement du modèle Kokoro ({name})…")
                _download(f"{KOKORO_BASE}/{name}", KOKORO_DIR / name)
        model = Kokoro(str(KOKORO_DIR / "kokoro-v1.0.onnx"), str(KOKORO_DIR / "voices-v1.0.bin"))
        _voices["kokoro"] = model
    return model


def _kokoro(text: str, name: str, rate: float) -> bytes:
    lang = {"f": "fr-fr", "b": "en-gb", "a": "en-us", "e": "es", "i": "it", "p": "pt-br"}.get(name[0], "en-us")
    samples, sr = _kokoro_model().create(text, voice=name, speed=max(0.5, min(rate, 2.0)), lang=lang)
    return _wav(samples, sr)


# -- Edge Neural (en ligne, qualité maximale) ----------------------------------------------------
def _edge(text: str, name: str, rate: float, pitch: int) -> bytes:
    import edge_tts

    async def run() -> bytes:
        comm = edge_tts.Communicate(text, name, rate=f"{round((rate - 1) * 100):+d}%", pitch=f"{int(pitch):+d}Hz")
        data = b""
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                data += chunk["data"]
        return data

    mp3 = asyncio.run(run())
    if not mp3:
        raise RuntimeError("Edge TTS n'a renvoyé aucun son")
    return _wav(_decode(mp3, 24000), 24000)


def _synthesize(text: str, voice_id: str | None, rate: float | None = None, pitch: int | None = None) -> bytes:
    cfg = config.data["tts"]
    rate = float(rate if rate is not None else (cfg.get("rate", 1.0) or 1.0))
    pitch = int(pitch if pitch is not None else (cfg.get("pitch", 0) or 0))
    voice_id = normalize_voice(voice_id)
    engine, name = voice_id.split(":", 1)
    with _tts_lock:
        try:
            if engine == "edge":
                return _edge(text, name, rate, pitch)
            if engine == "kokoro":
                return _kokoro(text, name, rate)
            return _piper(text, name, rate)
        except Exception as e:
            fallback = normalize_voice(cfg.get("fallback_voice") or FALLBACK_VOICE)
            if voice_id == fallback:
                raise
            db.log("tts", f"Voix {voice_id} indisponible ({e}) : repli sur {fallback}", "warning")
            f_engine, f_name = fallback.split(":", 1)
            return _kokoro(text, f_name, rate) if f_engine == "kokoro" else _piper(text, f_name, rate)


async def synthesize(text: str, voice: str | None = None, rate: float | None = None, pitch: int | None = None) -> bytes:
    return await asyncio.to_thread(_synthesize, text, voice or config.data["tts"].get("voice"), rate, pitch)
