// Types for the qaechi-parser HTTP API (camelCase JSON). Mirrors qaechi/parser/schemas.py.
// When an official client is published (generated from openapi.json), import its types instead.

export type FieldKind = "text" | "integer" | "number" | "date";
export type Route = "parser" | "llm" | "stub";
export type Groundedness = "yes" | "no" | "unknown";
export type JobStatus = "queued" | "running" | "succeeded" | "failed";
export type Value = string | number | null;

export interface FieldSpec {
  name: string;
  kind?: FieldKind;
  description?: string;
}

export interface JobRequest {
  documentId: string;
  /** Path relative to the service's QAECHI_SOURCE_DIR, or a key in its object store. */
  source: string;
  docType: string;
  fields?: FieldSpec[];
  lines?: boolean;
  period?: string | null;
  sourceKind?: string | null;
  requestedBy?: string | null;
}

export interface Job {
  jobId: string;
  status: JobStatus;
  documentId: string;
  docType: string;
  createdAt: string;
  finishedAt: string | null;
  error: string | null;
  resultId: string | null;
}

export interface Provenance {
  documentId: string;
  chunkId: number | null;
  page: number | null;
  quote: string;
}

export interface FieldValue {
  value: Value;
  confidence: number;
  provenance: Provenance | null;
}

export interface LineItem {
  label: string;
  amount: FieldValue;
}

export interface Extraction {
  id: string;
  jobId: string | null;
  documentId: string;
  docType: string;
  route: Route;
  parser: string | null;
  parserVersion: string | null;
  fields: Record<string, FieldValue>;
  lines: LineItem[];
  total: FieldValue | null;
  groundedness: Groundedness;
  quoteCheck: { checked: number; notInSource: string[] };
  stub: boolean;
  notes: string[];
  payload: Record<string, unknown>;
  createdAt: string;
}
