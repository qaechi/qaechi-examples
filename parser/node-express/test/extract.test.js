// Integration test: needs the qaechi-parser service (see the repository README).
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { createQaechiClient } from "../src/qaechiClient.js";
import { createApp } from "../src/server.js";

process.env.QAECHI_INTERNAL_TOKEN ??= "dev-local-token";
const expected = JSON.parse(await readFile(new URL("../../../shared/expected/ledger.json", import.meta.url)));

test("client returns the ledger with evidence", async () => {
  const result = await createQaechiClient().extract({ source: "ledger.csv", docType: "ledger", lines: true });
  assert.equal(result.route, expected.route);
  assert.deepEqual(result.lines.map((l) => l.amount.provenance.quote), expected.lines.map((l) => l.quote));
  assert.equal(result.total.value, expected.total.value);
});

test("express app proxies /extract", async () => {
  const server = createApp().listen(0, "127.0.0.1");
  await new Promise((r) => server.once("listening", r));
  try {
    const { port } = server.address();
    const res = await fetch(`http://127.0.0.1:${port}/extract`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ source: "ledger.csv", docType: "ledger" }),
    });
    assert.equal(res.status, 200);
    assert.equal((await res.json()).total.value, expected.total.value);
  } finally {
    server.close();
  }
});
