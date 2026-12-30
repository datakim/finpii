"""United States. Phone numbers are fictional 555-01xx ones; the rest are documentation examples or made up."""
import pytest

import finpii
from finpii import scan
from finpii.us import aba_checksum, vin_checksum


def found(text):
    return {(e.type, e.text): e.status.value for e in scan(text, country="us").entities}


@pytest.mark.parametrize("text, expected", [
    ("SSN: 219-09-9999", {("SSN", "219-09-9999"): "confirmed"}),
    ("SSN 219099999", {("SSN", "219099999"): "confirmed"}),
    ("219-09-9999", {("SSN", "219-09-9999"): "confirmed"}),
    ("219 09 9999", {("SSN", "219 09 9999"): "suspected"}),
    ("219099999", {}),
    ("SSN: 000-12-3456", {("SSN", "000-12-3456"): "suspected"}),
    ("666-12-3456", {}),
    ("SSN: ***-**-9999", {("SSN", "***-**-9999"): "suspected"}),
    ("Last four of your SSN: 9999", {("SSN", "9999"): "suspected"}),
    ("ITIN 912-70-1234", {("ITIN", "912-70-1234"): "confirmed"}),
    ("912-89-1234", {}),  # range not used for ITINs
    ("Driver's license number: D1234567", {("DRIVER_LICENSE", "D1234567"): "confirmed"}),
    ("Passport No. 123456789", {("PASSPORT", "123456789"): "confirmed"}),
    ("Medicare 1EG4-TE5-MK73", {("HEALTH_ID", "1EG4-TE5-MK73"): "confirmed"}),
    ("MRN: 00482913", {("HEALTH_ID", "00482913"): "confirmed"}),
    ("Routing number 021000021, account number 000123456789", {("ROUTING_NO", "021000021"): "confirmed", ("ACCOUNT", "000123456789"): "confirmed"}),
    ("Routing number 021000022", {("ROUTING_NO", "021000022"): "suspected"}),
    ("EIN 12-3456789", {("BUSINESS_NO", "12-3456789"): "confirmed"}),
    ("(212) 555-0142", {("PHONE", "(212) 555-0142"): "confirmed"}),
    ("+1 415-555-0123", {("PHONE", "+1 415-555-0123"): "confirmed"}),
    ("2125550142", {("PHONE", "2125550142"): "suspected"}),
    ("Call 1-800-555-0199 or 888-555-0100", {}),
    ("742 Evergreen Terrace, Springfield, IL 62704", {("ADDRESS", "742 Evergreen Terrace, Springfield, IL 62704"): "confirmed"}),
    ("350 5th Avenue, Apt 12B, New York, NY 10118-0110", {("ADDRESS", "350 5th Avenue, Apt 12B, New York, NY 10118-0110"): "confirmed"}),
    ("P.O. Box 1234, Austin, TX 78701", {("ADDRESS", "P.O. Box 1234, Austin, TX 78701"): "confirmed"}),
    ("742 Evergreen Terrace", {("ADDRESS", "742 Evergreen Terrace"): "suspected"}),
    ("VIN 1M8GDM9AXKP042788", {("VEHICLE", "1M8GDM9AXKP042788"): "confirmed"}),
    ("License plate: 7ABC123", {("VEHICLE", "7ABC123"): "confirmed"}),
    ("DOB: 03/25/1985", {("BIRTH_DATE", "03/25/1985"): "confirmed"}),
])
def test_identifiers(text, expected):
    assert found(text) == expected


@pytest.mark.parametrize("fact, key", [
    ("FICO score: 712", ("CREDIT_SCORE", "712")),
    ("Student loan balance of $38,400", ("LOAN", "$38,400")),
    ("401(k) balance: $85,000", ("ASSET", "$85,000")),
    ("Annual income $72,500", ("INCOME", "$72,500")),
    ("Filed for Chapter 13 bankruptcy", ("DEBT_RELIEF", "Filed for Chapter 13 bankruptcy")),
    ("Account was charged off", ("DELINQUENCY", "charged off")),
    ("Diagnosed with asthma", ("HEALTH", "asthma")),
])
def test_facts_need_a_person(fact, key):
    assert found(fact) == {key: "suspected"}
    assert found(f"Name: Emily Carter\n{fact}")[key] == "confirmed"


