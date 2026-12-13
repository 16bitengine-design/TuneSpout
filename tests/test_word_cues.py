"""Offline tests for the vector picture cues, the natural voice and the title-keyword rule."""
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import metadata  # noqa: E402
import tts  # noqa: E402
import word_cues as wc  # noqa: E402


@pytest.fixture(scope="module")
def lex():
    return wc.Lexicon.load()


def test_finds_plurals_and_babies(lex):
    text = "Five ducks and three ducklings met a frog and two mice near the leaves."
    assert lex.find_terms(text) == ["duck", "duckling", "frog", "mouse", "leaf"]


def test_ambiguous_words_need_a_tag(lex):
    assert lex.find_terms("The sky is orange.") == []
    assert lex.find_terms("I eat an [[orange]] today") == ["orange"]
    assert wc.strip_tags("an [[orange]]") == "an orange"


def test_banned_words_never_in_lexicon(lex):
    assert "pig" not in lex.entries
    assert wc.is_banned("a piglet") and wc.is_banned("pigs") and not wc.is_banned("duck")


def test_cue_planning(lex):
    words = [{"word": "duck", "start": 1.0}, {"word": "frog", "start": 1.3},
             {"word": "dog", "start": 1.5}, {"word": "duck", "start": 5.0},
             {"word": "ducks", "start": 40.0}, {"word": "the", "start": 41.0}]
    cues = wc.plan_cues(words, lex, hold=2.5, min_hold=1.2, repeat_after=20)
    assert [c.term for c in cues] == ["duck", "frog", "dog", "duck"]
    assert all(a.end <= b.start + 1e-9 for a, b in zip(cues, cues[1:]))


def test_panels_are_vector_drawn_in_upper_half(lex, tmp_path):
    cues = [wc.Cue("duck", "Duck", 1.0, 3.0), wc.Cue("frog", "Frog", 3.0, 5.0),
            wc.Cue("elephant", "Elephant", 5.0, 7.0)]  # no recipe yet: skipped, never a wrong blob
    size = (360, 640)
    ready = wc.prepare_cues(cues, tmp_path, size)
    assert [c.term for c in ready] == ["duck", "frog"]
    x, y, pw, ph = wc.panel_box(size)
    assert y + ph < size[1] * 0.5
    assert Image.open(ready[0].image).size == (pw, ph)
    red = (255, 0, 0)
    frame = Image.new("RGB", size, red)
    assert wc.apply_cue(frame, None, 0.5) is frame
    shown = wc.apply_cue(frame, ready[0], 2.0)
    assert shown.getpixel((size[0] // 2, y + ph // 2)) != red
    assert shown.getpixel((size[0] // 2, int(size[1] * 0.75))) == red
    assert wc.active_cue(ready, 1.5) is ready[0] and wc.active_cue(ready, 0.5) is None


def test_scene_cues(lex):
    scenes = [{"line": "One little duck swims.", "_tagged": "One little duck swims."},
              {"line": "An orange for the frog.", "_tagged": "An [[orange]] for the frog."}]
    cues = wc.cues_for_scenes(scenes, [3.0, 3.0], lex)
    assert [c.term for c in cues] == ["duck", "orange", "frog"]


def test_pitch_is_capped_and_resampled_cleanly():
    t = np.linspace(0, 1, tts.SR, endpoint=False)
    tone = np.sin(2 * np.pi * 220 * t).astype(np.float32)
    out = tts._pitch_up(tone, 1.10)
    assert abs(len(out) - len(tone) / 1.10) < 5
    assert tts.MAX_PITCH <= 1.20  # above this speech turns mechanical
    quiet = tts.speak("hello there", pitch=1.5, fake=True)  # fake mode: just must not fail on big pitch
    assert quiet.dtype == np.float32
    from characters.cast import CAST_ANIMALS, CAST_KIDS
    for who in list(CAST_KIDS) + list(CAST_ANIMALS.values()):
        assert who["voice"][2] <= tts.MAX_PITCH
        if who["name"] != "Jomo":  # only the youngest boy voice goes above 1.10
            assert who["voice"][2] <= 1.10


def test_title_keywords_open_description_and_are_first_hashtags():
    lesson = {"title": "Baby Animals Names | Song for Kids", "topic": "babyanimals", "description": "Sing along.",
              "scenes": [{"kids": [{"name": "Amina"}]}], "tags": []}
    assert metadata.title_keywords(lesson["title"]) == ["Baby", "Animals", "Names"]
    yt = metadata.youtube(lesson)
    assert yt["description"].startswith("Baby Animals Names:")
    tag_line = [ln for ln in yt["description"].split("\n") if ln.startswith("#")][0]
    assert tag_line.split()[:3] == ["#baby", "#animals", "#names"]
    assert metadata.tiktok(lesson)["caption"].split("\n\n")[-1].split()[:3] == ["#baby", "#animals", "#names"]


def test_numbers_and_filler_are_not_keywords():
    assert metadata.title_keywords("Counting Ducks 1 to 5 (Part 2 of 3)") == ["Counting", "Ducks"]
    assert metadata.title_keywords("Let's Learn the Plurals: One and Many") == ["Learn", "Plurals"]
