"""Render Jomo's line in several candidate voices so you can pick the most child-like one.

  python tools/jomo_voice_options.py     # writes out/jomo_options/<number>_<voice>_<pitch>.wav
Pick a number, then put that voice, speed and pitch on Jomo's line in src/characters/cast.py.
"""
import sys
from pathlib import Path

import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import tts  # noqa: E402

OPTIONS = [  # (kokoro voice, speed, pitch)
    ("am_puck", 0.97, 1.18),   # 1  current choice: lightest male voice, lifted
    ("am_puck", 0.97, 1.0),    # 2  same voice, no lift (to hear what the lift does)
    ("af_kore", 0.97, 1.05),   # 3  bright young-sounding voice
    ("af_river", 0.97, 1.05),  # 4
    ("af_sarah", 0.97, 1.05),  # 5
    ("af_jessica", 0.97, 1.05),  # 6
    ("am_eric", 0.97, 1.20),   # 7  male voice, lifted
]
LINE = "Hi, I am Jomo! Let us count the baby ducks together. One, two, three!"
out = Path("out/jomo_options")
out.mkdir(parents=True, exist_ok=True)
for i, (voice, speed, pitch) in enumerate(OPTIONS, 1):
    path = out / f"{i}_{voice}_pitch{pitch}.wav"
    sf.write(path, tts.speak(LINE, voice, speed, pitch), tts.SR)
    print("wrote", path)
