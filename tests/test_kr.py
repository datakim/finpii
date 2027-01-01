"""All names and numbers are made up."""
import pytest

from finpii import Status, scan
from finpii.kr import business_checksum, luhn, rrn_checksum

C, S = Status.CONFIRMED, Status.SUSPECTED


def found(text):
    return {(e.type, e.text): e.status for e in scan(text).entities}


@pytest.mark.parametrize("text, expected", [
    ("주민번호 900101-1234568", {("RRN", "900101-1234568"): C}),
    ("９００１０１－１２３４５６８", {("RRN", "９００１０１－１２３４５６８"): C}),  # full-width
    ("외국인등록번호 900101-5234567", {("FRN", "900101-5234567"): C}),
    ("9001011234567", {("RRN", "9001011234567"): S}),  # no label and a wrong check digit
    ("901301-1234567 접수", {}),  # impossible date
    ("카드 4111-1111-1111-1111 유효기간 09/28 CVC 123",
     {("CARD", "4111-1111-1111-1111"): C, ("CARD_SECRET", "09/28"): C, ("CARD_SECRET", "123"): C}),
    ("국민은행 123456-01-234567", {("ACCOUNT", "123456-01-234567"): C}),
    ("카뱅 3333 01 1234567로 보내주세요", {("ACCOUNT", "3333 01 1234567"): C}),
    ("문의 123-456-789012", {("ACCOUNT", "123-456-789012"): S}),
    ("주문번호 123-456-789012", {("ORDER_NO", "123-456-789012"): C}),
    ("운전면허 11-22-333333-44", {("DRIVER_LICENSE", "11-22-333333-44"): C}),
    ("여권번호 M123A4567", {("PASSPORT", "M123A4567"): C}),
    ("연락처 010-1234-5678, +82 10-1234-5678", {("PHONE", "010-1234-5678"): C, ("PHONE", "+82 10-1234-5678"): C}),
    ("대표번호 1588-1234", {}),
    ("보험증권번호 L20231234567", {("INSURANCE", "L20231234567"): C}),
    ("고객번호 C00918273", {("CUSTOMER_ID", "C00918273"): C}),
    ("사업자등록번호 220-81-62517", {("BUSINESS_NO", "220-81-62517"): C}),
    ("비밀번호: abc123!", {("SECRET", "abc123!"): C}),
    ("접속 IP 192.168.0.10, 버전 1.2.3.4", {("IP", "192.168.0.10"): C}),
    ("생년월일: 1985년 3월 2일, 상담일: 2024년 3월 2일", {("BIRTH_DATE", "1985년 3월 2일"): C}),
    ("서울특별시 강남구 테헤란로 152, 101동 1203호", {("ADDRESS", "서울특별시 강남구 테헤란로 152, 101동 1203호"): C}),
    ("예금주: 박서연", {("PERSON", "박서연"): C}),
    ("김민수 고객님께 안내드립니다", {("PERSON", "김민수"): C}),
])
def test_identifiers(text, expected):
    assert found(text) == expected


@pytest.mark.parametrize("fact, kind, value", [
    ("신용점수 742점", "CREDIT_SCORE", "742점"),
    ("신용등급은 4등급", "CREDIT_SCORE", "4등급"),
    ("주택담보대출 잔액 2억 3천만원", "LOAN", "2억 3천만원"),
    ("최근 3개월 연체 2회", "DELINQUENCY", "연체 2회"),
    ("신용불량 등록 해제됨", "DELINQUENCY", "신용불량 등록"),
    ("연소득 5,400만원", "INCOME", "5,400만원"),
    ("평가금액 1억 2천만원", "ASSET", "1억 2천만원"),
    ("개인회생 신청 이력 있음", "DEBT_RELIEF", "개인회생 신청"),
    ("지방세 체납 중", "TAX_ARREARS", "지방세 체납 중"),
    ("보험금 350만원 지급", "INSURANCE", "350만원"),
    ("당뇨병 진단 이력", "HEALTH", "당뇨병 진단"),
    ("직장명: 한빛물산", "JOB", "한빛물산"),
])
def test_facts_need_a_person_to_be_confirmed(fact, kind, value):
    assert found(fact) == {(kind, value): S}
    assert found(f"성명: 김민수\n{fact}")[(kind, value)] is C


@pytest.mark.parametrize("text", [
    "신용점수 700점 이상 고객 대상 상품입니다",
    "신용대출 최대 5천만원까지 가능합니다",
    "연소득 3,000만원 이하인 경우 우대금리를 적용합니다",
    "고객 이용 약관과 이자율 안내",
    "담당자 변경 안내와 신청인 정보 확인",
    "2024년 매출은 1,200억원으로 전년 대비 5% 늘었습니다",
    "이사회는 정기 총회 안건을 심의했다",
])
def test_general_text_is_not_personal(text):
    assert found(text) == {}


def test_general_condition_near_a_person_is_only_suspected():
    assert found("김민수님, 신용점수 700점 이상이면 신청할 수 있습니다")[("CREDIT_SCORE", "700점")] is S


