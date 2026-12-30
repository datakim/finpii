"""Values that were missed or wrongly marked up to 0.7.4. All names and numbers are made up."""
import time

import pytest

from finpii import scan


def found(text, country, kind):
    return [e.text for e in scan(text, country=country).entities if e.type == kind]


@pytest.mark.parametrize("country, kind, text, values", [
    # dates of birth
    ("kr", "BIRTH_DATE", "고객명: 박서연, 생년월일: 900305, 연락처: 010-1234-5678", ["900305"]),
    ("kr", "BIRTH_DATE", "고객 박서연, 생년월일 020615", ["020615"]),
    ("kr", "BIRTH_DATE", "생 년 월 일 : 851231", ["851231"]),
    ("kr", "BIRTH_DATE", "고객 박서연, 주민번호 앞자리 900305", ["900305"]),
    ("kr", "BIRTH_DATE", "고객 박서연(90년생) 상담", ["90년생"]),
    ("us", "BIRTH_DATE", "John Carter, DOB 04031985", ["04031985"]),
    ("us", "BIRTH_DATE", "John Carter, DOB: 1985/04/03", ["1985/04/03"]),
    ("us", "BIRTH_DATE", "John Carter, birthday April 3, 1985", ["April 3, 1985"]),
    # names
    ("kr", "PERSON", "고객명: 박 서 연", ["박 서 연"]),
    ("kr", "PERSON", "성    명 : 김  민  수", ["김  민  수"]),
    ("kr", "PERSON", "이름: 김 민수", ["김 민수"]),
    ("kr", "PERSON", "고객 김 민 수 님", ["김 민 수"]),
    ("us", "PERSON", "Customer: José García", ["José García"]),
    ("us", "PERSON", "José García called about his loan", ["José García"]),
    ("uk", "PERSON", "Customer: Zoë Müller", ["Zoë Müller"]),
    ("uk", "PERSON", "Customer: Siobhán Ní Bhriain", ["Siobhán Ní Bhriain"]),
    ("uk", "PERSON", "Customer: Owain ap Rhys", ["Owain ap Rhys"]),
    # credit scores
    ("kr", "CREDIT_SCORE", "고객 박서연 신용점수 1,000점", ["1,000점"]),
    ("kr", "CREDIT_SCORE", "고객 박서연 신용점수가 742점에서 680점으로 하락", ["742점", "680점"]),
    ("kr", "CREDIT_SCORE", "고객 박서연 NICE 742 KCB 801", ["742", "801"]),
    ("us", "CREDIT_SCORE", "Customer John Carter, credit score dropped from 742 to 680", ["742", "680"]),
    ("us", "CREDIT_SCORE", "Customer John Carter, credit score 742, down from 780", ["742", "780"]),
    ("sg", "CREDIT_SCORE", "Customer: Tan Wei Ming, CBS risk grade: HH", ["HH"]),
    # money and debt
    ("us", "INCOME", "Customer John Carter makes $85k per year", ["$85k"]),
    ("uk", "INCOME", "Customer John Carter earns £45,000 a year", ["£45,000"]),
    ("kr", "INCOME", "고객 박서연 연봉 오천만원", ["오천만원"]),
    ("kr", "INCOME", "고객 박서연 연봉이 5천만원에서 6천만원으로 인상", ["5천만원", "6천만원"]),
    ("us", "INCOME", "Customer John Smith, salary raised from $85,000 to $95,000", ["$85,000", "$95,000"]),
    ("us", "INCOME", "Customer John Smith, annual income $95,000, up from $85,000", ["$95,000", "$85,000"]),
    ("us", "ASSET", "Client name: John Carter. Account number 000123456789, balance $18,250", ["$18,250"]),
    ("us", "LOAN", "Customer John Carter owes $85,000", ["$85,000"]),
    ("uk", "LOAN", "John Carter, credit limit £5,000", ["£5,000"]),
    ("kr", "LOAN", "고객 박서연 DSR 43%, 한도 500만원", ["43%", "500만원"]),
    ("kr", "ASSET", "고객 박서연 전세보증금 3억", ["3억"]),
    ("kr", "ASSET", "고객 박서연 잔액 1,234,567원", ["1,234,567원"]),
    ("kr", "ASSET", "고객 박서연 현재 잔액은 약 120만원", ["120만원"]),
    ("kr", "ASSET", "고객 박서연 포인트 잔액 1,000원", ["1,000원"]),
    ("kr", "DELINQUENCY", "고객 박서연 3개월째 이자를 못 냄", ["3개월째 이자를 못 냄"]),
    # numbers
    ("us", "CARD_SECRET", "John Carter, card 4111 1111 1111 1111 exp 12/27", ["12/27"]),
    ("us", "ACCOUNT", "John Carter, routing 021000021, account 123456789", ["123456789"]),
    ("us", "DRIVER_LICENSE", "John Carter, driver's license CA D1234567", ["CA D1234567"]),
    ("sg", "PHONE", "Customer: Tan Wei Ming, mobile (65) 9123-4567, home 6234 5678", ["(65) 9123-4567", "6234 5678"]),
    # health
    ("kr", "HEALTH", "고객 박서연 당뇨 있음", ["당뇨"]),
    ("us", "HEALTH", "John Carter has type 2 diabetes", ["type 2 diabetes"]),
])
def test_found(country, kind, text, values):
    assert found(text, country, kind) == values


