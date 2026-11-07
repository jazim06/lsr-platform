"""
Downloads the public sample images listed in eval/samples.tsv into a folder OUTSIDE the repo.

Usage, from backend/:
  python -m eval.fetch_samples --to ../../eval-data/public-samples
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import httpx

MANIFEST = Path(__file__).resolve().parent / "samples.tsv"
REPO_ROOT = Path(__file__).resolve().parents[2]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--to", type=Path, required=True, help="destination folder, outside the repo")
    opts = ap.parse_args(argv)
    dest = opts.to.resolve()
    if dest == REPO_ROOT or REPO_ROOT in dest.parents:
        raise SystemExit(f"Refusing to download into the repo ({dest}). Use a folder outside {REPO_ROOT}.")
    dest.mkdir(parents=True, exist_ok=True)

    with MANIFEST.open(encoding="utf-8") as fh, httpx.Client(timeout=30, follow_redirects=True,
                                                             headers={"User-Agent": "lsr-eval/0.1"}) as client:
        for row in csv.DictReader(fh, delimiter="\t"):
            target = dest / row["file"]
            if target.exists():
                print(f"have  {row['file']}")
                continue
            resp = client.get(row["source_url"])
            if resp.status_code != 200 or not resp.headers.get("content-type", "").startswith("image/"):
                print(f"FAIL  {row['file']}: HTTP {resp.status_code} {resp.headers.get('content-type')}", file=sys.stderr)
                continue
            target.write_bytes(resp.content)
            print(f"got   {row['file']} ({len(resp.content) // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
