# Node.js (JavaScript): an Express app that calls qaechi-parser

qaechi-parser is a Python engine, so a Node.js app uses it as a **service**: run the
qaechi-parser container next to your app and call its HTTP API. This sample has a
dependency-free client (`src/qaechiClient.js`, built on `fetch`) and an Express app.

## 1. Declare the dependency

Your app depends on the **service**, not on an npm package:

```yaml
# docker-compose.yml (next to your app)
services:
  qaechi-parser:
    build: https://github.com/qaechi/qaechi-parser.git#qaechi-parser-v2.15.0
    environment:
      QAECHI_INTERNAL_TOKEN: ${QAECHI_INTERNAL_TOKEN}
      QAECHI_SOURCE_DIR: /data
    volumes: ["./documents:/data:ro"]
    ports: ["127.0.0.1:3100:3100"]
```

```jsonc
// package.json: only your web framework
{ "type": "module", "dependencies": { "express": "^5.1.0" } }
```

Copy `src/qaechiClient.js` into your project. An official client is planned as a
scoped package (`@qaechi/...`).

## 2. Use it

```js
import { createQaechiClient } from "./qaechiClient.js";

const qaechi = createQaechiClient({ baseUrl: process.env.QAECHI_PARSER_URL, token: process.env.QAECHI_INTERNAL_TOKEN });
const result = await qaechi.extract({ source: "ledger.csv", docType: "ledger", lines: true });

for (const line of result.lines) {
  console.log(line.label, line.amount.value, line.amount.provenance.quote);
}
```

`source` is a path relative to the service's `QAECHI_SOURCE_DIR` (or a key in its object
store, with `QAECHI_SOURCE_URL`). The service reads the file itself; you do not upload bytes.

## 3. Run this sample

Start the service first (from the repository root, see the main README), then:

```bash
cp ../../.env.example .env
npm install
npm run parse            # prints the ledger with evidence
npm start                # http://127.0.0.1:8080
curl -X POST localhost:8080/extract -H "Content-Type: application/json" \
     -d '{"source":"ledger.csv","docType":"ledger"}'
npm test
```
