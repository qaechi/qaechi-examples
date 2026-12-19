# Python: keep ID numbers away from the model

Extract fields from a contract with a model, while the model reads `[BRN#1]` instead of the
business registration number. qaechi-parser puts the numbers back in the result and checks each
quote against the page as usual. Needs qaechi-parser 2.16.0 or later.

[한국어](README.ko.md)

## 1. Declare the dependency

```toml
# pyproject.toml
[project]
dependencies = [
  "qaechi-parser[llm,security]>=2.16,<3",
]
```

`llm` calls the model. `security` installs [qaechi-security](https://pypi.org/project/qaechi-security/),
which finds the numbers. With masking on and `security` missing, the job fails before anything is
sent.

## 2. Turn it on

```bash
export QAECHI_MASK_FOR_MODEL=external   # models outside your network
```

| Value | What is covered |
|---|---|
| `off` (default) | Nothing. `qaechi-parser doctor` warns when the model is external |
| `external` | Calls to a public address. A model on localhost, a private IP address or a bare host name such as `ollama` reads the text as it is |
| `always` | Every call, local models too |

Covered by default: resident, foreigner, business and corporate registration numbers, card,
account, passport and driver's license numbers, and keys or tokens. Add `phone` and `email` with
`QAECHI_MASK_KINDS`. Names and addresses are not covered.

A field that asks for the number itself must be `text`. The model answers it with the mark, and
the mark becomes the number again:

```python
import qaechi.parser as qp

result = qp.parse("contract.txt", "contract", fields=[
    {"name": "business_no", "kind": "text", "description": "the supplier's business registration number"},
    {"name": "amount", "kind": "integer", "description": "the contract amount in won"},
])
result.fields["business_no"].value   # "123-45-67891"
result.notes                         # ["masked for the model: 1 rrn, 1 brn, 1 account ..."]
```

When the model changes a mark or makes one up, that value is `null` with a note. The result, the
cache and the database hold the real numbers unless you cover them as in step 4.

## 3. Run this sample

No key is needed. Without `OPENAI_API_KEY`, `main.py` starts a stand-in model on 127.0.0.1
([fake_model.py](fake_model.py)) and prints the document as that model read it. The stand-in runs
on this machine, so the sample uses `always`; `external` would leave it alone.

```bash
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[test]"
python main.py
pytest
```

Expected output:

```text
qaechi-parser 2.16.0
--- the document as the model read it ---
[doc: contract | p.1]
공급계약서

대금은 [ACCOUNT#1] 로 보낸다.
사업자등록번호: [BRN#1]
대표자 주민등록번호: [RRN#1]
입금계좌번호: [ACCOUNT#1]
담당자 연락처 02-555-0177
계약금액 132,000,000원
--- result ---
route=llm grade=yes
  business_no  123-45-67891     "사업자등록번호: 123-45-67891"
  account      110-123-456789   "입금계좌번호: 110-123-456789"
  amount       132000000        "계약금액 132,000,000원"
  note: masked for the model: 1 rrn, 1 brn, 1 account (QAECHI_MASK_FOR_MODEL=always); the numbers were put back afterwards
  security: {'hiddenTextPages': [], 'instructionPages': [], 'maskedForModel': {'rrn': 1, 'brn': 1, 'account': 1}, 'maskedInOutput': {}}
```

The account number in the first line has no label, and it is covered too: qaechi-parser reads the
whole document once before it sends anything. Every number in [contract.txt](contract.txt) is made up.

With a real model, set `OPENAI_API_KEY` (and `OPENAI_BASE_URL` for a server other than OpenAI); the
sample then uses `external`. See
[Choosing an LLM](https://qaechi.github.io/qaechi-parser/latest/models/).

LangSmith tracing, when you turn it on, records the whole pipeline state, real numbers included.

## 4. Leave them out of the stored result

`QAECHI_MASK_OUTPUT` covers the numbers in quotes before the result is cached and stored. The quote
check has already run on the full quote, so `quoteCheck` and the grade mean the same. Values stay,
since your code asked for them; mark a field `"sensitive": true` to cover its value as well.

```bash
python main.py --mask-output     # sets QAECHI_MASK_OUTPUT=default
```

```text
  business_no  123-45-67891     "사업자등록번호: 123-45-*****" (masked)
  account      110-123-456789   "입금계좌번호: 110-***-******" (masked)
  amount       132000000        "계약금액 132,000,000원"
  ...
  note: masked in the stored result: 1 brn, 1 account; the quote check ran before
```

[test_main.py](test_main.py) also shows a `sensitive` field: its value is stored as `110-***-******`.
Results stored before you turn this on keep their numbers.
