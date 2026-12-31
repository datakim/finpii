"""Rules for the United States."""
from __future__ import annotations

import re

from .common import NUM_L, NUM_R, SEP, always, digits
from .english import english_rules, labelled
from .rules import Context, Rule


def aba_checksum(d: str) -> bool:
    """Check digit of a bank routing number (weights 3, 7, 1)."""
    return any(c != "0" for c in d) and sum(int(c) * w for c, w in zip(d, (3, 7, 1) * 3)) % 10 == 0


def vin_checksum(vin: str) -> bool:
    """Check digit in the ninth position of a North American VIN."""
    values = dict(zip("ABCDEFGHJKLMNPRSTUVWXYZ", (1, 2, 3, 4, 5, 6, 7, 8, 1, 2, 3, 4, 5, 7, 9, 2, 3, 4, 5, 6, 7, 8, 9)))
    total = sum((int(c) if c.isdigit() else values[c]) * w for c, w in zip(vin, (8, 7, 6, 5, 4, 3, 2, 10, 0, 9, 8, 7, 6, 5, 4, 3, 2)))
    return "0123456789X"[total % 11] == vin[8]


_TAX_LABEL = r"\bSSN\b|social security|\bITIN\b|taxpayer id|\bTIN\b"
_ssn_label = labelled(_TAX_LABEL)
_ein_label = labelled(r"\bEIN\b|employer id|\bFEIN\b|tax id", 35)
_phone_label = labelled(r"tel|phone|mobile|cell|contact|call|text|fax", 20)
_mbi_label = labelled(r"medicare|\bMBI\b")
_address_label = labelled(r"address|resid(?:es?|ing) at|lives? at|home:", 25)
_vin_label = labelled(r"\bVIN\b|vehicle id")
_TOLL_FREE = {"800", "833", "844", "855", "866", "877", "888", "900"}


def _ssn(m: re.Match, c: Context):
    d = digits(m.group())
    if d[0] == "9" or d[:3] in ("000", "666") or d[3:5] == "00" or d[5:] == "0000":
        # Numbers starting with 9 are left to the ITIN rule. The others are never issued.
        return (False, "labelled as an SSN but this number is never issued") if _ssn_label(c) and not _itin_range(d) else None
    if _ssn_label(c):
        return True, "labelled as a Social Security number"
    if "-" in m.group():
        return True, "Social Security number format"
    return (False, "looks like a Social Security number") if " " in m.group() else None


def _itin_range(d: str) -> bool:
    return d[0] == "9" and (50 <= int(d[3:5]) <= 65 or 70 <= int(d[3:5]) <= 88 or int(d[3:5]) in (90, 91, 92, 94, 95, 96, 97, 98, 99))


def _itin(m: re.Match, c: Context):
    if _itin_range(digits(m.group())) and ("-" in m.group() or _ssn_label(c)):
        return True, "ITIN format"
    return None


def _phone(m: re.Match, c: Context):
    d = digits(m.group())[-10:]
    if d[:3] in _TOLL_FREE:
        return None
    if d[0] in "01" or d[3] in "01" or d[1:3] == "11" or d[4:6] == "11":
        # These numbers are never assigned. Kept only with a label, as a possible typo.
        return (False, "labelled as a phone number but not a valid US number") if _phone_label(c) else None
    if m.group().isdigit():
        return (True, "labelled as a phone number") if _phone_label(c) else (False, "ten digits like a phone number")
    return True, "US phone number format"


def _street(m: re.Match, c: Context):
    if _address_label(c):
        return True, "labelled as an address"
    return False, "street address without a ZIP code"


def _mbi(m: re.Match, c: Context):
    if _mbi_label(c) or "-" in m.group():
        return True, "Medicare Beneficiary Identifier format"
    return False, "looks like a Medicare Beneficiary Identifier"


def _vin(m: re.Match, c: Context):
    if vin_checksum(m.group()):
        return True, "VIN format and check digit match"
    return (True, "labelled as a VIN (check digit does not match)") if _vin_label(c) else None


