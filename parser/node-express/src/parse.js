// Parse one document through the service and print values with their evidence.
//   npm run parse                       # ledger.csv
//   npm run parse -- receipt.txt kv
import { createQaechiClient } from "./qaechiClient.js";

const [source = "ledger.csv", docType = "ledger"] = process.argv.slice(2);
const qaechi = createQaechiClient();
const result = await qaechi.extract({ source, docType, lines: true });

console.log(`route=${result.route} parser=${result.parser} grade=${result.groundedness}`);
for (const line of result.lines) {
  const ev = line.amount.provenance;
  console.log(`  ${line.label.padEnd(12)} ${String(line.amount.value).padStart(10)}  page ${ev?.page}: "${ev?.quote}"`);
}
if (result.total) console.log(`  ${"TOTAL".padEnd(12)} ${String(result.total.value).padStart(10)}`);
if (result.quoteCheck.notInSource.length) console.log("  not in source:", result.quoteCheck.notInSource);
