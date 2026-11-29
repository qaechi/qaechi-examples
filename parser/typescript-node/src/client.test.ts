// Integration test: needs the qaechi-parser service (see the repository README).
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { QaechiParserClient } from "./client.js";

process.env.QAECHI_INTERNAL_TOKEN ??= "dev-local-token";

interface Expected {
  route: string;
  lines: { label: string; value: number; quote: string }[];
  total: { value: number };
}

const expected = JSON.parse(
  await readFile(new URL("../../../shared/expected/ledger.json", import.meta.url), "utf8"),
) as Expected;

test("typed client returns the ledger with evidence", async () => {
  const result = await new QaechiParserClient().extract({ source: "ledger.csv", docType: "ledger", lines: true });
  assert.equal(result.route, expected.route);
  assert.deepEqual(
    result.lines.map((l) => [l.label, l.amount.value, l.amount.provenance?.quote]),
    expected.lines.map((l) => [l.label, l.value, l.quote]),
  );
  assert.equal(result.total?.value, expected.total.value);
});
