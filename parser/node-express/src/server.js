// Your own Express app in front of the qaechi-parser service.
//
//   npm start
//   curl -X POST localhost:8080/extract -H "Content-Type: application/json" \
//        -d '{"source":"ledger.csv","docType":"ledger","lines":true}'
import express from "express";
import { createQaechiClient, QaechiError } from "./qaechiClient.js";

export function createApp(qaechi = createQaechiClient()) {
  const app = express();
  app.use(express.json({ limit: "100kb" }));

  app.get("/health", async (_req, res) => {
    res.json({ status: "ok", qaechiParser: await qaechi.health() });
  });

  app.post("/extract", async (req, res) => {
    const { source, docType, lines = true, fields = [] } = req.body ?? {};
    if (typeof source !== "string" || typeof docType !== "string") {
      return res.status(400).json({ error: "source and docType are required strings" });
    }
    try {
      const result = await qaechi.extract({ source, docType, lines, fields });
      res.json(result);
    } catch (err) {
      const status = err instanceof QaechiError && err.status ? err.status : 502;
      res.status(status).json({ error: err.message, detail: err.body ?? null });
    }
  });

  return app;
}

if (import.meta.url === `file://${process.argv[1]}` || process.argv[1]?.endsWith("server.js")) {
  const port = Number(process.env.PORT ?? 8080);
  createApp().listen(port, "127.0.0.1", () => console.log(`listening on http://127.0.0.1:${port}`));
}