@pytest.mark.parametrize("text", [
    "Borrow up to $40,000 with a FICO score above 660",
    "Free shipping on orders over $35",
    "Section 314.2 of Title 16 was amended in 2021",
    "The fund returned 12.5% in 2025",
    "Part number 555-0142-9981 is in stock",
])
def test_general_text_is_not_personal(text):
    assert found(text) == {}


def test_loan_application():
    text = """Applicant: Emily Carter
SSN: 219-09-9999   DOB: 03/25/1985
Address: 742 Evergreen Terrace, Springfield, IL 62704
Cell: (217) 555-0142
Employer: Acme Tools
Annual income: $72,500. FICO 712. Missed 2 payments in 2024.
Our loans go up to $40,000."""
    r = scan(text, country="us")
    assert {(e.type, e.text) for e in r.confirmed} == {
        ("PERSON", "Emily Carter"), ("SSN", "219-09-9999"), ("BIRTH_DATE", "03/25/1985"), ("ADDRESS", "742 Evergreen Terrace, Springfield, IL 62704"),
        ("PHONE", "(217) 555-0142"), ("JOB", "Acme Tools"), ("INCOME", "$72,500"), ("CREDIT_SCORE", "712"), ("DELINQUENCY", "Missed 2 payments")}
    assert r.level == 1


def test_checksums():
    assert aba_checksum("021000021") and not aba_checksum("021000022") and not aba_checksum("000000000")
    assert vin_checksum("1M8GDM9AXKP042788") and not vin_checksum("1M8GDM9A1KP042788")


@pytest.mark.parametrize("text, type_, value", [
    ("Driver’s License Number: D1234567", "DRIVER_LICENSE", "D1234567"),
    (r'"passport\_number": "M12345678"', "PASSPORT", "M12345678"),
    ("Phone: +44 20 7946 0958", "PHONE", "+44 20 7946 0958"),
    ("Address: 742 Cedar Avenue", "ADDRESS", "742 Cedar Avenue"),
    ("residing at 610 Jacob Mountains, Apt. 602", "ADDRESS", "610 Jacob Mountains, Apt. 602"),
])
def test_notation_variants_are_confirmed(text, type_, value):
    found = {(e.type, e.text) for e in finpii.Scanner("us").scan(text).confirmed}
    assert (type_, value) in found


@pytest.mark.parametrize("text", [
    "[01/May/2023:00:01:56 +0000]", "balance +02500.00 deposit", "growth of +25.00 1000 points",
    "We hiked 12 Rocky Mountains trails", "Call our toll-free line at 1-800-123-4567",
])
def test_similar_text_is_not_reported(text):
    assert not [e for e in finpii.Scanner("us").scan(text).entities if e.type in ("PHONE", "ADDRESS")]


def test_unassigned_number_with_label_is_only_suspected():
    e, = [e for e in finpii.Scanner("us").scan("Phone Number: (123) 456-7890").entities if e.type == "PHONE"]
    assert e.status == "suspected"


@pytest.mark.parametrize("country", ["us", "uk", "sg"])
@pytest.mark.parametrize("tail", [",", ", loan pending", ".", ";", ""])
def test_credit_score_before_punctuation(country, tail):
    r = finpii.Scanner(country).scan(f"Name: John Carter, credit score: 742{tail}")
    assert "742" in [e.text for e in r.confirmed if e.type == "CREDIT_SCORE"]


def test_fico_model_version_is_not_the_score():
    r = scan("Name: John Carter, FICO 8 score: 742, active", country="us")
    assert [e.text for e in r.entities if e.type == "CREDIT_SCORE"] == ["742"]


