# qaechi-examples

**[qaechi-parser](https://github.com/qaechi/qaechi-parser)**를 Python, Node.js(JavaScript),
TypeScript, Java 애플리케이션에서 사용하는 실행 가능한 샘플 모음입니다. 하나를 골라 내 프로젝트에
복사한 뒤 문서와 필드만 바꾸면 됩니다.

[English](README.md) | [qaechi 웹사이트](https://qaechi.github.io/ko/) | [qaechi-parser 문서](https://qaechi.github.io/qaechi-parser/latest/ko/)

## 샘플 고르기

| 내 앱 | qaechi-parser 사용 방식 | 샘플 |
|---|---|---|
| Python 스크립트, 노트북, 배치 작업 | **라이브러리**, 프로세스 안에서 직접 호출 | [parser/python-library](parser/python-library) |
| Python 웹 API (FastAPI) | **라이브러리**, 파일 업로드 처리 포함 | [parser/python-fastapi](parser/python-fastapi) |
| Python, 주민등록번호 같은 번호를 읽히면 안 되는 클라우드 모델 | **라이브러리**, 모델 호출 전에 번호를 표시로 바꾸고 저장하는 인용에서는 가림 | [parser/python-masking](parser/python-masking) |
| Node.js, JavaScript (Express) | **서비스** + HTTP 클라이언트(`fetch`) | [parser/node-express](parser/node-express) |
| TypeScript (모든 Node 백엔드) | **서비스** + 타입이 있는 클라이언트 | [parser/typescript-node](parser/typescript-node) |
| Java (Spring Boot) | **서비스** + `RestClient` | [parser/java-spring-boot](parser/java-spring-boot) |

**왜 두 가지 방식인가요?** qaechi-parser는 Python으로 작성되어 있습니다. Python 앱은 바로 import하고,
다른 언어의 앱은 qaechi-parser를 서비스(컨테이너)로 띄워 HTTP API를 호출합니다. 결과 JSON은 같습니다.

### 아카이브 전체를 일정에 맞춰

| 스케줄러 | 하는 일 | 샘플 |
|---|---|---|
| Apache Airflow 3 | qaechi-stack Scale 스택에서 **qaechi-batch** 실행을 시작하고, 워커 슬롯을 잡지 않고 기다렸다가, 실패 비율이 `failThreshold`를 넘으면 태스크를 실패시킴. 사이트를 먼저 크롤링해 바뀐 페이지만 처리하는 DAG 포함 | [batch/airflow](batch/airflow) |

### 유실되면 안 되는 요청 (Enterprise)

주문, 청구, 계약처럼 요청이 사라지면 안 되는 업무에서는 파싱 요청을 업무 행과 같은 DB 트랜잭션에 기록합니다(트랜잭셔널 outbox).
그래서 요청은 업무 데이터와 함께 commit되거나 함께 롤백됩니다. 아래 샘플은 업무 서비스 쪽(테이블과 트랜잭션)을 다룹니다.
요청을 worker까지 전달하는 구성은 [Enterprise 구축](https://qaechi.github.io/ko/enterprise/)에서 다룹니다.

| 업무 서비스 | 라이브러리 | 샘플 |
|---|---|---|
| Java (Spring Boot) | `io.github.qaechi:qaechi-outbox-spring-boot-starter` ([Maven Central](https://central.sonatype.com/namespace/io.github.qaechi)) | [outbox/java-spring-boot](outbox/java-spring-boot) |
| Python (psycopg 3) | `qaechi-outbox` ([PyPI](https://pypi.org/project/qaechi-outbox/)) | [outbox/python](outbox/python) |

## 언어별 의존성 선언

| 언어 | 선언하는 것 | 위치 |
|---|---|---|
| Python | `qaechi-parser[parse]>=2.0,<3` ([PyPI](https://pypi.org/project/qaechi-parser/)) | `pyproject.toml` / `requirements.txt` |
| Node.js / TypeScript | qaechi-parser **서비스**(compose) + HTTP 클라이언트 | `docker-compose.yml` |
| Java | qaechi-parser **서비스**(compose) + `spring-boot-starter-webmvc` | `docker-compose.yml`, `pom.xml` |

버전 범위(`>=2.0,<3`)로 고정하세요. 모든 샘플은 [`versions.env`](versions.env)의
버전으로 테스트됩니다. 배치 샘플은 `qaechi-batch` 클라이언트만 설치하고,
[qaechi-stack](https://github.com/qaechi/qaechi-stack) 릴리스(`QAECHI_STACK_REF`)의
코디네이터를 호출합니다.

## qaechi-parser 서비스 실행

Node.js, TypeScript, Java 샘플에 필요합니다. Docker를 쓰는 경우:

```bash
cp .env.example .env
docker compose --env-file versions.env -f compose/docker-compose.yml up -d --build --wait
curl http://127.0.0.1:3100/health
```

Docker 없이 (Python 3.11 이상):

```bash
pip install "qaechi-parser[parse,server]"
QAECHI_INTERNAL_TOKEN=dev-local-token QAECHI_SOURCE_DIR=shared/documents qaechi-parser serve
```

서비스는 `QAECHI_SOURCE_DIR`(여기서는 `shared/documents`)에서 문서를 읽고, 작업 요청에는 그 폴더
기준의 파일 경로를 넣습니다. `127.0.0.1:3100`에서 동작하며 `/health`를 제외한 모든 호출에
`X-Internal-Token` 헤더가 필요합니다.

## 호출 흐름

```text
내 앱 ──POST /jobs {documentId, source, docType, fields, lines}──▶ qaechi-parser
      ◀─202 {jobId, status: "queued"}─────────────────────────────
      ──GET /jobs/{jobId} ("succeeded" 또는 "failed"가 될 때까지)──▶
      ──GET /results/{resultId}──────────────────────────────────▶
      ◀─Extraction: 모든 값에 {quote, page}, quoteCheck, notes
```

모든 샘플은 이 흐름을 `extract(...)` 한 번으로 감싸고, 같은 기대 결과
([`shared/expected/ledger.json`](shared/expected/ledger.json))로 테스트합니다.

## 모델 사용

샘플은 내장 `ledger` 파서를 쓰기 때문에 **API 키 없이** 동작합니다. 자유 형식 문서에서 원하는
필드를 뽑으려면 서비스(또는 Python 프로세스)에 모델을 설정하세요. 무료와 로컬 선택지는
[LLM 모델 선택 가이드](https://qaechi.github.io/qaechi-parser/latest/ko/models/)를 참고하세요.

## 구조

```text
qaechi-examples/
├─ versions.env            # 모든 샘플이 테스트하는 qaechi 모듈 버전
├─ compose/                # qaechi-parser 서비스 (이후 모듈은 profile로 추가)
├─ shared/documents/       # 샘플 입력 문서
├─ shared/expected/        # 기대 결과. 모든 샘플 테스트가 사용
├─ parser/<언어>-<프레임워크>/
├─ batch/airflow/          # qaechi-stack Scale 스택의 qaechi-batch를 실행하는 Airflow DAG
├─ outbox/<언어>/          # 업무 트랜잭션 안의 파싱 요청(Enterprise)과 시험용 PostgreSQL
├─ security/               # 예정: qaechi-security 샘플
└─ recipes/                # 예정: 여러 모듈 조합
```

샘플이나 모듈 추가 방법은 [CONTRIBUTING.md](CONTRIBUTING.md)를 참고하세요.

## 라이선스

Apache-2.0. [LICENSE](LICENSE)를 참고하세요.
