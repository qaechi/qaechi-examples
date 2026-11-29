import json
from pathlib import Path

from main import SAMPLE, extract

EXPECTED = json.loads(
    (Path(__file__).resolve().parents[2] / "shared" / "expected" / "ledger.json").read_text())


def test_ledger_matches_expected():
    result = extract(SAMPLE, "ledger")

    assert result.route == EXPECTED["route"]
    got = [(ln.label, ln.amount.value, ln.amount.provenance.quote) for ln in result.lines]
    want = [(ln["label"], ln["value"], ln["quote"]) for ln in EXPECTED["lines"]]
    assert got == want
    assert result.total.value == EXPECTED["total"]["value"]
