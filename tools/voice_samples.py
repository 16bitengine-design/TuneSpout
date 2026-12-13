"""Render a short sample of every cast voice so you can listen before a daily run.

  python tools/voice_samples.py            # writes out/voice_samples/<name>.wav
  VOICE_MAX_PITCH=1.0 python tools/voice_samples.py   # Kokoro's untouched natural sound
"""
import sys
from pathlib import Path

import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import tts  # noqa: E402
from characters.cast import CAST_ANIMALS, CAST_KIDS  # noqa: E402

out = Path("out/voice_samples")
out.mkdir(parents=True, exist_ok=True)
for who in list(CAST_KIDS) + list(CAST_ANIMALS.values()):
    voice, speed, pitch = who["voice"]
    audio = tts.speak(f"Hi, I am {who['name']}! Let us count the ducks together.", voice, speed, pitch)
    sf.write(out / f"{who['name']}.wav", audio, tts.SR)
    print("wrote", out / f"{who['name']}.wav", f"({voice}, speed {speed}, pitch {min(pitch, tts.MAX_PITCH)})")
