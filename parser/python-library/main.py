"""Parse a document in-process with qaechi-parser and print each value with its evidence.

    python main.py                                  # the shared ledger sample
    python main.py path/to/file.csv --doc-type ledger
"""

from __future__ import annotations

import argparse
from pathlib import Path

import qaechi.parser as qp
from qaechi.parser import Extraction

SAMPLE = Path(__file__).resolve().parents[2] / "shared" / "documents" / "ledger.csv"


def extract(path: Path, doc_type: str) -> Extraction:
    # lines=True asks for line items and a total, which the built-in ledger parser returns.
    return qp.parse(str(path), doc_type, lines=True)


def report(result: Extraction) -> str:
    out = [f"route={result.route} parser={result.parser} grade={result.groundedness}"]
    for line in result.lines:
        ev = line.amount.provenance
        out.append(f"  {line.label:<12} {line.amount.value!s:>10}  "
                   f"page {ev.page if ev else '-'}: \"{ev.quote if ev else ''}\"")
    if result.total is not None:
        out.append(f"  {'TOTAL':<12} {result.total.value!s:>10}")
    if result.quote_check.not_in_source:
        out.append(f"  quotes not found in source: {result.quote_check.not_in_source}")
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file", nargs="?", type=Path, default=SAMPLE)
    ap.add_argument("--doc-type", default="ledger")
    args = ap.parse_args()
    print(f"qaechi-parser {qp.__version__}")
    print(report(extract(args.file, args.doc_type)))


if __name__ == "__main__":
    main()