def _routing(m: re.Match, c: Context):
    if aba_checksum(m.group("v")):
        return True, "routing number with a matching check digit"
    return False, "labelled as a routing number but the check digit does not match"


_VENMO = r"[A-Za-z\d][\w-]{3,29}(?<!-)(?![\w@-])"
_CASHTAG = r"[A-Za-z][\w-]{0,19}(?<!-)(?![\w$-])"
_TICKER = r"(?-i:[A-Z]{1,5})(?![\w-])"  # $USD and $AAPL are a currency and a stock, not a cashtag
_PAY_LABEL = r"(?:[\s_]?(?:username|user name|handle|id|account|cashtag|tag|name))?"
_PAY_GAP = r"""[\s"'*:=(>|–-]{1,6}(?:(?:me |us )?(?:is|at) )?["'*(]{0,2}"""
_NO_VALUE = r"(?:required|optional|none|cannot|verification|verified|unknown|invalid|missing|pending|your|enter|not|must|please)\b"

_STATE = (r"(?:A[KLRZ]|C[AOT]|D[CE]|FL|GA|HI|I[ADLN]|K[SY]|LA|M[ADEINOST]|N[CDEHJMVY]|O[HKR]|PA|PR|RI|S[CD]|T[NX]|UT|V[AT]|W[AIVY]|"
          r"Alabama|Alaska|Arizona|Arkansas|California|Colorado|Connecticut|Delaware|Florida|Georgia|Hawaii|Idaho|Illinois|Indiana|Iowa|Kansas|Kentucky|Louisiana|Maine|"
          r"Maryland|Massachusetts|Michigan|Minnesota|Mississippi|Missouri|Montana|Nebraska|Nevada|New Hampshire|New Jersey|New Mexico|New York|North Carolina|North Dakota|"
          r"Ohio|Oklahoma|Oregon|Pennsylvania|Rhode Island|South Carolina|South Dakota|Tennessee|Texas|Utah|Vermont|Virginia|Washington|West Virginia|Wisconsin|Wyoming)")
_SUFFIX = (r"(?:Street|St|Avenue|Ave|Boulevard|Blvd|Road|Rd|Drive|Dr|Lane|Ln|Court|Ct|Place|Pl|Way|Terrace|Ter|Circle|Cir|Parkway|Pkwy|Highway|Hwy|Square|Sq|Trail|Trl|Loop|Plaza|Alley)")
# USPS suffixes that are also ordinary words. Used only with an address label or a unit number.
_RARE_SUFFIX = (r"(?:Bridge|Brook|Burg|Bypass|Canyon|Cape|Center|Cliffs?|Club|Common|Corners?|Course|Cove|Creek|Crescent|Crest|Crossing|Crossroad|Dale|Dam|Divide|Estates?|"
                r"Expressway|Extensions?|Falls?|Ferry|Fields?|Flats?|Fords?|Forest|Forges?|Forks?|Fort|Freeway|Gardens?|Gateway|Glens?|Greens?|Groves?|Harbors?|Haven|Heights|Hills?|"
                r"Hollow|Inlet|Islands?|Isle|Junctions?|Keys?|Knolls?|Lakes?|Landing|Light|Lights|Loaf|Locks?|Lodge|Mall|Manors?|Meadows?|Mews|Mills?|Mission|Motorway|Mountains?|Neck|"
                r"Orchard|Oval|Overpass|Parks?|Parkways|Pass|Passage|Path|Pike|Pines?|Plains?|Points?|Ports?|Prairie|Radial|Ramp|Ranch|Rapids?|Rest|Ridges?|River|Row|Run|Shoals?|"
                r"Shores?|Springs?|Spurs?|Station|Stravenue|Stream|Summit|Throughway|Trace|Track|Trafficway|Tunnel|Turnpike|Underpass|Unions?|Valleys?|Via|Viaduct|Views?|Villages?|"
                r"Ville|Vista|Walks?|Wall|Wells?)")
