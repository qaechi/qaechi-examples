// npm run parse                 # ledger.csv
// npm run parse -- receipt.txt kv
import { QaechiParserClient } from "./client.js";

const [source = "ledger.csv", docType = "ledger"] = process.argv.slice(2);
const result = await new QaechiParserClient().extract({ source, docType, lines: true });

console.log(`route=${result.route} parser=${result.parser} grade=${result.groundedness}`);
for (const { label, amount } of result.lines) {
  const ev = amount.provenance;
  console.log(`  ${label.padEnd(12)} ${String(amount.value).padStart(10)}  page ${ev?.page ?? "-"}: "${ev?.quote ?? ""}"`);
}
if (result.total) console.log(`  ${"TOTAL".padEnd(12)} ${String(result.total.value).padStart(10)}`);
// A value without evidence is null, never a guess: check before you post it anywhere.
if (result.quoteCheck.notInSource.length) console.warn("  not in source:", result.quoteCheck.notInSource);
