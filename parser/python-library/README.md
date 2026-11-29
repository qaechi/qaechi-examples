# Python: qaechi-parser as a library

Call qaechi-parser **inside your Python process**. No server, no token.
Best for scripts, notebooks, batch jobs and Python back ends.

## 1. Declare the dependency

```toml
# pyproject.toml
[project]
dependencies = [
  "qaechi-parser[parse] @ git+https://github.com/qaechi/qaechi-parser@qaechi-parser-v1.2.7",
]
```

Other tools:

```bash
pip install "qaechi-parser[parse] @ git+https://github.com/qaechi/qaechi-parser@qaechi-parser-v1.2.7"
poetry add "git+https://github.com/qaechi/qaechi-parser.git#qaechi-parser-v1.2.7" -E parse
uv add "qaechi-parser[parse] @ git+https://github.com/qaechi/qaechi-parser@qaechi-parser-v1.2.7"
```

Extras: `parse` (PDF, PPTX, XLSX loaders), `llm` (LLM route), `all` (both).
Always pin a release tag; `main` can change.

## 2. Use it

```python
import qaechi.parser as qp

result = qp.parse("ledger.csv", "ledger", lines=True)

for line in result.lines:
    print(line.label, line.amount.value, line.amount.provenance.quote)

result.route                      # "parser" | "llm" | "stub"
result.quote_check.not_in_source  # quotes the LLM gave that are not in the file
result.model_dump(by_alias=True)  # camelCase JSON, same as the HTTP API
```

Ask for your own fields (LLM route, needs a model; see
[Choosing an LLM](https://qaechi.github.io/qaechi-parser/latest/models/)):

```python
qp.parse("contract.pdf", "contract", fields=[
    {"name": "party", "kind": "text", "description": "the counterparty name"},
    {"name": "fee", "kind": "integer", "description": "monthly fee"},
])
```

## 3. Run this sample

```bash
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[test]"
python main.py
pytest
```

Expected output:

```text
route=parser parser=ledger grade=yes
  Design work     1200000  page 1: "Design work | 1 | 1,200,000"
  Hosting           30000  page 1: "Hosting | 12 | 30000"
  Refund            -5000  page 1: "Refund | 1 | (5000)"
  TOTAL           1225000
```