_STREET = r"(?<![A-Za-z\d.,$-])\d{1,6}[A-Z]?\s(?:(?:[NSEW]|NE|NW|SE|SW)\.?\s)?(?:(?:[A-Z][A-Za-z'.]{0,20}|\d{1,3}(?:st|nd|rd|th))\s){1,4}"
_HOUSE = rf"{_STREET}{_SUFFIX}(?![A-Za-z])\.?"
_HOUSE_RARE = rf"{_STREET}{_RARE_SUFFIX}(?![A-Za-z])"
_UNIT = r"(?:,?\s(?:Apt|Apartment|Suite|Ste|Unit|Floor|Fl|#)\.?\s?#?[A-Z\d-]{1,6})?"
_CITY = rf"(?:[A-Z][A-Za-z'.]{{0,20}}[ ]){{0,3}}[A-Z][A-Za-z'.]{{0,20}},?\s{_STATE},?\s\d{{5}}(?:-\d{{4}})?(?!\d)"

_NOT_STREET = re.compile(r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec|Social|Number|Phone|Email)\b")

RULES: tuple[Rule, ...] = (
    *english_rules(r"US\$|USD|\$", r"USD|dollars"),
    Rule("SSN", re.compile(rf"{NUM_L}\d{{3}}([- ]?)\d{{2}}\1\d{{4}}{NUM_R}"), _ssn, 100),
    Rule("SSN", re.compile(r"(?<![A-Za-z\d*])[*Xx]{3}-?[*Xx]{2}-?\d{4}(?!\d)"), lambda m, c: (False, "partly masked Social Security number"), 99),
    Rule("SSN", re.compile(rf"(?:last (?:4|four)(?: digits)?(?: of)?(?: (?:your|the|my|his|her))? (?:SSN|social security number)|(?:SSN|social security number)(?:,? ending(?: in)?|,? last (?:4|four)(?: digits)?)){SEP}(?P<v>\d{{4}})(?!\d)", re.I),
         lambda m, c: (False, "last four digits of a Social Security number"), 99),
    Rule("ITIN", re.compile(rf"{NUM_L}9\d{{2}}([- ]?)\d{{2}}\1\d{{4}}{NUM_R}"), _itin, 101),
    Rule("DRIVER_LICENSE", re.compile(r"(?<![A-Za-z] )(?<![A-Za-z])licen[sc]e[\s_]?(?:number|no\.?|#)(?: for [a-z ]{4,30})?" + SEP + r"(?P<v>(?=[A-Z-]{0,3}\d)[A-Z\d][A-Z\d-]{5,18}[A-Z\d])(?![A-Za-z\d])", re.I),
         lambda m, c: (False, "labelled as a licence number"), 50),
    Rule("DRIVER_LICENSE", re.compile(
        r"(?:driver['’]?s?[\s_\\]*licen[sc]e|state id(?:entification)?|\bDL\b)(?: card)?[\s_\\]*(?:numbers?|no\.?|#)?" + SEP + r"(?P<v>(?=[A-Z-]{0,3}\d)[A-Z\d][A-Z\d-]{4,18}[A-Z\d])(?![A-Za-z\d])", re.I),
         always("labelled as a driver's license or state ID"), 98),
    Rule("PASSPORT", re.compile(r"passport[\s_\\]*(?:number|no\.?|#)?" + SEP + r"(?P<v>[A-Z]?\d{8,9}|[A-Z]{2}\d{6,7})(?![A-Za-z\d])", re.I), always("labelled as a passport number"), 98),
    Rule("HEALTH_ID", re.compile(
        r"(?<![A-Za-z\d])[1-9][AC-HJKMNP-RT-Y][AC-HJKMNP-RT-Y\d]\d-?[AC-HJKMNP-RT-Y][AC-HJKMNP-RT-Y\d]\d-?[AC-HJKMNP-RT-Y]{2}\d{2}(?![A-Za-z\d])"), _mbi, 98),
    Rule("HEALTH_ID", re.compile(r"(?:\bMRN\b|(?:medical record|health plan|patient)[\s_]?(?:number|no\.?|id|#))" + SEP + r"(?P<v>(?=[A-Z-]{0,6}\d)[A-Z\d][A-Z\d-]{3,18}[A-Z\d])(?![A-Za-z\d])", re.I),
         always("labelled as a medical record or health plan number"), 97),
    Rule("ACCOUNT", re.compile(r"(?<![A-Za-z])(?:account|acct)\.?[\s_]?(?:number|no\.?|#)" + SEP + r"(?P<v>\d(?:-?\d){5,16})(?![\d*]|[ -]\d)", re.I), always("labelled as a bank account number"), 89),
    # Payment app names (Venmo, Cash App, PayPal.Me). Money can be sent to them, so they work like an account number.
    # A Venmo name needs its @, a label or a digit, and a Cash App name its $, so "Pay us on Venmo" and "Venmo: available" stay readable.
    Rule("ACCOUNT", re.compile(rf"(?<![A-Za-z])venmo{_PAY_LABEL}{_PAY_GAP}(?P<v>@(?!venmo\b){_VENMO})", re.I), always("labelled as a Venmo name"), 89),
    Rule("ACCOUNT", re.compile(rf"(?<![\w@.])(?P<v>@{_VENMO})\s(?:on|via|in|through)\svenmo\b", re.I), always("labelled as a Venmo name"), 89),
    Rule("ACCOUNT", re.compile(rf"(?<![A-Za-z])venmo[\s_]?(?:username|user name|handle|id)[\"']?\s?[:=]\s?[\"']?(?P<v>(?!{_NO_VALUE}){_VENMO})", re.I), always("labelled as a Venmo name"), 89),
    Rule("ACCOUNT", re.compile(rf"(?<![A-Za-z])venmo(?:[\s_]?account)?[\"']?\s?[:=]\s?[\"']?(?P<v>(?=[A-Za-z][A-Za-z_-]*\d){_VENMO})", re.I), always("labelled as a Venmo name"), 89),
    Rule("ACCOUNT", re.compile(rf"\bvenmo\.com/u/(?P<v>{_VENMO})", re.I), always("Venmo link"), 89),
    Rule("ACCOUNT", re.compile(rf"\bvenmo\.com/(?P<v>(?=[A-Za-z][A-Za-z_-]*\d){_VENMO})", re.I), always("Venmo link"), 89),
    Rule("ACCOUNT", re.compile(rf"(?<![A-Za-z])(?:cash[\s_-]?app{_PAY_LABEL}|cashtag){_PAY_GAP}(?P<v>\$(?!{_TICKER}){_CASHTAG})", re.I), always("labelled as a Cash App name"), 89),
    Rule("ACCOUNT", re.compile(rf"\bcash\.app/(?P<v>\${_CASHTAG})", re.I), always("Cash App link"), 89),
    Rule("ACCOUNT", re.compile(rf"\b(?:paypal\.me|paypal\.com/paypalme)/(?P<v>(?!(?:your|my|user)[\s_-]?(?:name)?\b)[A-Za-z\d]{{1,20}})(?![\w-])", re.I), always("PayPal.Me link"), 89),
    Rule("ROUTING_NO", re.compile(r"(?:routing|\bABA\b|\bRTN\b)(?:[\s_]?transit)?[\s_]?(?:number|no\.?|#)?" + SEP + r"(?P<v>\d{9})(?!\d)", re.I), _routing, 102),
    Rule("BUSINESS_NO", re.compile(rf"{NUM_L}\d{{2}}-\d{{7}}{NUM_R}"), lambda m, c: (True, "labelled as an EIN") if _ein_label(c) else None, 88),
    Rule("BUSINESS_NO", re.compile(r"(?i:(?<![A-Za-z])tax(?:payer)?[\s_]?id(?:entification)?(?:[\s_]?(?:number|no\.?|#))?(?: (?:for|of)(?: [\w&'.]+){1,5} is)?)" + SEP + r"(?P<v>[A-Z]?\d{8,9}|\d{2,3}-\d{2,3}-\d{3,4}|\d{2}-\d{6,8})(?![\w-])"),
         always("labelled as a tax ID"), 87),
    Rule("PHONE", re.compile(r"(?<![\dA-Za-z.])(?<!\d-)(?:\+?1[-. ]?)?(?:\([2-9]\d{2}\)\s?|[2-9]\d{2}[-. ]?)[2-9]\d{2}[-. ]?\d{4}(?![\dA-Za-z])(?!-\d)"), _phone, 80),
    Rule("PHONE", re.compile(r"(?<![\dA-Za-z+])\+(?!\d+\.\d\d\s)(?!1[-. (\d])[2-9]\d{0,2}[-. ]?(?:\(0?\d{1,4}\)[-. ]?)?\d{1,4}(?:[-. ]?\d{2,4}){1,4}(?![\dA-Za-z])(?!\.\d)"),
         lambda m, c: (True, "international phone number format") if 8 <= len(digits(m.group())) <= 15 else None, 79),
    Rule("PHONE", re.compile(r"(?<![\dA-Za-z.+])(?<!\d-)(?:\+?1[-. ])?\(?\d{3}\)?[-. ]\d{3}[-. ]\d{4}(?![\dA-Za-z])(?!-\d)"), _phone, 79),
    Rule("ADDRESS", re.compile(rf"{_HOUSE}{_UNIT},?\s{_CITY}"), always("street address with a state and ZIP code"), 60),
    Rule("ADDRESS", re.compile(rf"(?:P\.?\s?O\.?\s)Box\s\d{{1,6}},?\s{_CITY}", re.I), always("PO box with a state and ZIP code"), 60),
    Rule("ADDRESS", re.compile(rf"{_HOUSE}{_UNIT}"), _street, 30),
    Rule("ADDRESS", re.compile(rf"{_HOUSE_RARE}(?P<unit>{_UNIT})"), lambda m, c: _street(m, c) if m.group("unit") or _address_label(c) or re.match(r"\d{3}", m.group()) and re.match(r"\s*(?:[,<\"|]|$)", c.after(4)) else None, 29),
    Rule("ADDRESS", re.compile(r"(?i:(?:street[\s_\\]*|mailing |home |billing |shipping |postal |residential )?address|resid(?:es?|ing) at|lives? at)[\"'*]{0,3}(?:\s?[:=>][*\"'\s>]{0,6}|\s(?:is |of |at )?)(?P<v>\d{1,6}[A-Z]?,?[ ][A-ZÀ-ÖØ-Þ][\w'’.À-ÿ-]{1,24}(?:[ ][A-ZÀ-ÖØ-Þ][\w'’.À-ÿ-]{1,24}){0,4}(?:,\s(?:Apt|Suite|Unit|Apartment|Appartamento|Apartado)\.?\s\w{1,6})?)"),
         lambda m, c: None if _NOT_STREET.search(m.group("v")) else (True, "labelled as an address"), 28),
    Rule("VEHICLE", re.compile(r"(?<![A-Za-z\d])(?=[A-Z\d]{0,16}[A-Z])[A-HJ-NPR-Z\d]{8}[\dX][A-HJ-NPR-Z\d]{8}(?![A-Za-z\d])"), _vin, 65),
    Rule("VEHICLE", re.compile(r"(?<![A-Za-z])(?:plate|vehicle registration)[\s_]?(?:number|no\.?|#)?\s?(?:is\s|[:=]\s?)(?P<v>(?-i:(?=[A-Z -]{0,6}\d)[A-Z\d]{1,4}[ -]?[A-Z\d]{2,4}))(?![A-Za-z\d])", re.I), always("labelled as a license plate"), 65),
    # Without a colon the label must be clear and the value needs both letters and digits: not 'steel plate 1234' or 'vehicle registration 2025'.
    Rule("VEHICLE", re.compile(r"(?<![A-Za-z])(?:license plate|plate(?=[\s_]?(?:number|no\b|#))|vehicle registration)[\s_]?(?:number|no\.?|#)?\s?(?P<v>(?-i:(?!(?:19|20)\d\d(?![A-Z\d]))(?=[A-Z -]{0,6}\d)(?=[\d -]{0,7}[A-Z])[A-Z\d]{1,4}[ -]?[A-Z\d]{2,4}))(?![A-Za-z\d])", re.I), always("labelled as a license plate"), 65),
)