@pytest.mark.parametrize("text, name, confirmed", [
    ("Name: CARTER, JOHN A. DOB 11/17/1963", "CARTER, JOHN A.", True), ("Patient name: Smith, Anna M. was seen", "Smith, Anna M.", True),
    ("Patient: O'BRIEN, MARY", "O'BRIEN, MARY", True), ("Name: ALENAZI, HALIMA", "ALENAZI, HALIMA", False), ("Name: John Carter, Texas", "John Carter", True),
])
def test_surname_first(text, name, confirmed):
    r = scan(text, country="us")
    assert [e.text for e in (r.confirmed if confirmed else r.suspected) if e.type == "PERSON"] == [name]


@pytest.mark.parametrize("text", ["Beneficiary: ACME, INC", "File name: Report, Annual", "Product name: Tea, Green"])
def test_comma_is_not_always_a_name(text):
    assert not scan(text, country="us").entities


@pytest.mark.parametrize("text, handle", [
    ("Customer John Smith, Venmo: @john-smith-9", "@john-smith-9"),
    ("Customer John Smith, Venmo @john-smith-9", "@john-smith-9"),
    ("Customer John Smith, Venmo username: john-smith-9", "john-smith-9"),
    ("Customer John Smith, Cash App $johnsmith9", "$johnsmith9"),
    ("Customer John Smith, CashApp: $johnsmith9", "$johnsmith9"),
    ("Customer John Smith, PayPal.Me/johnsmith9", "johnsmith9"),
    ("Customer John Smith, https://www.paypal.me/johnsmith9", "johnsmith9"),
])
def test_payment_app_names(text, handle):
    """Money can be sent to these names, so they are found like an account number (issue #20)."""
    assert [e.text for e in scan(text, country="us").confirmed if e.type == "ACCOUNT"] == [handle]


@pytest.mark.parametrize("text", [
    "Pay us on Venmo", "Pay us on Venmo today", "Venmo: not accepted", "Cash App $20 sign-up bonus",
    "We accept Cash App and PayPal", "See paypal.me for details",
])
def test_payment_app_mentions_stay_readable(text):
    assert not [e for e in scan(text, country="us").entities if e.type == "ACCOUNT"]


@pytest.mark.parametrize("text, handle", [
    ("Customer John Smith, Venmo: john-smith-9", "john-smith-9"), ("Customer John Smith, Venmo (@john-smith-9)", "@john-smith-9"),
    ("Customer John Smith, Venmo - @john-smith-9", "@john-smith-9"), ("Venmo me at @john-smith-9.", "@john-smith-9"),
    ("Venmo account: @john-smith-9", "@john-smith-9"), ("Customer John Smith, @john-smith-9 on Venmo", "@john-smith-9"),
    ("Venmo username: johnsmith", "johnsmith"), ("https://venmo.com/u/john-smith", "john-smith"), ("venmo.com/john-smith-9", "john-smith-9"),
    ('{"venmo": "@john-smith-9"}', "@john-smith-9"), ('{"venmo": "john-smith-9"}', "john-smith-9"),
    ("$cashtag: $johnsmith9", "$johnsmith9"), ("Cash App ($johnsmith9)", "$johnsmith9"), ("Cash App cashtag: $johnsmith", "$johnsmith"),
    ("https://cash.app/$johnsmith9", "$johnsmith9"), ('{"cash_app": "$johnsmith9"}', "$johnsmith9"),
    ("paypal.me/johnsmith9/25", "johnsmith9"), ("https://www.paypal.com/paypalme/johnsmith9", "johnsmith9"),
])
def test_payment_app_names_in_other_forms(text, handle):
    assert [e.text for e in scan(text, country="us").confirmed if e.type == "ACCOUNT"] == [handle]


@pytest.mark.parametrize("text", [
    "Venmo: available", "Venmo: Payments between friends", "Venmo: https://venmo.com", "Venmo: support@venmo.com", "Venmo username: required", "Venmo username: cannot be changed",
    "Follow Venmo @venmo", "https://venmo.com/about/fees", "venmo.com/legal", "https://cash.app/help", "Cash App $USD transfers",
    "Cash App: $AAPL and $TSLA stocks can be bought", "Cash App $5M settlement", "paypal.me/yourname", "Venmo:\nPayments due monthly",
])
def test_payment_app_general_text_stays_readable(text):
    assert not [e for e in scan(text, country="us").entities if e.type == "ACCOUNT"]
