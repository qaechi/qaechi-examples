# qaechi-batch from Apache Airflow

Airflow DAGs that run whole document archives through **qaechi-batch** on the
[qaechi-stack](https://github.com/qaechi/qaechi-stack) Scale stack. Airflow decides *when*; the
qaechi-batch coordinator does the rest: it reads the manifest, queues every document for the
parser workers, retries by error code and writes a report.

[한국어](README.ko.md) | [qaechi-batch](https://github.com/qaechi/qaechi-batch) | [qaechi-stack](https://github.com/qaechi/qaechi-stack)

## What is in it

| File | What it does |
|---|---|
| [`dags/qaechi_batch_operator.py`](dags/qaechi_batch_operator.py) | `QaechiBatchRunOperator`: submits a run, waits for it, fails the task when the run ends over its `failThreshold`, returns a summary (XCom) |
| [`dags/qaechi_nightly_archive.py`](dags/qaechi_nightly_archive.py) | Every night at 02:00: everything new in a folder (`incremental`), then a step of your own |
| [`dags/qaechi_backfill.py`](dags/qaechi_backfill.py) | On demand: a manifest or folder with the settings you give when you trigger it |
| [`Dockerfile`](Dockerfile), [`requirements.txt`](requirements.txt) | Airflow 3.4 with the `qaechi-batch` client (no server parts) |
| [`docker-compose.yml`](docker-compose.yml) | Airflow next to the Scale stack, on its network |

## How a run is followed

```text
Airflow task ──POST /runs {manifest, spec, runId}──▶ qaechi-batch coordinator ──▶ Kafka ──▶ parser workers
             ◀─202 run: ingesting / running────────
   (deferred: the slot is free, Airflow's triggerer wakes the task every poll_interval)
             ──GET /runs/{runId}──────────────────▶  until succeeded, completed_with_failures, cancelled or failed
             ──GET /runs/{runId}/report───────────▶  failedShare, errors by errorCode
```

- **Deferrable.** Between checks the task gives back its worker slot. It uses Airflow's own
  `TimeDeltaTrigger`, so no token is stored in the triggers table.
- **Idempotent.** The run ID comes from the DAG run (`nightly-{{ ds_nodash }}`). A retried or
  cleared task follows the same run instead of starting a second one.
- **Fails on quality, not on one bad file.** The coordinator already retries each document by
  error code. The task fails only when the share of documents that failed for good is over the
  run's `failThreshold` (default 2%). The log lists the error codes; the full report (JSON, CSV,
  HTML) is in the coordinator's `QAECHI_BATCH_REPORT_URI`. It is not retried: fix the cause, then
  clear the task, or run `qaechi-batch retry-failed <runId>`.

## Try it

1. Start the qaechi-stack Scale stack (see its README). Use the release in
   [`../../versions.env`](../../versions.env) (`QAECHI_STACK_REF`):

   ```bash
   git clone --branch 2026.12.0 https://github.com/qaechi/qaechi-stack
   cd qaechi-stack && cp .env.example .env    # set the passwords and QAECHI_INTERNAL_TOKEN
   docker compose --env-file versions.env --env-file .env -f stacks/scale/docker-compose.yml up -d --build --wait
   ```

2. Start Airflow with the same token:

   ```bash
   cd qaechi-examples/batch/airflow
   export QAECHI_INTERNAL_TOKEN=<the stack's token>
   docker compose --env-file ../../versions.env -f docker-compose.yml up -d --build --wait
   docker compose --env-file ../../versions.env -f docker-compose.yml logs airflow | grep -i password
   ```

   Open <http://127.0.0.1:8080> and sign in as `admin` with that password.

3. Trigger a backfill with the stack's sample manifest (5 ledgers and 1 missing file):

   ```bash
   docker compose --env-file ../../versions.env -f docker-compose.yml exec airflow \
     airflow dags trigger qaechi_backfill -c '{"manifest": "/manifests/smoke.jsonl", "doc_type": "ledger", "fail_threshold": 0.2}'
   ```

   One of six documents fails (`source_not_found`), 16.7%: within 20%, so the task succeeds.
   With the default `fail_threshold` (2%) the same run fails the task.

The manifest path is read by the **coordinator**, not by Airflow: give a path in its container
(`/manifests/...`), a folder (`dir:/data/contracts/`), or an `s3://` URI when the stack runs with
the `lake` profile (`s3://qaechi-docs/manifests/2019.jsonl`, or a folder ending in `/`).

## Use it in your Airflow

1. Add `qaechi-batch==0.2.0` to your image (`requirements.txt`). It is the client only:
   `httpx`, `pydantic` and `pyyaml`.
2. Copy `dags/qaechi_batch_operator.py` next to your DAGs.
3. Add a connection `qaechi_batch` with the coordinator URL and its token as the password:

   ```bash
   AIRFLOW_CONN_QAECHI_BATCH='{"conn_type": "http", "host": "batch.internal", "port": 3200, "password": "<token>"}'
   ```

   or in the UI: Admin, Connections, type HTTP. The token is the stack's `QAECHI_INTERNAL_TOKEN`;
   keep it in your secrets backend.

```python
from qaechi_batch_operator import QaechiBatchRunOperator

QaechiBatchRunOperator(
    task_id="parse_contracts",
    manifest="s3://qaechi-docs/contracts/{{ ds_nodash }}/",
    run_id="contracts-{{ ds_nodash }}",
    spec={"defaults": {"docType": "contract"}, "incremental": True, "failThreshold": 0.05},
)
```

`spec` is the same run spec as `qaechi-batch submit --spec` (defaults, rules, retry, maxInFlight,
timeoutSeconds, failThreshold, incremental). The task returns `runId`, `status`, `counts`,
`failedShare`, `errors` and `reportUri` for the next task.

## Tested

CI starts the Scale stack of the qaechi-stack release in `versions.env`, checks that the DAGs
load, and runs `qaechi_backfill` twice on the sample manifest: within the threshold (the task
passes) and over it (the task fails). Every night it runs again against qaechi-stack `main`.
