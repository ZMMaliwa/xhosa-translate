"""
Download the free OPUS-MT isiXhosa models from Hugging Face and convert them to
CTranslate2 (int8). Runs once at build time; the result is ~80 MB per direction.

    python scripts/download_models.py

Needs the build-only packages in requirements-build.txt (transformers + CPU torch).
They are used for conversion only; the running app needs just ctranslate2 and
sentencepiece.
"""
import shutil
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))

from translator.mt import MODELS_DIR, PAIRS  # noqa: E402


def main() -> None:
    from ctranslate2.converters import TransformersConverter
    from huggingface_hub import snapshot_download

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    for direction, name in PAIRS.items():
        out = MODELS_DIR / name
        if (out / "model.bin").exists():
            print(f"{name}: already converted")
            continue
        repo = f"Helsinki-NLP/{name}"
        print(f"{name}: downloading {repo}")
        src = Path(snapshot_download(repo, allow_patterns=["*.json", "*.spm", "*.bin", "*.safetensors", "*.txt"]))
        print(f"{name}: converting to CTranslate2 int8")
        if out.exists():
            shutil.rmtree(out)
        TransformersConverter(str(src)).convert(str(out), quantization="int8")
        for spm in ("source.spm", "target.spm"):
            shutil.copy(src / spm, out / spm)
        size = sum(f.stat().st_size for f in out.iterdir()) / 1e6
        print(f"{name}: done ({size:.0f} MB) -> {out}")


if __name__ == "__main__":
    main()
