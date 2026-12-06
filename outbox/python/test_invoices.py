"""The upload writes the invoice and its parse request together, or neither.

Needs a PostgreSQL at DATABASE_URL (default: outbox/docker-compose.yml).
"""

import json
from datetime import datetime, timezone

import psycopg
import pytest
from qaechi.contracts import ResultEvent

import invoices


@pytest.fixture
def conn():
    # Not autocommit: qaechi-outbox wants a transaction; conn.transaction() blocks commit.
    with psycopg.connect(invoices.DATABASE_URL) as c:
        invoices.init(c)
        with c.transaction():
            c.execute("DELETE FROM qaechi_outbox")
            c.execute("DELETE FROM invoices")
        yield c


def count(conn, table):
    return conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


def test_upload_writes_the_invoice_and_one_parse_request(conn):
    inv = invoices.upload(conn, "INV-2026-001", "invoices/inv-2026-001.pdf")

    assert inv["status"] == "requested"
    assert inv["parse_job_id"].startswith("qo-invoices-")
    topic, key, payload = conn.execute("SELECT aggregatetype, aggregateid, payload::text FROM qaechi_outbox").fetchone()
    assert (topic, key) == ("qaechi.parse.jobs", inv["id"])
    message = json.loads(payload)
    assert message["jobId"] == inv["parse_job_id"]
    assert message["request"]["documentId"] == inv["id"]
    assert message["request"]["source"] == "invoices/inv-2026-001.pdf"
    assert [f["name"] for f in message["request"]["fields"]] == ["vendor", "amount", "due_date"]


def test_a_duplicate_invoice_number_writes_no_request(conn):
    invoices.upload(conn, "INV-2026-002", "invoices/a.pdf")
    with pytest.raises(psycopg.errors.UniqueViolation):
        invoices.upload(conn, "INV-2026-002", "invoices/b.pdf")

    assert count(conn, "invoices") == 1
    assert count(conn, "qaechi_outbox") == 1


def test_a_rollback_after_the_request_takes_the_request_with_it(conn):
    with pytest.raises(RuntimeError):
        with conn.transaction():   # the caller's transaction; upload's own becomes a savepoint
            invoices.upload(conn, "INV-2026-003", "invoices/c.pdf")
            raise RuntimeError("a later step of the same transaction failed")

    assert count(conn, "invoices") == 0
    assert count(conn, "qaechi_outbox") == 0


def test_a_result_event_marks_the_invoice_once_even_when_repeated(conn):
    inv = invoices.upload(conn, "INV-2026-004", "invoices/d.pdf")
    now = datetime.now(timezone.utc)
    done = ResultEvent(job_id=inv["parse_job_id"], document_id=inv["id"], doc_type="invoice",
                       status="succeeded", result_id="res-1", attempts=1, finished_at=now)
    late = ResultEvent(job_id=inv["parse_job_id"], document_id=inv["id"], doc_type="invoice",
                       status="failed", error="late duplicate", error_code="internal", attempts=2, finished_at=now)

    assert invoices.on_result(conn, done) is True
    assert invoices.on_result(conn, late) is False
    after = invoices.find(conn, inv["id"])
    assert (after["status"], after["result_id"]) == ("parsed", "res-1")


def test_events_of_other_services_are_left_alone(conn):
    other = ResultEvent(job_id="qo-contracts-1", document_id="x", doc_type="contract", status="succeeded",
                        result_id="res-x", attempts=1, finished_at=datetime.now(timezone.utc))
    assert invoices.on_result(conn, other) is False
