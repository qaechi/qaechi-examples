# TypeScript: a typed client for the qaechi-parser service

The same service call as the Node.js sample, with types for every request and response
(`src/types.ts`) and a small class (`src/client.ts`). Works in any TypeScript back end:
Express, Fastify, NestJS, Next.js route handlers, workers.

## 1. Declare the dependency

Run the qaechi-parser service (the compose snippet in the
[Node.js sample](../node-express/README.md#1-declare-the-dependency)). Your `package.json`
needs nothing qaechi-specific:

```json
{
  "type": "module",
  "devDependencies": { "typescript": "^5.7.0", "@types/node": "^22.10.0" }
}
```

Copy `src/types.ts` and `src/client.ts` into your project. They mirror the service's
JSON (camelCase). When the official client is published under `@qaechi/`, swap the
import and keep your code.

## 2. Use it

```ts
import { QaechiParserClient } from "./client.js";
import type { Extraction } from "./types.js";

const qaechi = new QaechiParserClient({ baseUrl: process.env.QAECHI_PARSER_URL });
const result: Extraction = await qaechi.extract({ source: "ledger.csv", docType: "ledger", lines: true });

result.total?.value;                 // 1225000
result.lines[0]?.amount.provenance;  // { page: 1, quote: "Design work | 1 | 1,200,000", ... }
result.quoteCheck.notInSource;       // quotes the model gave that are not in the file
```

Ask for your own fields (LLM route; the service needs a model):

```ts
await qaechi.extract({
  source: "contract.pdf",
  docType: "contract",
  fields: [{ name: "fee", kind: "integer", description: "monthly fee" }],
});
```

## 3. Run this sample

Start the service first (see the main README), then:

```bash
cp ../../.env.example .env
npm install
npm run parse
npm test
```
