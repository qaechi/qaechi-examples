"""Invoices that request their parse job in the same transaction as their own row.

    python invoices.py init
    python invoices.py upload INV-2026-001 invoices/inv-2026-001.pdf
    python invoices.py show <invoice id>

The request is one INSERT into qaechi_outbox: it commits with the invoice or rolls back with it.
A CDC relay later carries committed requests to the parser workers; nothing here talks to Kafka
or to the parser. DATABASE_URL defaults to the PostgreSQL of outbox/docker-compose.yml.
"""

from __future__ import annotations

import json
import os
import sys
import uuid

import psycopg
from psycopg.rows import dict_row
from qaechi.contracts import FieldSpec, JobRequest, ResultEvent
from qaechi.outbox import add_parse_request, create_table, owns

DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://qaechi:outbox-local@127.0.0.1:5433/invoices")
# Each service its own prefix: its result consumer keeps only events for these job IDs.
JOB_ID_PREFIX = "qo-invoices-"


def init(conn: psycopg.Connection) -> None:
    """Create the tables. In a real service, put these in your migrations (qaechi.outbox.ddl())."""
    with conn.transaction():
        conn.execute("""
            CREATE TABLE IF NOT EXISTS invoices (
              id           varchar(64)  PRIMARY KEY,
              invoice_no   varchar(64)  NOT NULL UNIQUE,
              storage_path varchar(500) NOT NULL,
              parse_job_id varchar(80),
              status       varchar(20)  NOT NULL,
              result_id    varchar(200),
              created_at   timestamptz  NOT NULL DEFAULT now()
            )""")
        create_table(conn)


def upload(conn: psycopg.Connection, invoice_no: str, storage_path: str) -> dict:
    """Save the invoice and request its parse job: both commit, or neither does."""
    invoice_id = f"inv-{uuid.uuid4()}"
    with conn.transaction():
        # A duplicate invoice number fails here, and no request is written.
        conn.execute(
            "INSERT INTO invoices (id, invoice_no, storage_path, status) VALUES (%s, %s, %s, 'requested')",
            (invoice_id, invoice_no, storage_path))
        job_id = add_parse_request(conn, JobRequest(
            document_id=invoice_id, source=storage_path, doc_type="invoice",
            fields=[FieldSpec(name="vendor"), FieldSpec(name="amount", kind="number"),
                    FieldSpec(name="due_date", kind="date")]),
            job_id_prefix=JOB_ID_PREFIX)
        conn.execute("UPDATE invoices SET parse_job_id = %s WHERE id = %s", (job_id, invoice_id))
    return find(conn, invoice_id)


def find(conn: psycopg.Connection, invoice_id: str) -> dict | None:
    with conn.cursor(row_factory=dict_row) as cur:
        return cur.execute(
            "SELECT id, invoice_no, storage_path, parse_job_id, status, result_id FROM invoices WHERE id = %s",
            (invoice_id,)).fetchone()


def on_result(conn: psycopg.Connection, event: ResultEvent) -> bool:
    """Mark the invoice when its result event arrives (from qaechi.parse.results).

    Events come at least once: the update is by job ID and only from "requested", so a repeat
    changes nothing. Returns whether a row changed. Your Kafka consumer calls this; it runs in an
    Enterprise setup, where a CDC relay and the parser workers are.
    """
    if not owns(event.job_id, JOB_ID_PREFIX):
        return False
    with conn.transaction():
        cur = conn.execute(
            "UPDATE invoices SET status = %s, result_id = %s WHERE parse_job_id = %s AND status = 'requested'",
            ("parsed" if event.status == "succeeded" else "parse_failed", event.result_id, event.job_id))
        return cur.rowcount == 1


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in {"init", "upload", "show"}:
        print(__doc__)
        return 2
    with psycopg.connect(DATABASE_URL) as conn:
        if argv[0] == "init":
            init(conn)
            print("tables ready")
        elif argv[0] == "upload":
            print(json.dumps(upload(conn, argv[1], argv[2]), indent=2))
        else:
            print(json.dumps(find(conn, argv[1]), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
