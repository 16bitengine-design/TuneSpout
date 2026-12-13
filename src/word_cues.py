"""Vector picture cues: when a lesson says a real-world word, show a clean vector picture of it.

This replaces the old real-photo pipeline. Photos from the internet looked uneven and spoiled
the videos, so every "thing being taught" (duck, frog, apple, house ...) is now drawn by code
in the same flat vector style as the cast. Nothing is downloaded, so there are no licences,
credits, API keys or network calls, and the same word always looks the same.

Flow
----
1. ``Lexicon.find_terms(text)``      -> which real-world words appear in a script
2. ``plan_cues(words, lex)``         -> when each picture appears (word timestamps)
3. ``prepare_cues(cues, lex, ...)``  -> draw one panel per word (words with no drawing are skipped)
4. ``apply_cue(frame, cue, t)``      -> show the panel in the upper half of the frame
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Optional

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
LEXICON_PATH = ROOT / "config" / "real_world_terms.json"
CARD_DIR = ROOT / "cache" / "cards"

# ---------------------------------------------------------------- safety ----
try:  # the repo's channel-wide list (src/ is on sys.path, like the other modules)
    from safety import NEVER_USE as _NEVER_USE  # type: ignore
except Exception:  # pragma: no cover
    _NEVER_USE = ("pig",)
BANNED = tuple({str(w).lower() for w in _NEVER_USE} | {"pig"})  # prefixes, like safety.check_lesson


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z']+", text.lower()))


def is_banned(text: str) -> bool:
    return any(w.startswith(BANNED) for w in _words(text))


# --------------------------------------------------------------- lexicon ----
TAG_RE = re.compile(r"\[\[([a-z]+)\]\]")


def strip_tags(text: str) -> str:
    """Remove [[tag]] markers so subtitles/TTS never see them."""
    return TAG_RE.sub(r"\1", text)


def _plural(term: str, irregular: dict[str, str]) -> str:
    if term in irregular:
        return irregular[term]
    if re.search(r"(s|x|z|ch|sh)$", term):
        return term + "es"
    if re.search(r"[^aeiou]y$", term):
        return term[:-1] + "ies"
    return term + "s"


@dataclass
class Lexicon:
    entries: dict[str, dict]            # base term -> {"category": ...}
    forms: dict[str, str]               # surface form -> base term
    ambiguous: set[str] = field(default_factory=set)

    @classmethod
    def load(cls, path: Path = LEXICON_PATH) -> "Lexicon":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        irregular = data.get("irregular_plurals", {})
        entries: dict[str, dict] = {}
        forms: dict[str, str] = {}
        for category, items in data["categories"].items():
            for term, info in items.items():
                if is_banned(term):
                    raise ValueError(f"'{term}' is on the banned list; remove it from the lexicon")
                entry = dict(info or {})
                entry["category"] = category
                entries[term] = entry
                forms[term] = term
                forms[_plural(term, irregular)] = term
        return cls(entries, forms, set(data.get("ambiguous", [])))

    def term_for(self, word: str) -> Optional[str]:
        """Base term for one script word, or None. Honors [[tag]] for ambiguous words."""
        w = word.strip().lower().strip(".,!?;:\"'()")
        tagged = TAG_RE.fullmatch(w)
        if tagged:
            return self.forms.get(tagged.group(1))
        base = self.forms.get(w)
        if base is None or base in self.ambiguous:
            return None
        return base

    def find_terms(self, text: str) -> list[str]:
        """Unique base terms in order of first appearance."""
        seen: list[str] = []
        for tok in re.findall(r"\[\[[a-z]+\]\]|[A-Za-z']+", text):
            base = self.term_for(tok)
            if base and base not in seen:
                seen.append(base)
        return seen


# --------------------------------------------------------------- drawing ----
def can_draw(term: str) -> bool:
    """True when the library has a hand-made vector recipe for this word."""
    from characters import animals  # noqa: F401  (registers the animals and their babies)
    from characters.items import COLORS
    from characters.library import has_recipe
    return term in COLORS or has_recipe(term)


def _draw_thing(d: ImageDraw.ImageDraw, term: str, cx: float, cy: float, r: float) -> None:
    from characters import animals  # noqa: F401
    from characters.items import COLORS, draw_item
    from characters.library import draw_named
    if term in COLORS:
        draw_item(d, term, cx, cy, r)
    else:
        draw_named(d, term, cx, cy, r)


_FONTS = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
          "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
          "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"]


def _font(size: int) -> ImageFont.ImageFont:
    for p in _FONTS:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default(size)


PANEL_Y, PANEL_W, PANEL_H = 0.015, 0.92, 0.455  # share of the frame: top half, above the caption
SS = 2  # supersampling for smooth edges


def panel_box(frame_size: tuple[int, int]) -> tuple[int, int, int, int]:
    """(x, y, width, height) of the picture panel in a frame: the upper half of the video."""
    W, H = frame_size
    pw, ph = int(W * PANEL_W), int(H * PANEL_H)
    return (W - pw) // 2, int(H * PANEL_Y), pw, ph


def make_panel(term: str, label: str, out_path: str | Path,
               frame_size: tuple[int, int] = (720, 1280)) -> Path:
    """Vector panel for the UPPER HALF of the video: a soft sky-and-grass scene, the thing drawn
    large in the middle and the word underneath (reading practice). Rounded transparent corners."""
    _, _, pw, ph = panel_box(frame_size)
    w, h = pw * SS, ph * SS
    panel = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    scene = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(scene)
    horizon = int(h * 0.66)
    for y in range(h):  # sky gradient, then a grass band
        if y < horizon:
            k = y / horizon
            d.line([(0, y), (w, y)], fill=(int(150 + 80 * k), int(212 + 30 * k), 250))
        else:
            d.line([(0, y), (w, y)], fill=(126, 205, 112))
    d.ellipse([w * 0.78, h * 0.06, w * 0.78 + h * 0.16, h * 0.06 + h * 0.16], fill=(255, 223, 80))

    r = min(w * 0.29, h * 0.29)
    ground = horizon + h * 0.02
    from characters.animals import ANIMALS
    if term in {a["baby"] for a in ANIMALS.values()} and term != "tadpole":
        r *= 1.55  # baby recipes are drawn at 60% size: scale up so they fill the panel like the grown-ups
    _draw_thing(d, term, w / 2, ground - 0.93 * r, r)  # feet on the grass line

    font = _font(int(ph * 0.13) * SS)
    box = d.textbbox((0, 0), label, font=font)
    tw, th = box[2] - box[0], box[3] - box[1]
    pad = int(ph * 0.025) * SS
    top = int(h * 0.80)
    d.rounded_rectangle(((w - tw) // 2 - 2 * pad, top, (w + tw) // 2 + 2 * pad, top + th + 2 * pad),
                        radius=(th + 2 * pad) // 2, fill=(255, 196, 61))
    d.text(((w - tw) // 2 - box[0], top + pad - box[1]), label, font=font, fill=(60, 40, 20))

    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), radius=int(w * 0.05), fill=255)
    panel.paste(scene, (0, 0), mask)
    panel = panel.resize((pw, ph), Image.LANCZOS)

    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    panel.save(out, "PNG")
    return out


# ------------------------------------------------------------------ cues ----
@dataclass
class Cue:
    term: str
    label: str
    start: float
    end: float
    image: str = ""


def plan_cues(words: list[dict], lex: Lexicon, hold: float = 2.5, min_hold: float = 1.2,
              repeat_after: float = 20.0) -> list[Cue]:
    """words = [{"word": "duck", "start": 3.2, "end": 3.5}, ...].

    A picture appears the moment its word is said and stays ``hold`` seconds. The same picture
    is not repeated within ``repeat_after`` seconds. When words come quickly (a song listing
    "duck, frog, dog") each picture gets at least ``min_hold`` seconds.
    """
    cues: list[Cue] = []
    last_seen: dict[str, float] = {}
    for w in words:
        term = lex.term_for(w["word"])
        if not term:
            continue
        t = float(w["start"])
        if term in last_seen and t - last_seen[term] < repeat_after:
            continue
        last_seen[term] = t
        cues.append(Cue(term, term.capitalize(), t, t + hold))
    for a, b in zip(cues, cues[1:]):
        if b.start < a.start + min_hold:
            b.start = a.start + min_hold
            b.end = max(b.end, b.start + min_hold)
        a.end = min(a.end, b.start)
    return cues


def estimate_word_times(text: str, start: float, voiced: float) -> list[dict]:
    """Spread the words of one spoken line over its voiced time (longer words take longer).
    Kokoro gives no word timings, so this estimate is used; it is close enough to time a picture."""
    toks = text.split()
    weights = [len(strip_tags(t)) + 2 for t in toks]
    total = sum(weights) or 1
    out, t = [], start
    for tok, w in zip(toks, weights):
        d = voiced * w / total
        out.append({"word": tok, "start": t, "end": t + d})
        t += d
    return out


def cues_for_scenes(scenes: list[dict], durations: list[float], lex: Lexicon,
                    pause: float = 0.6, **kw) -> list[Cue]:
    """Picture cues for a run of lesson scenes. Uses each scene's tagged line (``_tagged``) if present.
    ``durations`` are the scene lengths including the ``pause`` of silence after each line."""
    words, offset = [], 0.0
    for sc, dur in zip(scenes, durations):
        text = sc.get("_tagged") or sc.get("line", "")
        words += estimate_word_times(text, offset, max(dur - pause, 0.1))
        offset += dur
    return plan_cues(words, lex, **kw)


def prepare_cues(cues: list[Cue], card_dir: Path = CARD_DIR, size=(720, 1280)) -> list[Cue]:
    """Draw the panel for every cue (``size`` = the video frame size). Words that have no vector
    drawing yet are skipped (and reported), never replaced by a made-up blob with the wrong label."""
    ready, made = [], {}
    for cue in cues:
        if not can_draw(cue.term):
            print(f"[vector] no drawing yet for '{cue.term}': skipped")
            continue
        if cue.term not in made:
            made[cue.term] = str(make_panel(cue.term, cue.label, Path(card_dir) / f"{cue.term}.png", size))
        cue.image = made[cue.term]
        ready.append(cue)
    return ready


def active_cue(cues: list[Cue], t: float) -> Optional[Cue]:
    for c in cues:
        if c.start <= t < c.end:
            return c
    return None


@lru_cache(maxsize=16)
def _load_panel(path: str) -> Image.Image:
    return Image.open(path).convert("RGBA")


def apply_cue(frame: Image.Image, cue: Optional[Cue], t: float, fade: float = 0.25) -> Image.Image:
    """Show the vector panel in the UPPER HALF of the frame (quick fade in/out) while the cartoon
    scene and its caption stay visible below. Use inside the frame loop:
    frame = apply_cue(render.draw_scene(sc, t), active_cue(cues, t), t)."""
    if cue is None:
        return frame
    a = max(0.0, min(1.0, (t - cue.start) / fade, (cue.end - t) / fade))
    if a <= 0:
        return frame
    panel = _load_panel(cue.image)
    x, y, pw, ph = panel_box(frame.size)
    if panel.size != (pw, ph):
        panel = panel.resize((pw, ph), Image.LANCZOS)
    mask = panel.getchannel("A")
    if a < 1:
        mask = mask.point(lambda v: int(v * a))
    out = frame.convert("RGB")
    out.paste(panel.convert("RGB"), (x, y), mask)
    return out
