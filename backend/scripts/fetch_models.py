"""
Download the pre-converted translation models (built by the "Build translation
models" GitHub Actions workflow) and unpack them into MT_MODELS_DIR.
Standard library only, so it runs at deploy time without extra packages.

    python scripts/fetch_models.py
"""
import os
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))

from translator.mt import MODELS_DIR, PAIRS  # noqa: E402

URL = os.environ.get(
    "MT_MODELS_URL",
    "https://github.com/ZMMaliwa/xhosa-translate/releases/download/models-v1/mt_models.tar.gz",
)


def main() -> None:
    if all((MODELS_DIR / name / "model.bin").exists() for name in PAIRS.values()):
        print("Translation models already present.")
        return
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Downloading translation models from {URL}")
    with tempfile.NamedTemporaryFile(suffix=".tar.gz") as tmp:
        with urllib.request.urlopen(URL, timeout=300) as resp:
            while chunk := resp.read(1 << 20):
                tmp.write(chunk)
        tmp.flush()
        with tarfile.open(tmp.name) as tar:
            tar.extractall(MODELS_DIR, filter="data")
    missing = [n for n in PAIRS.values() if not (MODELS_DIR / n / "model.bin").exists()]
    if missing:
        sys.exit(f"Download finished but models are missing: {missing}")
    print("Translation models ready.")


if __name__ == "__main__":
    main()
