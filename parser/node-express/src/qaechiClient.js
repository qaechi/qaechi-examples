// A small client for the qaechi-parser HTTP service. No dependencies: Node 20+ has fetch.
//
//   const qaechi = createQaechiClient({ baseUrl, token });
//   const result = await qaechi.extract({ source: "ledger.csv", docType: "ledger", lines: true });
//
// The service runs each document as a background job: POST /jobs, poll GET /jobs/{id},
// then GET /results/{resultId}. `extract` does all three.

export class QaechiError extends Error {
  constructor(message, { status, body } = {}) {
    super(message);
    this.name = "QaechiError";
    this.status = status;
    this.body = body;
  }
}

export function createQaechiClient({
  baseUrl = process.env.QAECHI_PARSER_URL ?? "http://127.0.0.1:3100",
  token = process.env.QAECHI_INTERNAL_TOKEN,
  requestTimeoutMs = 30_000,
  pollIntervalMs = 500,
  jobTimeoutMs = 10 * 60_000,
} = {}) {
  if (!token) throw new QaechiError("QAECHI_INTERNAL_TOKEN is not set");
  const root = baseUrl.replace(/\/+$/, "");

  async function call(method, path, body) {
    const res = await fetch(`${root}${path}`, {
      method,
      headers: { "X-Internal-Token": token, ...(body ? { "Content-Type": "application/json" } : {}) },
      body: body ? JSON.stringify(body) : undefined,
      signal: AbortSignal.timeout(requestTimeoutMs),
    });
    const text = await res.text();
    const data = text ? JSON.parse(text) : null;
    if (!res.ok) throw new QaechiError(`${method} ${path} -> ${res.status}`, { status: res.status, body: data });
    return data;
  }

  return {
    health: () => fetch(`${root}/health`, { signal: AbortSignal.timeout(requestTimeoutMs) }).then((r) => r.json()),
    parsers: () => call("GET", "/parsers"),
    createJob: (request) => call("POST", "/jobs", request),
    getJob: (jobId) => call("GET", `/jobs/${encodeURIComponent(jobId)}`),
    getResult: (resultId) => call("GET", `/results/${encodeURIComponent(resultId)}`),

    async waitForJob(jobId) {
      const deadline = Date.now() + jobTimeoutMs;
      for (;;) {
        const job = await this.getJob(jobId);
        if (job.status === "succeeded") return job;
        if (job.status === "failed") throw new QaechiError(`job ${jobId} failed: ${job.error}`, { body: job });
        if (Date.now() > deadline) throw new QaechiError(`job ${jobId} still ${job.status} after ${jobTimeoutMs} ms`);
        await new Promise((r) => setTimeout(r, pollIntervalMs));
      }
    },

    // source: a path relative to the service's QAECHI_SOURCE_DIR (or a key in its object store).
    async extract({ source, docType, documentId = source, lines = false, fields = [] }) {
      const job = await this.createJob({ documentId, source, docType, lines, fields });
      const done = await this.waitForJob(job.jobId);
      return this.getResult(done.resultId);
    },
  };
}
