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

# tessdata_best release 4.1.0 (same files as main on 2026-11-07), pinned by checksum.
RELEASE = "https://github.com/tesseract-ocr/tessdata_best/raw/4.1.0"
MODELS = {
    "tam.traineddata": "4b9ce85987f629dd31eaf87443a1646452a43cdf91fcf05e017382ad595dcb9e",
    "eng.traineddata": "8280aed0782fe27257a68ea10fe7ef324ca0f8d85bd2fd145d1c2b560bcb66ba",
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
