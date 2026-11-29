"""Your own web app with qaechi-parser embedded.

    uvicorn app:app --reload
    curl -F file=@../../shared/documents/ledger.csv -F doc_type=ledger http://127.0.0.1:8000/extract

The upload is parsed in-process, so this app needs no separate qaechi-parser service.
Run parsing in a worker (or use the qaechi-parser HTTP service) when files are large or many.
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

import qaechi.parser as qp
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool

MAX_BYTES = 20 * 1024 * 1024
ALLOWED = {".pdf", ".pptx", ".xlsx", ".xlsm", ".csv", ".txt", ".md"}

app = FastAPI(title="qaechi-parser FastAPI sample")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "qaechiParser": qp.__version__}


@app.post("/extract")
async def extract(file: UploadFile = File(...), doc_type: str = Form(...),
                  lines: bool = Form(True)) -> dict[str, Any]:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED:
        raise HTTPException(415, f"unsupported file type: {suffix or 'none'}")
    data = await file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "file too large")

    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / f"upload{suffix}"
        path.write_bytes(data)
        # parse() is blocking; keep the event loop free.
        result = await run_in_threadpool(qp.parse, str(path), doc_type, lines=lines)

    # by_alias=True gives the same camelCase JSON as the qaechi-parser HTTP API.
    return result.model_dump(mode="json", by_alias=True)