def test_confirmed_name_is_found_elsewhere_in_the_document():
    spans = [e.text for e in scan("예금주: 박서연\n오늘 박서연이 방문함").entities]
    assert spans == ["박서연", "박서연"]


def test_checksums():
    assert rrn_checksum("9001011234568") and not rrn_checksum("9001011234567")
    assert luhn("4111111111111111") and not luhn("4111111111111112")
    assert business_checksum("2208162517") and not business_checksum("2208162518")


@pytest.mark.parametrize("name", ["김민수", "이서준", "박지우", "최예은", "정하윤", "강도현", "남궁민수", "나지웅"])
@pytest.mark.parametrize("form", ["성명: {}", "고객명 : {}", "예금주 {}입니다", "{}님께서", "{} 고객님", "계약자 {}은(는)", "{}(010-1234-5678)", "대리인인 {}에게"])
def test_names_in_common_forms(name, form):
    assert found(form.format(name)).get(("PERSON", name)) is C


@pytest.mark.parametrize("josa", ["", "은", "을", "로", "입니다", ".", ")", "\n", "이며,"])
@pytest.mark.parametrize("value, kind", [("010-1234-5678", "PHONE"), ("900101-1234568", "RRN"), ("test@example.com", "EMAIL"), ("4111-1111-1111-1111", "CARD")])
def test_numbers_followed_by_particles(value, kind, josa):
    assert found(value + josa).get((kind, value)) is C


def test_loan_counselling_record():
    text = """[상담 기록] 2026-12-20 14:30 상담원 정하윤
고객 김민수(850302-1234567)님이 신용대출 문의. 현재 KCB 점수 812점, 연소득 6,200만원으로 확인.
기존 주택담보대출 잔액 1억 8천만원, 최근 연체 이력 없음. 2년 전 개인회생 신청했으나 기각.
재직 회사: 한빛물산. 안내 상품은 최대 5천만원까지 가능하며 금리는 연 5.2%부터."""
    r = scan(text)
    got = {(e.type, e.text) for e in r.confirmed}
    assert got == {("PERSON", "정하윤"), ("PERSON", "김민수"), ("RRN", "850302-1234567"), ("CREDIT_SCORE", "812점"), ("INCOME", "6,200만원"),
                   ("LOAN", "1억 8천만원"), ("DEBT_RELIEF", "개인회생 신청"), ("JOB", "한빛물산")}
    assert "최대 5천만원" in r.redact()


def test_punctuation_after_address_and_plate():
    from finpii import scan
    for text, kind in (("주소: 세종대로 110, 3층", "ADDRESS"), ("주소: 세종대로 110.", "ADDRESS"), ("차량 12가 3456, 흰색", "VEHICLE")):
        assert kind in [e.type for e in scan(text).entities], text


@pytest.mark.parametrize("text, holding", [
    ("고객 박서연 주식 삼성전자 100주", "삼성전자 100주"),
    ("고객 박서연 주식: ABC 1,200 주", "ABC 1,200 주"),
    ("고객 박서연 삼성전자 100주 보유", "삼성전자 100주"),
    ("고객 박서연 보유 주식은 삼성전자 100주", "삼성전자 100주"),
])
def test_stock_holding(text, holding):
    assert found(text)["ASSET", holding] == C


@pytest.mark.parametrize("text", [
    "주식 삼성전자 100주를 사면",
    "고객 박서연입니다. 주식 삼성전자 100주",
    "고객 박서연 주식 투자 12주차",
    "고객 박서연 주식 삼성전자 100주를 사면",
])
def test_general_stock_text(text):
    assert not any(kind == "ASSET" for kind, _ in found(text))


@pytest.mark.parametrize("label, amount, kind", [
    ("외화예금", "12,000달러", "ASSET"),
    ("외화예금", "USD 12,000", "ASSET"),
    ("예금", "$12,000", "ASSET"),
    ("예금 잔액:", "EUR 1,234.56", "ASSET"),
    ("적금", "¥50000", "ASSET"),
    ("예금", "350 USD", "ASSET"),
    ("대출", "3,000 유로", "LOAN"),
    ("외화대출 잔액", "JPY 500,000", "LOAN"),
    ("대출금은", "€250.50", "LOAN"),
    ("대출", "5000엔", "LOAN"),
])
def test_foreign_deposits_and_loans(label, amount, kind):
    assert found(f"고객 박서연 {label} {amount} 보유")[kind, amount] == C


@pytest.mark.parametrize("text", [
    "환율은 USD 1,300원",
    "고객 박서연 예금 환율은 USD 1,300원",
    "고객 박서연 예금 USD 1,300원",
    "고객 박서연 예금 5,000엔진",
    "고객 박서연 대출 USD 1,23",
    "고객 박서연 대출 200 USDT",
    "고객 박서연 예금주 USD 123",
])
def test_unrelated_currency_text(text):
    assert not any(kind in {"ASSET", "LOAN"} for kind, _ in found(text))
