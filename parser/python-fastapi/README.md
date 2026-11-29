# Python: a FastAPI app with qaechi-parser inside

Your own web service accepts an upload and answers with qaechi-parser's evidence JSON.
qaechi-parser runs in the same process; there is no second service to deploy.

## 1. Declare the dependency

```toml
# pyproject.toml
dependencies = [
  "qaechi-parser[parse] @ git+https://github.com/qaechi/qaechi-parser@qaechi-parser-v1.2.7",
  "fastapi>=0.110,<1",
  "uvicorn[standard]>=0.29,<1",
  "python-multipart>=0.0.9",
]
```

## 2. Use it

```python
from fastapi.concurrency import run_in_threadpool
import qaechi.parser as qp

result = await run_in_threadpool(qp.parse, path, doc_type, lines=True)
return result.model_dump(mode="json", by_alias=True)   # camelCase, like the HTTP API
```

Points the sample handles for you: allowed extensions, a size limit, a temporary file
that is always deleted, and running the blocking parse off the event loop.

## 3. Run this sample

```bash
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[test]"
uvicorn app:app --reload
```

```bash
curl -F file=@../../shared/documents/ledger.csv -F doc_type=ledger http://127.0.0.1:8000/extract
pytest
```

## When to use the qaechi-parser service instead

In-process parsing is simplest. Switch to the [service](../../README.md#run-the-qaechi-parser-service)
when documents are large, when many arrive at once (jobs run in the background), or when
other languages need the same parser.
