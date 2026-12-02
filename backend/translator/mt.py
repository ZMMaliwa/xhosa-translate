"""
Free, offline machine translation with Helsinki-NLP OPUS-MT models.

- Models: Helsinki-NLP/opus-mt-xh-en and Helsinki-NLP/opus-mt-en-xh (open source,
  trained on the OPUS parallel corpus). No API, no key, no per-request cost.
- Runtime: CTranslate2 with int8 quantisation. That's about 4x smaller and faster
  than running the original PyTorch models, so both fit in a 512 MB free server.
- Tokenisation: the models' own SentencePiece files (source.spm / target.spm).

Models are converted by `scripts/download_models.py` (run in GitHub Actions and published
as a release asset), downloaded at deploy time by `scripts/fetch_models.py` into
MT_MODELS_DIR (default: backend/mt_models/<pair>/), and loaded lazily on first use.
"""
from __future__ import annotations

import os
import re
import threading
from dataclasses import dataclass
from pathlib import Path

MODELS_DIR = Path(os.environ.get("MT_MODELS_DIR", Path(__file__).resolve().parent.parent / "mt_models"))
PAIRS = {"xh-en": "opus-mt-xh-en", "en-xh": "opus-mt-en-xh"}

# Split on sentence-ending punctuation or newlines so long inputs stay inside the
# model's token limit and each sentence gets the model's full attention.
_sentence_re = re.compile(r"(?<=[.!?])\s+|\n+")


@dataclass
class _Model:
    translator: object
    sp_source: object
    sp_target: object


_models: dict[str, _Model] = {}
_lock = threading.Lock()


def model_path(direction: str) -> Path:
    return MODELS_DIR / PAIRS[direction]


def is_available(direction: str | None = None) -> bool:
    directions = [direction] if direction else list(PAIRS)
    try:
        import ctranslate2  # noqa: F401
        import sentencepiece  # noqa: F401
    except ImportError:
        return False
    return all((model_path(d) / "model.bin").exists() for d in directions)


def _load(direction: str) -> _Model:
    with _lock:
        if direction not in _models:
            import ctranslate2
            import sentencepiece as spm

            path = model_path(direction)
            _models[direction] = _Model(
                translator=ctranslate2.Translator(
                    str(path), device="cpu", compute_type="int8", inter_threads=1, intra_threads=2
                ),
                sp_source=spm.SentencePieceProcessor(model_file=str(path / "source.spm")),
                sp_target=spm.SentencePieceProcessor(model_file=str(path / "target.spm")),
            )
        return _models[direction]


def split_sentences(text: str) -> list[str]:
    return [s.strip() for s in _sentence_re.split(text) if s and s.strip()]


def translate(text: str, direction: str) -> str:
    """Translate text sentence by sentence. Raises RuntimeError if models are missing."""
    if not is_available(direction):
        raise RuntimeError(f"Translation model for {direction} is not installed")
    m = _load(direction)
    sentences = split_sentences(text)
    if not sentences:
        return ""
    # Marian models expect SentencePiece pieces followed by the end-of-sentence token.
    batch = [m.sp_source.encode(s, out_type=str)[:400] + ["</s>"] for s in sentences]
    results = m.translator.translate_batch(batch, beam_size=2, max_decoding_length=256)
    out = []
    for r in results:
        tokens = [t for t in r.hypotheses[0] if t not in ("</s>", "<pad>")]
        out.append(m.sp_target.decode(tokens))
    return " ".join(out)
