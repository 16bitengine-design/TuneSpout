# Vector pictures rule

Anything real-world named in a lesson (duck, ducklings, frog, dog, cat, kitten, tree, apple, house ...)
is shown as a clean **vector drawing** made by code, never a photo. Real photos looked uneven and
spoiled the videos, so the photo pipeline was removed (December 2026).

## How it works (`src/word_cues.py`)
1. `Lexicon.find_terms(script)` finds the words (plurals and baby animals included).
2. `plan_cues()` shows each picture the moment its word is said (word times are estimated from the line).
3. `prepare_cues()` draws one panel per word from the recipes in `src/characters/` (animals.py, library.py, items.py).
   A word with no recipe yet is **skipped** (a warning is printed), never replaced by a made-up blob with the wrong label.
4. `apply_cue()` fades the panel into the upper half of the frame; the cartoon scene and caption stay visible below.

## Add a new picture
Add a recipe to `LIBRARY` in `src/characters/library.py` (or `ANIMAL_RECIPES` in `animals.py`) and make sure
the word is listed in `config/real_world_terms.json`. Nothing is downloaded: no keys, licences or credits.
Words that also mean something else are only matched when tagged in the script, e.g. `[[orange]]`.
