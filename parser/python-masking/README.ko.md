# Python: 주민등록번호 같은 번호를 모델에 보내지 않기

모델로 계약서의 값을 뽑되, 모델은 사업자등록번호 대신 `[BRN#1]`을 읽습니다. qaechi-parser가
결과에 번호를 되돌려 넣고, 근거 인용문은 평소처럼 원문과 대조합니다. qaechi-parser 2.16.0 이상이
필요합니다.

[English](README.md)

## 1. 의존성 선언

```toml
# pyproject.toml
[project]
dependencies = [
  "qaechi-parser[llm,security]>=2.16,<3",
]
```

`llm`은 모델을 부르고, `security`는 번호를 찾는 [qaechi-security](https://pypi.org/project/qaechi-security/)를
설치합니다. 가명 처리를 켰는데 `security`가 없으면 아무것도 보내기 전에 작업이 실패합니다.

## 2. 켜기

```bash
export QAECHI_MASK_FOR_MODEL=external   # 사내망 밖의 모델
```

| 값 | 가리는 대상 |
|---|---|
| `off` (기본값) | 없음. 모델이 외부에 있으면 `qaechi-parser doctor`가 경고합니다 |
| `external` | 공인 주소로 가는 호출. localhost, 사설 IP, `ollama` 같은 호스트 이름의 모델은 원문을 그대로 읽습니다 |
| `always` | 로컬 모델을 포함한 모든 호출 |

기본으로 가리는 것: 주민등록번호, 외국인등록번호, 사업자등록번호, 법인등록번호, 카드번호,
계좌번호, 여권번호, 운전면허번호, 키와 토큰. 전화번호와 이메일은 `QAECHI_MASK_KINDS`에
`phone`, `email`을 더하면 가립니다. 이름과 주소는 가리지 않습니다.

번호 자체를 묻는 필드는 `text`여야 합니다. 모델이 표시로 답하면 그 표시가 다시 번호가 됩니다.

```python
import qaechi.parser as qp

result = qp.parse("contract.txt", "contract", fields=[
    {"name": "business_no", "kind": "text", "description": "the supplier's business registration number"},
    {"name": "amount", "kind": "integer", "description": "the contract amount in won"},
])
result.fields["business_no"].value   # "123-45-67891"
result.notes                         # ["masked for the model: 1 rrn, 1 brn, 1 account ..."]
```

모델이 표시를 바꾸거나 없는 표시를 지어내면 그 값은 `null`이 되고 메모가 남습니다. 4단계처럼
가리지 않으면 결과, 캐시, 데이터베이스에는 실제 번호가 저장됩니다.

## 3. 예제 실행

키가 없어도 됩니다. `OPENAI_API_KEY`가 없으면 `main.py`가 127.0.0.1에 대역 모델
([fake_model.py](fake_model.py))을 기동하고, 그 모델이 읽은 문서를 출력합니다. 대역 모델이 이
컴퓨터에서 돌기 때문에 예제는 `always`를 씁니다. `external`이면 가리지 않습니다.

```bash
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[test]"
python main.py
pytest
```

예상 출력은 [README.md](README.md#3-run-this-sample)와 같습니다. 첫 줄의 계좌번호는 앞에
라벨이 없는데도 가려집니다. qaechi-parser가 보내기 전에 문서 전체를 한 번 읽기 때문입니다.
[contract.txt](contract.txt)의 번호는 모두 지어낸 것입니다.

실제 모델을 쓰려면 `OPENAI_API_KEY`를 설정합니다(OpenAI가 아닌 서버는 `OPENAI_BASE_URL`도).
그러면 예제는 `external`을 씁니다. [LLM 고르기](https://qaechi.github.io/qaechi-parser/latest/ko/models/)를
참고합니다.

LangSmith 추적을 켜면 실제 번호를 포함한 파이프라인 상태 전체가 기록됩니다.

## 4. 저장하는 결과에서도 빼기

`QAECHI_MASK_OUTPUT`을 설정하면 결과를 캐시와 저장소에 넣기 전에 인용문 속 번호를 가립니다. 인용 대조는
가리기 전의 인용문으로 이미 끝났으므로 `quoteCheck`와 판정의 뜻은 그대로입니다. 값은 호출한 코드가 요청한
것이라 그대로 둡니다. 값까지 가리려면 필드에 `"sensitive": true`를 붙입니다.

```bash
python main.py --mask-output     # QAECHI_MASK_OUTPUT=default로 실행
```

출력은 [README.md](README.md#4-leave-them-out-of-the-stored-result)와 같습니다. 인용문이
`사업자등록번호: 123-45-*****`처럼 저장됩니다. [test_main.py](test_main.py)에는 `sensitive` 필드 예도 있습니다.
그 값은 `110-***-******`로 저장됩니다. 설정을 켜기 전에 저장한 결과에는 번호가 남아 있습니다.
