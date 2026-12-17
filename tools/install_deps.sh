#!/usr/bin/env bash
# Installs the Python packages the video pipeline needs. Used by every workflow that runs Kokoro,
# so the fix lives in one place.
#
# Why this exists: Kokoro's text front end (misaki) loads a spaCy model, and spaCy then auto-loads
# the spacy-curated-transformers plugin. That plugin imports curated-transformers, which runs
# @torch.jit.script at import time and crashed CI ("module 'torch.jit' has no attribute 'script'").
# Kokoro only uses the small CPU spaCy model, never the transformer pipeline, so we pin a known
# good CPU torch and remove the unused plugin.
set -euo pipefail

TORCH_VERSION="${TORCH_VERSION:-2.5.1}"

# CPU-only torch keeps the download small
pip install "torch==${TORCH_VERSION}" --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt

# Unused plugin that breaks spaCy startup (see above). `|| true`: fine if it is not installed.
pip uninstall -y spacy-curated-transformers curated-transformers || true

# Fetch the small English model now, so a failure shows up here and not mid-video.
python -m spacy download en_core_web_sm

# Fail fast with a clear message if the environment is still broken.
python - <<'PY'
import torch
assert hasattr(torch.jit, "script"), f"torch {torch.__version__} has no torch.jit.script"
import spacy
spacy.load("en_core_web_sm")
print("Dependencies OK: torch", torch.__version__, "| spaCy", spacy.__version__)
PY
