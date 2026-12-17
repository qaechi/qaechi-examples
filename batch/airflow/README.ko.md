# Apache Airflow에서 qaechi-batch 실행

[qaechi-stack](https://github.com/qaechi/qaechi-stack) Scale 스택의 **qaechi-batch**로 문서
아카이브 전체를 처리하는 Airflow DAG입니다. Airflow는 *언제* 돌릴지만 정합니다. 나머지는
qaechi-batch 코디네이터가 합니다. manifest를 읽고, 문서마다 파서 워커 큐에 넣고, 오류 코드별로
재시도하고, 리포트를 씁니다.

[English](README.md) | [qaechi-batch](https://github.com/qaechi/qaechi-batch) | [qaechi-stack](https://github.com/qaechi/qaechi-stack)

## 구성

| 파일 | 하는 일 |
|---|---|
| [`dags/qaechi_batch_operator.py`](dags/qaechi_batch_operator.py) | `QaechiBatchRunOperator`: 실행을 제출하고 기다린 뒤, 실패 비율이 `failThreshold`를 넘으면 태스크를 실패시키고, 요약을 XCom으로 반환 |
| [`dags/qaechi_nightly_archive.py`](dags/qaechi_nightly_archive.py) | 매일 02:00: 폴더에서 새로 생긴 문서만(`incremental`) 처리한 뒤, 직접 채울 후속 단계 |
| [`dags/qaechi_backfill.py`](dags/qaechi_backfill.py) | 필요할 때: 트리거할 때 준 manifest 또는 폴더와 설정으로 실행 |
| [`dags/qaechi_site_crawl.py`](dags/qaechi_site_crawl.py) | 매일 03:00: 사이트를 객체 저장소로 크롤링한 뒤, 글자가 바뀐 페이지만(`incremental`) 처리 |
| [`dags/crawl/sample-site.yaml`](dags/crawl/sample-site.yaml) | qaechi-stack 예시 사이트용 크롤링 설정. 내 사이트용으로 복사해서 씀 |
| [`Dockerfile`](Dockerfile), [`requirements.txt`](requirements.txt) | Airflow 3.4 + `qaechi-batch` 클라이언트와 `crawl`, `s3` extra(서버 구성요소 없음) |
| [`docker-compose.yml`](docker-compose.yml) | Scale 스택 네트워크에 붙는 Airflow |

## 실행을 따라가는 방식

```text
Airflow 태스크 ──POST /runs {manifest, spec, runId}──▶ qaechi-batch 코디네이터 ──▶ Kafka ──▶ 파서 워커
               ◀─202 run: ingesting / running────────
   (defer: 슬롯을 비우고, poll_interval마다 Airflow triggerer가 태스크를 다시 깨움)
               ──GET /runs/{runId}──────────────────▶  succeeded, completed_with_failures, cancelled, failed 중 하나가 될 때까지
               ──GET /runs/{runId}/report───────────▶  failedShare, errorCode별 오류
```

- **Deferrable.** 확인 사이에는 워커 슬롯을 반납합니다. Airflow 기본 `TimeDeltaTrigger`만
  쓰므로 trigger 테이블에 토큰이 저장되지 않습니다.
- **멱등.** 실행 ID는 DAG run에서 만듭니다(`nightly-{{ ds_nodash }}`). 재시도하거나 clear한
  태스크는 새 실행을 만들지 않고 같은 실행을 따라갑니다.
- **파일 하나가 아니라 품질로 실패.** 코디네이터가 이미 문서마다 오류 코드별로 재시도합니다.
  최종 실패 문서 비율이 실행의 `failThreshold`(기본 2%)를 넘을 때만 태스크가 실패합니다. 로그에
  오류 코드가 나오고, 전체 리포트(JSON, CSV, HTML)는 코디네이터의 `QAECHI_BATCH_REPORT_URI`에
  있습니다. 태스크 재시도는 하지 않습니다. 원인을 고친 뒤 태스크를 clear하거나
  `qaechi-batch retry-failed <runId>`를 실행하세요.

## 실행해 보기

1. qaechi-stack Scale 스택을 띄웁니다(qaechi-stack README 참고).
   [`../../versions.env`](../../versions.env)의 릴리스(`QAECHI_STACK_REF`)를 쓰세요.

   ```bash
   git clone --branch 2026.12.12 https://github.com/qaechi/qaechi-stack
   cd qaechi-stack && cp .env.example .env    # 비밀번호와 QAECHI_INTERNAL_TOKEN 설정
   docker compose --env-file versions.env --env-file .env -f stacks/scale/docker-compose.yml up -d --build --wait
   ```

2. 같은 토큰으로 Airflow를 띄웁니다.

   ```bash
   cd qaechi-examples/batch/airflow
   export QAECHI_INTERNAL_TOKEN=<스택의 토큰>
   docker compose --env-file ../../versions.env -f docker-compose.yml up -d --build --wait
   docker compose --env-file ../../versions.env -f docker-compose.yml logs airflow | grep -i password
   ```

   <http://127.0.0.1:8080>을 열고 `admin`과 위 비밀번호로 로그인합니다.

3. 스택의 샘플 manifest(원장 5개 + 없는 파일 1개)로 backfill을 트리거합니다.

   ```bash
   docker compose --env-file ../../versions.env -f docker-compose.yml exec airflow \
     airflow dags trigger qaechi_backfill -c '{"manifest": "/manifests/smoke.jsonl", "doc_type": "ledger", "fail_threshold": 0.2}'
   ```

   문서 6개 중 1개가 실패합니다(`source_not_found`, 16.7%). 20% 이내라서 태스크는 성공합니다.
   기본 `fail_threshold`(2%)로 같은 실행을 돌리면 태스크가 실패합니다.

## 사이트 크롤링

`qaechi_site_crawl`은 실행 앞에 단계 하나를 더합니다. `qaechi-batch crawl`이 사이트의 페이지와 링크된 첨부 파일을
객체 저장소에 저장하고, 페이지마다 URL(`sourceUrl`)과 보이는 글자의 fingerprint를 담은 manifest를 씁니다.
뒤따르는 실행은 증분 실행이라 글자가 바뀐 페이지만 다시 처리하고, 같은 폴더로 다시 크롤링하면 서버가 바뀌었다고
알려 준 것만 내려받습니다(나머지는 304). 모든 결과에 페이지 URL이, 값마다 페이지 안 위치가 남습니다.

```text
crawl_site (Airflow 안) ──▶ s3://qaechi-docs/crawl/ (페이지, 첨부) + manifests/<runId>.jsonl
parse_pages ──POST /runs {manifest, incremental}──▶ 코디네이터 ──▶ 워커가 저장된 페이지를 읽음
```

스택 네트워크 안의 작은 정적 사이트인 qaechi-stack 예시 사이트로 시험해 봅니다.

1. 객체 저장소와 예시 사이트를 켜고 소스를 저장소에서 읽도록 스택을 띄웁니다. 스택의 `.env`에 다음을 넣습니다.

   ```bash
   COMPOSE_PROFILES=lake,sample-site
   S3_ACCESS_KEY=qaechi
   S3_SECRET_KEY=<비밀번호>
   QAECHI_SOURCE_S3=s3://qaechi-docs
   QAECHI_S3_ENDPOINT_URL=http://seaweedfs:8333
   QAECHI_BATCH_SOURCE_ROOT=s3://qaechi-docs
   ```

2. `S3_ACCESS_KEY`, `S3_SECRET_KEY`도 설정한 채로 Airflow를 띄우고 DAG를 트리거합니다.

   ```bash
   docker compose --env-file ../../versions.env -f docker-compose.yml exec airflow \
     airflow dags trigger qaechi_site_crawl
   ```

   첫 실행은 페이지 6개, 링크된 CSV와 한글(HWPX) 파일, 게시판의 HWPX 다운로드를 처리합니다. 페이지 하나는
   게시판의 `fn_view('...')` 스크립트 링크로만 갈 수 있는데, 설정 파일의 `links` 규칙이 이를 URL로 바꿉니다.
   `noindex` 초안과 robots.txt가 막은 페이지는 빠집니다. 다시 트리거하면 모든 문서가 304로 응답되어 실행이
   9개를 모두 건너뜁니다.

내 사이트는 DAG 옆에 설정 파일을 두고 그 경로를 `spec`으로 넘깁니다. 크롤링하기 전에 이용 약관, robots.txt,
저작권, 페이지에 담긴 개인정보를 확인하세요([qaechi-batch: Web pages](https://github.com/qaechi/qaechi-batch#web-pages)).
크롤링은 Airflow 워커에서 돌기 때문에 그 워커가 사이트에 접근할 수 있고 저장소에 쓸 수 있어야 합니다.

manifest 경로는 Airflow가 아니라 **코디네이터**가 읽습니다. 코디네이터 컨테이너 안의 경로
(`/manifests/...`), 폴더(`dir:/data/contracts/`), 또는 스택을 `lake` profile로 띄웠다면 `s3://`
URI(`s3://qaechi-docs/manifests/2019.jsonl`, 또는 `/`로 끝나는 폴더)를 주세요.

## 내 Airflow에서 쓰기

1. 이미지(`requirements.txt`)에 `qaechi-batch==0.6.1`을 추가합니다. 클라이언트만 설치되며
   의존성은 `httpx`, `pydantic`, `pyyaml`입니다. 크롤링 DAG에는 `qaechi-batch[crawl,s3]==0.6.1`을 씁니다.
2. `dags/qaechi_batch_operator.py`를 DAG 옆에 복사합니다.
3. 코디네이터 URL과 토큰(비밀번호 칸)으로 `qaechi_batch` connection을 만듭니다.

   ```bash
   AIRFLOW_CONN_QAECHI_BATCH='{"conn_type": "http", "host": "batch.internal", "port": 3200, "password": "<token>"}'
   ```

   UI에서는 Admin, Connections, 유형 HTTP로 만듭니다. 토큰은 스택의 `QAECHI_INTERNAL_TOKEN`이며,
   secrets backend에 보관하세요.

```python
from qaechi_batch_operator import QaechiBatchRunOperator

QaechiBatchRunOperator(
    task_id="parse_contracts",
    manifest="s3://qaechi-docs/contracts/{{ ds_nodash }}/",
    run_id="contracts-{{ ds_nodash }}",
    spec={"defaults": {"docType": "contract"}, "incremental": True, "failThreshold": 0.05},
)
```

`spec`은 `qaechi-batch submit --spec`과 같은 run spec입니다(defaults, rules, retry, maxInFlight,
timeoutSeconds, failThreshold, incremental). 태스크는 다음 태스크를 위해 `runId`, `status`,
`counts`, `failedShare`, `errors`, `reportUri`를 반환합니다.

## 테스트

CI는 `versions.env`에 있는 qaechi-stack 릴리스의 Scale 스택을 띄우고, DAG가 로드되는지 확인한
뒤, 샘플 manifest로 `qaechi_backfill`을 두 번 실행합니다. 임계값 이내(태스크 성공)와 초과(태스크
실패)입니다. 이어서 예시 사이트로 `qaechi_site_crawl`을 두 번 실행합니다. 첫 실행은 문서 5개를 처리하고,
두 번째는 모두 304를 받아 전부 건너뜁니다. 매일 밤에는 qaechi-stack `main`을 대상으로 다시 실행합니다.
