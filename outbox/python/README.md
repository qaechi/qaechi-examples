# Python: request parse jobs in your own transaction (psycopg)

Invoices that request their parse job in the **same PostgreSQL transaction** as their own row,
with [`qaechi-outbox`](https://pypi.org/project/qaechi-outbox/). Both commit, or neither does: a
request is never lost between your database and the parser, and a rolled-back upload leaves no
request behind.

Requires Python 3.11+ and a PostgreSQL (Docker for the one here). The outbox also takes PyMySQL
connections and SQLAlchemy 2 connections or sessions.

```text
upload() ── with conn.transaction():
               ├─ INSERT invoices
               └─ INSERT qaechi_outbox (the parse request)   ── one commit
                              │
                              ▼  CDC relay (Enterprise)
                      qaechi.parse.jobs ─▶ parser workers ─▶ qaechi.parse.results ─▶ on_result()
```

This sample covers your side: the tables and the transaction. Carrying the requests to Kafka and
running the workers is part of an [Enterprise setup](https://qaechi.github.io/enterprise/); there
your result consumer calls `on_result()`.

## 1. Declare the dependency

```toml
dependencies = [
  "qaechi-outbox>=1.0.2,<2",
  "psycopg[binary]>=3.2,<4",
]
```

## 2. Request the parse job where you save your row

```python
with conn.transaction():
    conn.execute("INSERT INTO invoices (id, invoice_no, storage_path, status) VALUES (%s, %s, %s, 'requested')",
                 (invoice_id, invoice_no, storage_path))
    job_id = add_parse_request(conn, JobRequest(
        document_id=invoice_id, source=storage_path, doc_type="invoice",
        fields=[FieldSpec(name="vendor"), FieldSpec(name="amount", kind="number"),
                FieldSpec(name="due_date", kind="date")]),
        job_id_prefix="qo-invoices-")
    conn.execute("UPDATE invoices SET parse_job_id = %s WHERE id = %s", (job_id, invoice_id))
```

- Open the connection **without autocommit** (psycopg's default), or write inside
  `with conn.transaction():` on an autocommit one (1.0.2 and later). `add_parse_request` refuses a
  write outside a transaction, because the request must commit with your data.
- The job ID is made before the commit: keep it with your row.
- The table: `qaechi.outbox.ddl("postgresql")` gives the `CREATE TABLE` for your migrations
  (`init()` here runs `create_table()` for the demo).

## 3. Receive the result

`on_result(conn, event)` updates the invoice by job ID, only from `requested`, so a repeated event
changes nothing; events of other services (another job ID prefix) are left alone. Start your
consumer group at the oldest offset (`auto.offset.reset=earliest`), so results published before it
first joined are not skipped; replaying them is safe for the same reason.

## Run it

```bash
docker compose -f ../docker-compose.yml up -d --wait   # a PostgreSQL that stands for yours
pip install -e .
python invoices.py init
python invoices.py upload INV-2026-001 invoices/inv-2026-001.pdf
# {"id": "inv-...", "parse_job_id": "qo-invoices-...", "status": "requested", ...}
```

`DATABASE_URL` points it at another database.

## Test

```bash
pip install -e ".[test]"
pytest -q
```

The tests check that an upload writes the invoice and one outbox row whose payload is the job
message, that a duplicate invoice number or a rollback leaves no request, and that a result event
marks the invoice once.
