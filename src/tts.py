"""Text-to-speech with Kokoro (open source, runs on CPU).

Kokoro has no true child voices. We use bright voices and raise the pitch only SLIGHTLY so they
sound younger. Big pitch shifts are what make a voice sound robotic and "chipmunk", so the shift is
capped (MAX_PITCH) and done with a proper low-pass resampler. Each character keeps its own sound
through a different Kokoro voice, not through extreme pitch. Do NOT clone a real child's voice
without a parent's written consent.
"""
import os
from math import gcd

import numpy as np

SR = 24000
# Highest pitch shift allowed. 1.0 = Kokoro's own natural voice. Each character sets its own
# pitch in cast.py (mostly 1.05-1.10); only the youngest boy voice goes higher. Above ~1.2 speech
# starts to sound mechanical.
MAX_PITCH = float(os.environ.get("VOICE_MAX_PITCH", "1.20"))
FADE = int(0.015 * SR)       # 15 ms fade in/out: no clicks at the edges of a line
JOIN_GAP = int(0.10 * SR)    # a short natural breath between sentences inside one line


def _pitch_up(audio: np.ndarray, factor: float) -> np.ndarray:
    """Raise pitch by `factor` (also shortens audio; compensate with speed).
    Uses polyphase resampling (anti-aliased), not straight-line interpolation."""
    if abs(factor - 1.0) < 1e-3:
        return audio
    from scipy.signal import resample_poly
    up, down = 100, int(round(100 * factor))
    g = gcd(up, down)
    return resample_poly(audio, up // g, down // g).astype(np.float32)


def _soft_edges(audio: np.ndarray) -> np.ndarray:
    if len(audio) > 2 * FADE:
        audio = audio.copy()
        audio[:FADE] *= np.linspace(0, 1, FADE, dtype=np.float32)
        audio[-FADE:] *= np.linspace(1, 0, FADE, dtype=np.float32)
    return audio


_pipe = None


def _get_pipe():
    global _pipe
    if _pipe is None:
        from kokoro import KPipeline  # pip install kokoro
        _pipe = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M")  # American English
    return _pipe


def _synth(pipe, text: str, voice: str, speed: float) -> list:
    chunks = []
    for _, _, audio in pipe(text, voice=voice, speed=speed):
        chunks.append(_soft_edges(np.asarray(audio, dtype=np.float32)))
        chunks.append(np.zeros(JOIN_GAP, dtype=np.float32))
    return chunks[:-1] if chunks else []


def speak(text: str, voice: str = "af_heart", speed: float = 0.9,
          pitch: float = 1.08, fake: bool = False) -> np.ndarray:
    """Return mono float32 audio at 24 kHz for `text`."""
    pitch = max(1.0, min(float(pitch), MAX_PITCH))
    if fake:  # offline test mode: silence sized like speech
        seconds = max(1.5, len(text.split()) * 0.45)
        return np.zeros(int(seconds * SR), dtype=np.float32)
    pipe = _get_pipe()
    speed = speed / pitch  # the pitch shift shortens the audio; pre-compensate so pace stays natural
    try:
        chunks = _synth(pipe, text, voice, speed)
    except Exception as err:  # a voice that cannot be loaded must never stop the video
        if voice == "af_heart":
            raise
        print(f"Voice {voice} unavailable ({err}); using af_heart instead.")
        chunks = _synth(pipe, text, "af_heart", speed)
    audio = np.concatenate(chunks) if chunks else np.zeros(SR, dtype=np.float32)
    return _soft_edges(_pitch_up(audio, pitch))
