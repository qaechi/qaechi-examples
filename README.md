# qaechi-examples

Runnable sample apps that use **[qaechi-parser](https://github.com/qaechi/qaechi-parser)**
from Python, Node.js (JavaScript), TypeScript and Java. Copy one into your project and change
the document and the fields.

[한국어](README.ko.md) | [qaechi website](https://qaechi.github.io/) | [qaechi-parser docs](https://qaechi.github.io/qaechi-parser/)

## Pick a sample

| Your app | How it uses qaechi-parser | Sample |
|---|---|---|
| Python script, notebook, batch job | **Library**, in-process | [parser/python-library](parser/python-library) |
| Python web API (FastAPI) | **Library**, in-process, with uploads | [parser/python-fastapi](parser/python-fastapi) |
| Python, with a cloud model that must not read ID numbers | **Library**, in-process, numbers replaced before the model call and covered in stored quotes | [parser/python-masking](parser/python-masking) |
| Node.js, JavaScript (Express) | **Service** + HTTP client (`fetch`) | [parser/node-express](parser/node-express) |
| TypeScript (any Node back end) | **Service** + typed client | [parser/typescript-node](parser/typescript-node) |
| Java (Spring Boot) | **Service** + `RestClient` | [parser/java-spring-boot](parser/java-spring-boot) |

**Why two ways?** qaechi-parser is written in Python. Python apps import it. Apps in other
languages run it as a service (a container) and call its HTTP API. Both return the same JSON.

### Whole archives on a schedule

| Your scheduler | What it does | Sample |
|---|---|---|
| Apache Airflow 3 | Starts a **qaechi-batch** run on the qaechi-stack Scale stack, waits without holding a worker slot, fails the task over the run's `failThreshold`; crawls a site first and parses only changed pages | [batch/airflow](batch/airflow) |

### Requests that must not be lost (Enterprise)

Orders, invoices, contracts: the parse request is written in the same database transaction as
your own row (a transactional outbox), so it commits or rolls back with it. These samples cover
your side, the tables and the transaction; carrying the requests to the workers is part of an
[Enterprise setup](https://qaechi.github.io/enterprise/).

| Your app | Library | Sample |
|---|---|---|
| Java (Spring Boot) | `io.github.qaechi:qaechi-outbox-spring-boot-starter` ([Maven Central](https://central.sonatype.com/namespace/io.github.qaechi)) | [outbox/java-spring-boot](outbox/java-spring-boot) |
| Python (psycopg 3) | `qaechi-outbox` ([PyPI](https://pypi.org/project/qaechi-outbox/)) | [outbox/python](outbox/python) |

## The dependency, by language

| Language | What you declare | Where |
|---|---|---|
| Python | `qaechi-parser[parse]>=2.0,<3` ([PyPI](https://pypi.org/project/qaechi-parser/)) | `pyproject.toml` / `requirements.txt` |
| Node.js / TypeScript | The qaechi-parser **service** (compose) + your HTTP client | `docker-compose.yml` |
| Java | The qaechi-parser **service** (compose) + `spring-boot-starter-webmvc` | `docker-compose.yml`, `pom.xml` |

Pin a version range (`>=2.0,<3`). The batch samples install only the `qaechi-batch` client
and call the coordinator of a [qaechi-stack](https://github.com/qaechi/qaechi-stack) release
(`QAECHI_STACK_REF`). Every sample here is tested against the versions
in [`versions.env`](versions.env).

## Run the qaechi-parser service

Needed for the Node.js, TypeScript and Java samples. With Docker:

```bash
cp .env.example .env
docker compose --env-file versions.env -f compose/docker-compose.yml up -d --build --wait
curl http://127.0.0.1:3100/health
```

Without Docker (Python 3.11+):

```bash
pip install "qaechi-parser[parse,server]"
QAECHI_INTERNAL_TOKEN=dev-local-token QAECHI_SOURCE_DIR=shared/documents qaechi-parser serve
```

The service reads documents from `QAECHI_SOURCE_DIR` (here `shared/documents`); a job names a
file relative to it. It listens on `127.0.0.1:3100` and every call except `/health` needs the
`X-Internal-Token` header.

## How a call works

```text
your app ──POST /jobs {documentId, source, docType, fields, lines}──▶ qaechi-parser
         ◀─202 {jobId, status: "queued"}─────────────────────────────
         ──GET /jobs/{jobId} (poll until "succeeded" or "failed")───▶
         ──GET /results/{resultId}──────────────────────────────────▶
         ◀─Extraction: every value with {quote, page}, quoteCheck, notes
```

Every sample wraps this in one `extract(...)` call and checks the same expected result
([`shared/expected/ledger.json`](shared/expected/ledger.json)).

## Using a model

The samples use the built-in `ledger` parser, so they need **no API key**. To extract your own
fields from free-form documents, give the service (or the Python process) a model. Free and
local options: [Choosing an LLM](https://qaechi.github.io/qaechi-parser/latest/models/).

## Layout

```text
qaechi-examples/
├─ versions.env            # qaechi module versions every sample is tested against
├─ compose/                # qaechi-parser service (future modules join as profiles)
├─ shared/documents/       # sample inputs
├─ shared/expected/        # expected results, used by every sample's test
├─ parser/<lang>-<framework>/
├─ batch/airflow/          # Airflow DAGs that run qaechi-batch on the qaechi-stack Scale stack
├─ outbox/<language>/      # parse requests in your own transaction (Enterprise), with a PostgreSQL to try them
├─ security/               # planned: qaechi-security samples
└─ recipes/                # planned: several modules together
```

Adding a sample or a module: see [CONTRIBUTING.md](CONTRIBUTING.md).

## License

Apache-2.0. See [LICENSE](LICENSE).
