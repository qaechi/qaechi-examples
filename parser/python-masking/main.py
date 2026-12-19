"""Extract fields from a contract while the model never reads its ID numbers.

    python main.py                       # the sample contract, with a stand-in model
    python main.py --mask-output         # also cover the numbers in the stored result
    python main.py path/to/contract.txt  # your own file

Without OPENAI_API_KEY the sample starts a stand-in model on 127.0.0.1 (fake_model.py) and prints
what it was sent. With a key it calls that model, and masking defaults to `external`.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import qaechi.parser as qp
from qaechi.parser import Extraction

from fake_model import FakeModel

SAMPLE = Path(__file__).resolve().parent / "contract.txt"

FIELDS = [
    {"name": "business_no", "kind": "text", "description": "the supplier's business registration number"},
    {"name": "account", "kind": "text", "description": "the bank account the payment goes to"},
    {"name": "amount", "kind": "integer", "description": "the contract amount in won"},
]


def extract(path: Path, fields: list[dict] = FIELDS) -> Extraction:
    # A field that asks for the number itself must be `text`: the model answers it with a mark
    # such as [BRN#1], and qaechi-parser puts the number back.
    return qp.parse(str(path), "contract", fields=fields)


def report(result: Extraction) -> str:
    out = [f"route={result.route} grade={result.groundedness}"]
    for name, field in result.fields.items():
        quote = field.provenance.quote if field.provenance else ""
        masked = " (masked)" if field.provenance and field.provenance.masked else ""
        out.append(f"  {name:<12} {field.value!s:<16} \"{quote}\"{masked}")
    out += [f"  note: {n}" for n in result.notes]
    if result.security:
        out.append(f"  security: {result.security.model_dump(by_alias=True)}")
    return "\n".join(out)


def document_part(prompt: str) -> str:
    """The document inside a prompt, without the instructions around it."""
    return prompt.split("<document>")[-1].split("</document>")[0].strip()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file", nargs="?", type=Path, default=SAMPLE)
    ap.add_argument("--mask-output", action="store_true",
                    help="cover ID numbers in the stored quotes (QAECHI_MASK_OUTPUT=default)")
    args = ap.parse_args()
    print(f"qaechi-parser {qp.__version__}")
    if args.mask_output:
        os.environ["QAECHI_MASK_OUTPUT"] = "default"

    if os.environ.get("OPENAI_API_KEY"):
        os.environ.setdefault("QAECHI_MASK_FOR_MODEL", "external")
        print(report(extract(args.file)))
        return

    # The stand-in runs on this machine, and `external` leaves local servers alone, so the
    # sample asks for `always` to show the masking.
    os.environ.setdefault("QAECHI_MASK_FOR_MODEL", "always")
    with FakeModel() as model:
        os.environ["OPENAI_API_KEY"] = "sample"
        os.environ["OPENAI_BASE_URL"] = model.url
        result = extract(args.file)
    print("--- the document as the model read it ---")
    print(document_part(model.sent[0]) if model.sent else "(no call)")
    print("--- result ---")
    print(report(result))


if __name__ == "__main__":
    main()
