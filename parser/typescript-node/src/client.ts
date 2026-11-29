import type { Extraction, FieldSpec, Job, JobRequest } from "./types.js";

export class QaechiError extends Error {
  constructor(message: string, readonly status?: number, readonly body?: unknown) {
    super(message);
    this.name = "QaechiError";
  }
}

export interface QaechiClientOptions {
  baseUrl?: string;
  token?: string;
  requestTimeoutMs?: number;
  pollIntervalMs?: number;
  jobTimeoutMs?: number;
}

export interface ExtractInput {
  source: string;
  docType: string;
  documentId?: string;
  lines?: boolean;
  fields?: FieldSpec[];
}

/** Typed client for the qaechi-parser service: POST /jobs, poll GET /jobs/{id}, GET /results/{id}. */
export class QaechiParserClient {
  private readonly root: string;
  private readonly token: string;
  private readonly requestTimeoutMs: number;
  private readonly pollIntervalMs: number;
  private readonly jobTimeoutMs: number;

  constructor(opts: QaechiClientOptions = {}) {
    this.root = (opts.baseUrl ?? process.env.QAECHI_PARSER_URL ?? "http://127.0.0.1:3100").replace(/\/+$/, "");
    const token = opts.token ?? process.env.QAECHI_INTERNAL_TOKEN;
    if (!token) throw new QaechiError("QAECHI_INTERNAL_TOKEN is not set");
    this.token = token;
    this.requestTimeoutMs = opts.requestTimeoutMs ?? 30_000;
    this.pollIntervalMs = opts.pollIntervalMs ?? 500;
    this.jobTimeoutMs = opts.jobTimeoutMs ?? 10 * 60_000;
  }

  private async call<T>(method: "GET" | "POST", path: string, body?: unknown): Promise<T> {
    const res = await fetch(`${this.root}${path}`, {
      method,
      headers: {
        "X-Internal-Token": this.token,
        ...(body === undefined ? {} : { "Content-Type": "application/json" }),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: AbortSignal.timeout(this.requestTimeoutMs),
    });
    const text = await res.text();
    const data: unknown = text ? JSON.parse(text) : null;
    if (!res.ok) throw new QaechiError(`${method} ${path} -> ${res.status}`, res.status, data);
    return data as T;
  }

  createJob(req: JobRequest): Promise<Job> {
    return this.call<Job>("POST", "/jobs", req);
  }

  getJob(jobId: string): Promise<Job> {
    return this.call<Job>("GET", `/jobs/${encodeURIComponent(jobId)}`);
  }

  getResult(resultId: string): Promise<Extraction> {
    return this.call<Extraction>("GET", `/results/${encodeURIComponent(resultId)}`);
  }

  async waitForJob(jobId: string): Promise<Job> {
    const deadline = Date.now() + this.jobTimeoutMs;
    for (;;) {
      const job = await this.getJob(jobId);
      if (job.status === "succeeded") return job;
      if (job.status === "failed") throw new QaechiError(`job ${jobId} failed: ${job.error}`, undefined, job);
      if (Date.now() > deadline) throw new QaechiError(`job ${jobId} still ${job.status}`);
      await new Promise((r) => setTimeout(r, this.pollIntervalMs));
    }
  }

  async extract({ source, docType, documentId = source, lines = false, fields = [] }: ExtractInput): Promise<Extraction> {
    const job = await this.createJob({ documentId, source, docType, lines, fields });
    const done = await this.waitForJob(job.jobId);
    if (!done.resultId) throw new QaechiError(`job ${job.jobId} finished without a result`);
    return this.getResult(done.resultId);
  }
}
