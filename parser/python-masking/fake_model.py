"""A stand-in for an OpenAI-compatible model server, so the sample runs without a key.

It keeps every request it gets, which is how the sample shows what a model would have read.
It answers like a careful model: for each field it finds the labeled line and copies the value
after the label, a mark such as [BRN#1] as it is. Set OPENAI_API_KEY to use a real model.
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# Which line of the document holds each field of this sample.
LABELS = {
    "business_no": "사업자등록번호",
    "account": "입금계좌번호",
    "amount": "계약금액",
}


def _answer_field(name: str, text: str) -> dict:
    label = LABELS.get(name)
    line = next((ln.strip() for ln in text.splitlines() if label and ln.strip().startswith(label)),
                None)
    if line is None:
        return {"value": None, "quote": None, "confidence": 0.0}
    rest = line[len(label):].lstrip(": ").strip()
    amount = rest.replace(",", "").removesuffix("원")
    value: object = int(amount) if amount.isdigit() else rest
    return {"value": value, "quote": line, "confidence": 0.9}


def answer(request: dict) -> dict:
    """The tool call a model would send back for this chat completion request."""
    tool = request["tools"][0]["function"]
    text = "\n".join(str(m.get("content") or "") for m in request["messages"])
    if "binary_score" in tool["parameters"].get("properties", {}):
        arguments = {"binary_score": "yes"}  # the grade call
    else:
        arguments = {name: _answer_field(name, text) for name in tool["parameters"]["properties"]}
    return {
        "id": "chatcmpl-sample",
        "object": "chat.completion",
        "created": 0,
        "model": request.get("model", "fake"),
        "choices": [{
            "index": 0,
            "finish_reason": "tool_calls",
            "message": {"role": "assistant", "content": None, "tool_calls": [{
                "id": "call_1", "type": "function",
                "function": {"name": tool["name"], "arguments": json.dumps(arguments)},
            }]},
        }],
        "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
    }


class FakeModel:
    """Runs on 127.0.0.1 in a thread. `sent` holds the text of every request, in order."""

    def __init__(self) -> None:
        self.sent: list[str] = []
        model = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:  # noqa: N802
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                model.sent.append("\n".join(str(m.get("content") or "")
                                            for m in body["messages"]))
                self._reply(answer(body))

            def do_GET(self) -> None:  # noqa: N802
                self._reply({"object": "list", "data": [{"id": "fake", "object": "model"}]})

            def _reply(self, data: dict) -> None:
                raw = json.dumps(data).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def log_message(self, *args: object) -> None:
                pass

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self._server.server_port}/v1"

    def __enter__(self) -> FakeModel:
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *exc: object) -> None:
        self._server.shutdown()
        self._server.server_close()
