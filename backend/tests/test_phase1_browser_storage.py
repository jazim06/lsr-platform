"""R-26: client data is never written to browser storage (it stayed on shared office computers)."""
import re
from pathlib import Path

import pytest

FRONTEND_SRC = Path(__file__).resolve().parents[2] / "frontend" / "src"
# Only UI preferences may be stored in the browser; they contain no client data.
ALLOWED = {"app/settings/preferences/page.tsx", "lib/sidebar-state.ts"}
WRITE = re.compile(r"\b(localStorage|sessionStorage)\.setItem\(|indexedDB\.open\(")


@pytest.mark.skipif(not FRONTEND_SRC.exists(), reason="frontend sources not present")
def test_no_client_data_written_to_browser_storage():
    hits = []
    for path in list(FRONTEND_SRC.rglob("*.ts")) + list(FRONTEND_SRC.rglob("*.tsx")):
        rel = path.relative_to(FRONTEND_SRC).as_posix()
        if rel in ALLOWED:
            continue
        for no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if WRITE.search(line):
                hits.append(f"{rel}:{no}: {line.strip()[:100]}")
    assert hits == []


@pytest.mark.skipif(not FRONTEND_SRC.exists(), reason="frontend sources not present")
def test_old_stored_client_data_is_purged_on_load():
    ctx = (FRONTEND_SRC / "context" / "case-context.tsx").read_text(encoding="utf-8")
    for key in ("lsr_cases", "lsr_documents", "lsr_findings", "lsr_queries", "lsr_reports"):
        assert f'"{key}"' in ctx.split("LEGACY_CLIENT_DATA_KEYS", 1)[1].split("\n", 1)[0], key
    assert "purgeStoredClientData()" in ctx
