import json
from pathlib import Path

from fastapi.testclient import TestClient

from app import app

ROOT = Path(__file__).resolve().parents[2]
EXPECTED = json.loads((ROOT / "shared" / "expected" / "ledger.json").read_text())
client = TestClient(app)


def test_upload_ledger():
    with open(ROOT / "shared" / "documents" / "ledger.csv", "rb") as f:
        res = client.post("/extract", files={"file": ("ledger.csv", f, "text/csv")},
                          data={"doc_type": "ledger"})
    assert res.status_code == 200
    body = res.json()
    assert body["route"] == EXPECTED["route"]
    assert [ln["amount"]["provenance"]["quote"] for ln in body["lines"]] == \
        [ln["quote"] for ln in EXPECTED["lines"]]
    assert body["total"]["value"] == EXPECTED["total"]["value"]


def test_rejects_unknown_type():
    res = client.post("/extract", files={"file": ("a.exe", b"x")}, data={"doc_type": "ledger"})
    assert res.status_code == 415
