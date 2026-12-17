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
| [`dags/qaechi_site_crawl.py`](dags/qaechi_site_crawl.py) | Every night at 03:00: crawl a site into the object store, then parse only the pages whose text changed (`incremental`) |
| [`dags/crawl/sample-site.yaml`](dags/crawl/sample-site.yaml) | The crawl spec for qaechi-stack's sample site; copy it for your own site |
| [`Dockerfile`](Dockerfile), [`requirements.txt`](requirements.txt) | Airflow 3.4 with the `qaechi-batch` client and its `crawl` and `s3` extras (no server parts) |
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
   git clone --branch 2026.12.12 https://github.com/qaechi/qaechi-stack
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

## Crawl a site

`qaechi_site_crawl` adds one step in front of the run: `qaechi-batch crawl` saves the pages of a
site and their linked attachments to the object store and writes a manifest with each page's URL
(`sourceUrl`) and a fingerprint of its visible text. The run that follows is incremental, so a
page is parsed again only when its text changed, and a crawl over the same folder downloads only
what the server reports as changed (304 otherwise). Every result keeps the page URL, and every
value where on the page it came from.

```text
crawl_site (in Airflow) ──▶ s3://qaechi-docs/crawl/ (pages, attachments) + manifests/<runId>.jsonl
parse_pages ──POST /runs {manifest, incremental}──▶ coordinator ──▶ workers read the saved pages
```

Try it on qaechi-stack's sample site, a small static site on the stack's network:

1. Start the stack with the object store and the sample site, reading sources from the store. In
   the stack's `.env`:

   ```bash
   COMPOSE_PROFILES=lake,sample-site
   S3_ACCESS_KEY=qaechi
   S3_SECRET_KEY=<a password>
   QAECHI_SOURCE_S3=s3://qaechi-docs
   QAECHI_S3_ENDPOINT_URL=http://seaweedfs:8333
   QAECHI_BATCH_SOURCE_ROOT=s3://qaechi-docs
   ```

2. Start Airflow with `S3_ACCESS_KEY` and `S3_SECRET_KEY` set as well, then trigger the DAG:

   ```bash
   docker compose --env-file ../../versions.env -f docker-compose.yml exec airflow \
     airflow dags trigger qaechi_site_crawl
   ```

   The first run parses six pages, the linked CSV, the linked HWPX (Hancom Office) file and the
   notice board's HWPX download. One page is reached only through the board's `fn_view('...')`
   script link, which the spec's `links` rule turns into a URL. The `noindex` draft and the page
   robots.txt disallows are left out. Trigger it again and the crawl gets 304 for every document,
   and the run skips all nine.

For your own site, put a spec next to the DAG and pass its path as `spec`. Before crawling a
site, check that you may: its terms of use, robots.txt, copyright and the personal data the pages
hold ([qaechi-batch: Web pages](https://github.com/qaechi/qaechi-batch#web-pages)). The crawl runs
on the Airflow worker, so that worker needs network access to the site and write access to the
store.

The manifest path is read by the **coordinator**, not by Airflow: give a path in its container
(`/manifests/...`), a folder (`dir:/data/contracts/`), or an `s3://` URI when the stack runs with
the `lake` profile (`s3://qaechi-docs/manifests/2019.jsonl`, or a folder ending in `/`).

## Use it in your Airflow

1. Add `qaechi-batch==0.6.1` to your image (`requirements.txt`). It is the client only:
   `httpx`, `pydantic` and `pyyaml`. For the crawl DAG use `qaechi-batch[crawl,s3]==0.6.1`.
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
passes) and over it (the task fails). Then it runs `qaechi_site_crawl` twice on the sample site:
the first run parses five documents, the second gets 304 for every one and skips them all. Every
night it runs again against qaechi-stack `main`.