@pytest.mark.parametrize("country, text", [
    ("kr", "생년월일 901345"), ("kr", "90년생 고객 대상 이벤트"), ("kr", "신용점수 1,000점 만점 기준입니다."), ("kr", "신용점수는 300점에서 900점 사이입니다"),
    ("kr", "이 용 안 내"), ("kr", "고객 이 용 안 내"), ("kr", "고객 이 용한 서비스"), ("kr", "카드 한도 500만원 상품입니다"), ("kr", "DSR 40% 규제가 적용됩니다"),
    ("kr", "전세보증금 3억 이하 주택"), ("kr", "포인트 잔액 1,000원 이상부터 사용"), ("kr", "잔액 1,000원 이상부터 출금 가능"), ("kr", "마일리지 잔액 1,000원부터 사용할 수 있습니다"), ("kr", "최소 잔액 10만원 이상"), ("kr", "이자를 3개월 미납하면 연체이자가 부과됩니다"), ("kr", "당뇨가 있는 고객도 가입 가능합니다"),
    ("us", "A borrower who earns $85,000 a year may qualify."), ("us", "The company makes $85k per year"), ("us", "This account earns $50 in interest"),
    ("uk", "Applicants who earn £45,000 a year may apply"), ("us", "FICO scores range from 300 to 850"), ("us", "The average credit score rose from 700 to 715"),
    ("us", "If your credit score dropped from 742 to 680, call us"), ("us", "Chapter 7 of the manual"), ("us", "Minimum balance $1,500 required"),
    ("us", "He has 10 years exp 12/27"), ("us", "Credit limit up to $5,000"), ("us", "Customer: Acme Trading"), ("us", "Patients who have diabetes may apply"),
    ("kr", "평균 연봉이 5천만원에서 6천만원으로 올랐다"), ("us", "Median income rose from $60,000 to $65,000"),
    ("sg", "The CBS risk grade ranges from AA to HH"),
])
def test_general_text_stays_readable(country, text):
    assert scan(text, country=country).redact() == text


def test_savings_of_a_borrower_are_not_a_debt():
    assert found("Customer John Carter, a borrower with $85,000 in savings", "us", "LOAN") == []


def test_a_fee_after_the_word_balance_is_not_a_balance():
    assert found("고객 박서연 잔액 부족으로 수수료 500원 발생", "kr", "ASSET") == []


@pytest.mark.parametrize("text", ["고객 박서연 연봉 5천만원에서 6천만원 사이", "고객 박서연 연봉 5,000만원에서 6,000만원 이하 대상"])
def test_end_of_an_income_range_is_not_a_change(text):
    assert len(found(text, "kr", "INCOME")) == 1


def test_long_text_stays_fast():
    start = time.perf_counter()
    for text in ("성명: 김 민 " * 6000, "일이삼사오" * 8000, "고객 박서연 한도 " * 5000, "이자 3개월 " * 8000, "성" + " " * 40000):
        scan(text)
    for text in ("John Carter earns " * 5000, "credit score 742 dropped from " * 4000, "credit limit " * 8000, "José García " * 5000, "balance $1" * 8000):
        scan(text, country="us")
    assert time.perf_counter() - start < 30


@pytest.mark.parametrize("text", [
    "license plate: 7ABC123", "license plate 7ABC123", "license plate number 7ABC123", "plate number 7ABC123", "vehicle registration 7ABC123", "vehicle registration: 7ABC123",
    "plate#: 7ABC123", "plate no. 7ABC123", "license_plate: 7ABC123", "license plate ABC 1234",
])
def test_us_license_plates(text):
    assert [e.type for e in scan(f"Customer John Smith, {text}", country="us").entities] == ["PERSON", "VEHICLE"]


@pytest.mark.parametrize("text", [
    "license plate holder", "license plate fees", "Course registration 2025", "Registration 2025 opens in May", "company registration 04123456", "Event registration: 1234 5678",
    "steel plate 1234", "steel plate A36 500", "vehicle registration 2025 renewal", "vehicle registration 2025 CA fees", "SEC registration 333-1234", "Plate 12 of the atlas",
])
def test_text_that_is_not_a_license_plate(text):
    assert not scan(text, country="us").entities
