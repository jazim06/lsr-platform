"""
Downloads the Tesseract Tamil and English models used for OCR (P1-04).

Usage, from backend/:
  python -m app.tools.fetch_tessdata            # into TESSDATA_DIR, default backend/tessdata
  python -m app.tools.fetch_tessdata --to DIR
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

import httpx

# tessdata_fast release 4.1.0, pinned by checksum. Measured 2026-11-23: same Tamil accuracy as
# tessdata_best on the public samples (73/102 Tamil terms; 22/28 vs 23/28 Latin), about 8x faster
# (a 24-page scanned deed: ~7 min with best, under 1 min with fast).
RELEASE = "https://github.com/tesseract-ocr/tessdata_fast/raw/4.1.0"
MODELS = {
    "tam.traineddata": "d02fbec24be4b07e32e80d0ccfc3b6b67a3c5d61c9d0a7c8532677990912c6ec",
    "eng.traineddata": "7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2",
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main(argv=None) -> int:
    from app.core.config import settings
    from app.services.ocr_service import BACKEND_DIR

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--to", type=Path, default=Path(settings.TESSDATA_DIR) if settings.TESSDATA_DIR else BACKEND_DIR / "tessdata")
    dest: Path = ap.parse_args(argv).to
    dest.mkdir(parents=True, exist_ok=True)

    with httpx.Client(timeout=120, follow_redirects=True, headers={"User-Agent": "lsr-platform/fetch-tessdata"}) as client:
        for name, expected in MODELS.items():
            target = dest / name
            if target.is_file() and sha256(target) == expected:
                print(f"have  {target}")
                continue
            resp = client.get(f"{RELEASE}/{name}")
            resp.raise_for_status()
            if hashlib.sha256(resp.content).hexdigest() != expected:
                print(f"FAIL  {name}: checksum mismatch, not saved", file=sys.stderr)
                return 1
            target.write_bytes(resp.content)
            print(f"got   {target} ({len(resp.content) // (1 << 20)} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
