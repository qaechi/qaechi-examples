import pytest

from fake_model import FakeModel
from main import FIELDS, SAMPLE, extract

# Made-up numbers in contract.txt.
BRN, ACCOUNT, RRN = "123-45-67891", "110-123-456789", "900101-1234567"


@pytest.fixture
def model(monkeypatch):
    with FakeModel() as m:
        monkeypatch.setenv("OPENAI_API_KEY", "sample")
        monkeypatch.setenv("OPENAI_BASE_URL", m.url)
        monkeypatch.setenv("QAECHI_MASK_FOR_MODEL", "always")
        yield m


def test_the_model_never_reads_the_numbers(model):
    extract(SAMPLE)

    assert len(model.sent) == 2  # extraction and grade
    for text in model.sent:
        assert not [n for n in (BRN, ACCOUNT, RRN) if n in text]
    assert "사업자등록번호: [BRN#1]" in model.sent[0]
    assert "담당자 연락처 02-555-0177" in model.sent[0]  # phone is not masked by default


def test_the_result_holds_the_real_numbers(model):
    result = extract(SAMPLE)

    assert result.route == "llm"
    assert result.fields["business_no"].value == BRN
    assert result.fields["business_no"].provenance.quote == f"사업자등록번호: {BRN}"
    assert result.fields["account"].value == ACCOUNT
    assert result.fields["amount"].value == 132000000
    assert result.quote_check.not_in_source == []
    assert any(n.startswith("masked for the model: 1 rrn, 1 brn, 1 account") for n in result.notes)


def test_without_masking_the_model_reads_them(model, monkeypatch):
    monkeypatch.setenv("QAECHI_MASK_FOR_MODEL", "off")
    extract(SAMPLE)

    assert BRN in model.sent[0]


def test_stored_quotes_can_leave_the_numbers_out(model, monkeypatch):
    monkeypatch.setenv("QAECHI_MASK_OUTPUT", "default")
    result = extract(SAMPLE)

    brn = result.fields["business_no"]
    assert brn.provenance.quote == "사업자등록번호: 123-45-*****" and brn.provenance.masked
    assert brn.value == BRN  # the value is what the caller asked for
    assert result.quote_check.not_in_source == []  # checked before covering
    assert result.security.masked_in_output == {"brn": 1, "account": 1}


def test_a_sensitive_field_covers_the_value_too(model):
    fields = [{**f, "sensitive": True} if f["name"] == "account" else f for f in FIELDS]
    result = extract(SAMPLE, fields)

    assert result.fields["account"].value == "110-***-******"
    assert result.fields["business_no"].value == BRN
