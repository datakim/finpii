"""Rules for English documents, shared by Singapore, the UK and the US."""
from __future__ import annotations

import re

from .common import SEP, always, common_rules, crypto_facts, digits, fact, facts, valid_date
from .names import LINK, SURNAMES_TOO, WORD, NameRule, _lists, plain
from .rules import Check, Context, Rule

_WORD, _LINK = WORD, LINK
# A field label that follows a name on the same line, as in 'Name: Alex Wu Phone: 218-…'
_NEXT_FIELD = (r"(?!(?i:(?:home |work |cell |mobile |contact |e-?mail |street |date of |job |account |member |customer |client )?(?:phone|mobile|tel|telephone|cell|fax|e-?mail|address|birth|dob|ssn|nric|age|gender|sex|account|status|title|"
               r"position|company|employer|occupation|nationality|passport|contact|id|city|state|country|department|role|relationship|signature|amount|date|number|no\.?)(?: (?:number|no\.?|id|address))?)\s?[:=#])")
NAME = rf"(?:{_WORD}|[A-Z]\.)(?:[ ]{_NEXT_FIELD}(?:{_LINK}[ ])?(?:{_WORD}|[A-Z]\.)){{1,4}}"
_CAPS_NAME = r"[A-ZÀ-ÖØ-Þ][A-ZÀ-ÖØ-Þ'-]{1,30}(?:[ ](?:(?:BIN|BINTE|S/O|D/O)[ ])?[A-ZÀ-ÖØ-Þ][A-ZÀ-ÖØ-Þ'-]{0,30}){1,4}"

# Surname first, as in 'Carter, John A.'. Used in name fields only.
_LAST_FIRST = rf"(?:{_WORD}(?:[ ]{_WORD})?,[ ]?{_WORD}|[A-ZÀ-ÖØ-Þ][A-ZÀ-ÖØ-Þ'-]{{1,30}}(?:[ ][A-ZÀ-ÖØ-Þ'-]{{2,30}})?,[ ]?[A-ZÀ-ÖØ-Þ][A-ZÀ-ÖØ-Þ'-]{{1,30}})(?:[ ][A-Z]\b\.?)?"

_NOT_NAME = re.compile(
    r"\b(?:Customers?|Clients?|Sir|Madam|Valued|Team|All|Members?|Users?|Hiring|Manager|Support|Services?|Bank|Limited|Ltd|Pte|LLP|Plc|Inc|"
    r"Company|Account|Address|Email|Phone|Contact|Number|Date|Order|Total|Credit|Card|Street|Road|Office|Department|Insurance|Policy|"
    r"Colleagues?|Partners?|Applicants?|Guest|Sirs|Holder|Policyholders?|Shareholders?|Investors?|Committee|Community|Board|Stakeholders?|Attendees|Officer|Corporation|Enterprises|Exchange|Hospital|Shipping|Cent(?:er|re)|Associates|Message|Members|Students?|Employees?|Residents?|Subscribers?|Candidates?|Receiver|Corp|Claimants?|Sellers?|Buyers?|Suppliers?|Sponsors?|Caregivers?|Participants?|Staff|Management|Owners?|Determined|Person|Representative|Physicians?|Doctor|Nurse|Name|Numbers|Analyst|Maestro|Observer|Host|Moderator|Editor|Speaker|Interviewer|Volunteers?|Parents?|Neighbou?rs?|Friends?|University|Unknown|None|Not|The|Please|Your|Our|Hello|Hi|Thank|Thanks|Yes|Security|Agent)\b", re.I)


_PLACE = re.compile(r"\b(?:Avenue|Lane|Drive|Square|Park|Hill|House|University|College|School|Hospital|Airport|Station|Church|Group|Holdings|Partners|Associates|Foundation|"
                    r"Trust|Fund|Corp|Corporation|Act|Agreement|Report|Award|Day|Bridge|Court|Hotel|City|County|Island|River)\b")


def _not_person(name: str) -> bool:
    """Does it contain words that are not part of a name? The surname in 'Emily Green' is fine."""
    first, _, last = name.rpartition(" ")
    if last in SURNAMES_TOO and plain(first.split(" ")[0]) in _FIRST:
        name = first
    return bool(_NOT_NAME.search(name) or TITLE_WORDS.search(name) or _PLACE.search(name))


_COUNT = r"(?:\d{1,3}|a|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|(?:a )?few|a couple of|several)"
_POSSESSIVE = r"(?:my|his|her|their)"
_SUBJECT = re.compile(rf"(?:(?:^|[\s(\"'])(?:I|she|he|(?:the|this|our) (?:customer|client|borrower|tenant|applicant|member|debtor|account ?holder))|(?:(?:customer|client|borrower|tenant|applicant|member) )?(?P<name>(?-i:(?!(?:Customer|Client|Borrower|Tenant|Applicant|Member) ){NAME})))(?:,[^,.\n]{{1,40}},)? $", re.I)
_CONDITIONAL = re.compile(r"\b(?:if|when|whenever|where|unless|should|once|in case|anyone|customers|borrowers|tenants) (?:[\w']+ ){0,5}$", re.I)


def _counted(m: re.Match, c: Context):
    """A period or number of payments written in words. 'If you missed a payment' is a general statement."""
    if _CONDITIONAL.search(c.before(80)) and not c.identity_in_sentence():
        return None
    return fact("en", "arrears or default")(m, c)


def _in_arrears(m: re.Match, c: Context):
    """'is in arrears' with no period or amount. It counts only when the subject is a person or someone is identified in the sentence."""
    before = c.text[max(0, m.start() - 120):m.start()].rsplit("\n", 1)[-1]
    if _CONDITIONAL.search(before) or re.match(r"[^.\n]{0,20}\?", c.after(24)):
        return None
    if c.identity_in_sentence():
        return True, "arrears or default, a person is identified nearby"
    subject = _SUBJECT.search(before)
    if not subject or subject["name"] and _not_person(subject["name"]):
        return None
    return False, "arrears or default, unclear whose information this is"


def _with_digit(reason: str) -> Check:
    # In password_reset the label is only part of a longer word.
    return lambda m, c: (True, reason) if re.search(r"\d", m.group("v")) and not (m.group("v")[0] == "_" and c.before(1).isalnum()) else None


def _about_subject(reason: str) -> Check:
    """For verbs such as 'earns' or 'has': the subject must be a person, as in 'John Carter earns'. 'The company makes' and 'applicants who earn' are dropped."""
    def check(m: re.Match, c: Context):
        before = c.text[max(0, m.start() - 120):m.start()].rsplit("\n", 1)[-1]
        subject = _SUBJECT.search(before)
        if not subject and re.search(r"\b(?:and|but|who|also) $", before) and c.person_in_sentence() and not _CONDITIONAL.search(before):
            return False, f"{reason}, a person is identified in the sentence"  # 'Miss Khan pays £950 and earns £34,500 pa'
        if not subject or subject["name"] and _not_person(subject["name"]) or _CONDITIONAL.search(before):
            return None
        return (True, f"{reason}, a person is identified nearby") if c.identity_in_sentence() else (False, f"{reason}, unclear whose information this is")
    return check


def named(check: Check) -> Check:
    """For words that are common in general text, such as 'credit limit'. Needs an identifier or a likely name in the same sentence."""
    def run(m: re.Match, c: Context):
        start, end = c.sentence()
        if c.person_in_sentence() or any(_NAMES.find(c.text[start:end], ())):
            return check(m, c)
        return None
    return run


def _customer(m: re.Match, c: Context):
    name = m.group("v")
    if re.match(r",? ?(?:LLC|L\.L\.C|LLP|LP|Inc|Incorporated|Ltd|Limited|Corp|Corporation|Co|Company|PLC|Pte|GmbH|AG|SA|BV|Group|Holdings|Bank)\b", c.after(20), re.I):
        return None
    return None if _not_person(name) else (False, "labelled as a customer, may be a company")


def _value_change(reason: str) -> Check:
    """Old and new value in one sentence, as in 'dropped from 742 to 680'."""
    def check(m: re.Match, c: Context):
        before = c.text[max(0, m.start() - 80):m.start()].rsplit("\n", 1)[-1]
        if not c.identity_in_sentence() and (_CONDITIONAL.search(before) or re.search(r"\b(?:average|median|mean|typical|national|example|minimum|maximum|if|when)\b[^.\n]{0,40}$", before, re.I)):
            return None
        return c.near_identity(), reason
    return check


def person(reason: str, confirmed: bool = True) -> Check:
    def check(m: re.Match, c: Context):
        name = m.group("v")
        return None if _NOT_NAME.search(name) and _not_person(name) else (confirmed, reason)
    return check


def _last_first(m: re.Match, c: Context):
    last, first = re.split(r",\s?", m.group("v"), maxsplit=1)
    common = _lists()[0]
    if _NOT_NAME.search(m.group("v")) or " " in last and plain(last.split()[0].capitalize()) in common:
        return None  # 'John Carter, Texas'
    return plain(first.split()[0].capitalize()) in common, "labelled as a name, surname first"


# Common first names and Singapore Chinese surnames that hint at a name without a label. Only ever suspected.
_FIRST = frozenset("""James John Robert Michael William David Richard Joseph Thomas Charles Christopher Daniel Matthew Anthony Mark Donald Steven Paul Andrew 
Joshua Kenneth Kevin Brian George Timothy Ronald Edward Jason Jeffrey Ryan Jacob Gary Nicholas Eric Jonathan Stephen Larry Justin Scott 
Brandon Benjamin Samuel Gregory Alexander Patrick Frank Raymond Jack Dennis Jerry Tyler Aaron Jose Adam Nathan Henry Peter Zachary Kyle Noah 
Ethan Jeremy Oliver Harry Oscar Archie Leo Freddie Alfie Theo Arthur Simon Graham Ian Neil Stuart Colin Keith Martin Alan Craig Lee Darren 
Gareth Owen Rhys Callum Connor Liam Sean Euan Hamish Luke Philip Hugh Mary Patricia Jennifer Linda Elizabeth Barbara Susan Jessica Sarah 
Karen Lisa Nancy Betty Margaret Sandra Ashley Kimberly Emily Donna Michelle Carol Amanda Dorothy Melissa Deborah Stephanie Rebecca Sharon 
Laura Cynthia Kathleen Amy Angela Shirley Anna Brenda Pamela Emma Nicole Helen Samantha Katherine Christine Rachel Carolyn Janet Catherine 
Maria Heather Diane Ruth Julie Olivia Joyce Victoria Kelly Lauren Christina Joan Evelyn Julia Hannah Megan Alice Jacqueline Sophie Sophia 
Isabella Charlotte Amelia Isla Poppy Lily Ella Chloe Lucy Zoe Fiona Gemma Claire Louise Jane Tracey Nicola Eleanor Freya Imogen Niamh 
Siobhan Mohammed Muhammad Mohamed Ahmed Ali Omar Yusuf Ibrahim Hassan Fatima Aisha Zainab Siti Nur Priya Raj Rajesh Ravi Arjun Deepa Anita 
Bruce Willie Ralph Roy Eugene Russell Bobby Philip Johnny Bradley Wayne Billy Louis Phillip Albert Vincent Logan Randy Harold Carl Arthur Dylan Jesse Jordan Bryan Gabriel Joe Alan Juan 
Sara Janice Marie Grace Judy Theresa Beverly Denise Marilyn Amber Danielle Rose Brittany Diana Abigail Natalie Lori Alexis Tiffany Kayla Teresa Ann Gloria Doris Cheryl Kathryn Jean Sally Peggy Wendy Erin Holly 
Carlos Luis Miguel Javier Antonio Francisco Manuel Pedro Alejandro Diego Rafael Fernando Pablo Sergio Jorge Carmen Ana Lucia Sofia Elena Isabel Rosa Marta Pilar Cristina 
Marco Giuseppe Giovanni Luca Francesco Andrea Paolo Alessandro Stefano Roberto Giulia Chiara Francesca Paola Laura Hans Klaus Jürgen Wolfgang Peter Stefan Andreas Uwe Petra Ursula Monika Sabine Heike 
Jean Pierre Michel Philippe Nicolas Alain Jacques Marcel Claude Isabelle Nathalie Sylvie Lars Erik Anders Johan Karin Ingrid Astrid Sanjay Vijay Kumar Suresh Lakshmi Jia Wei Xin Hui Mei Ying Siew Kah""".split())
_SURNAME_FIRST = frozenset("Tan Lim Lee Ng Ong Wong Goh Chua Chan Koh Teo Ang Yeo Tay Ho Low Toh Sim Chong Chia Seah Quek Heng Cheong Foo Leong Neo Poh Soh Phua Wee".split())


# Words next to or inside a run of capitalised words that are not names: sentence openers, titles, company words.
TITLE_WORDS = re.compile(r"\b(?:" + "|".join("""
A An And Any Are As At Be But By Can Do For From Has Have How If In Is It Its May More New No Of On Or Per Shall So Some Such Than That These They This Those To Under Up Upon We What When Where Which While Who Will With You
Access Act Action Activity Additional Advanced Advisor Advisory Agency Agreement Amount Analysis Analytics Annual Application Approval Article Asset Assets Audit Authority Authorization Automated Average
Balance Banking Base Benefit Benefits Best Bill Billing Blockchain Bond Box Brand Budget Building Business Buy Capital Case Cash Central Certificate Change Chapter Charge Check Chief City Claim Claims Class Clause Close Code
Commercial Commission Commodity Common Communication Company Compliance Computer Condition Conditions Confidential Consultant Consulting Consumer Contents Contract Control Conversion Cost Country Coverage Currency Current Cyber Daily Data Debt
Delivery Demand Deposit Description Design Detail Details Development Digital Director Disclosure Discount District Document Due Duty Early Economic Education Effective Electronic Emergency Employment End Energy Engineering Entry Environmental Equipment Equity
Estate European Event Executive Expense Expenses External Federal Fee Fees Field File Final Finance Financial First Fixed Force Foreign Form Free Full Fund Funds Future General Global Gold Goods Government Grant Green Growth Guide
Health Healthcare High Home Human Identification Important Income Industries Industry Information Initial Innovations Institute Instruction Instructions Instrument Integrated Interest Internal International Invest Investment Invoice Issue Item
Job Joint Key King Kingdom Labor Language Last Law Learning Lease Legal Lending Level License Life Limit Line Liquid List Loan Loans Local Logistics London Long Loss Low Machine Main Maintenance Management Market Marketing Markets Material Maturity Media Medical Method Monthly Mortgage Mutual
National Net Network Next North Note Notes Notice Object Offer Official Online Open Operating Operation Operations Option Options Original Other Overview Page Paid Party Pay Payment Payments Payroll Pension Performance Period Personal Place Plan Planning Platform Point Policies Port Portfolio Position Power Premium Price Primary Principal Privacy
Private Procedure Process Processing Product Production Products Professional Profit Program Project Property Protection Protocol Provider Public Purchase Purpose Quality Quarter Quarterly Rate Rates Real Receipt Recipient Record Records Reference Register Registration Regulation Regulations Regulatory Related Relations Renewable Rent Report Reporting Request Required
Requirements Research Reserve Resource Resources Response Result Results Retail Retirement Return Revenue Review Right Rights Risk Rule Rules Safety Sale Sales Savings Schedule Science Secret Section Secure Securities Security Self Senior Separation Service Settlement Share Shared Signature Smart Social Society Software Solution Solutions South Special Standard Start State Statement States Status Stock Store Strategic Strategies Strategy Street Subject Subscription Summary Supply Sustainable System Systems
Table Tax Technical Technologies Technology Term Terms Test Third Time Title Tools Toronto Total Trade Trading Training Transaction Transactions Transfer Transport Travel Treasury Trust Type Union United Update Usage User Value Vehicle Vice Virtual Volume Wealth Week Welcome West Wire Work World Year York Yield
January February March April June July August September October November December Monday Tuesday Wednesday Thursday Friday Saturday Sunday Dear Thank Thanks Regards Sincerely Best Kind Subject Hello
""".split()) + r")\b", re.I)

_NAMES = NameRule(_FIRST, _SURNAME_FIRST, (TITLE_WORDS, _PLACE, _NOT_NAME))


MONTHS = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
_DOB = r"(?:date[\s_\\]*of[\s_\\]*birth|birth[\s_\\]?da(?:te|y)|\bD\.?O\.?B\b\.?|\bborn(?:\son)?)[\"”*]{0,2}(?:\s(?:means|being)\s|\s?\(e\.g\.,?\s)?" + SEP


def _birth(m: re.Match, c: Context):
    g = m.groupdict()
    month = MONTHS[g["mon"][:3].lower()] if g.get("mon") else int(g["m"])
    y, day = int(g["y"]), int(g["d"])
    if not g.get("mon") and month > 12 >= day:
        month, day = day, month  # US month/day order
    years = (y,) if y > 99 else (1900 + y, 2000 + y)
    if any(valid_date(v, month, day) for v in years):
        return True, "labelled as a date of birth"
    return None


_ID_VALUE = r"(?P<v>(?=[A-Za-z_/-]{0,10}\d)[A-Za-z\d][A-Za-z\d_/-]{3,30})"
_NO = r"[\s_]?(?:number|no\.?|id|code|ref(?:erence)?\.?|#)" + SEP
_GAP = r"[^\d\n.;£$]{0,25}?"
_DISEASE = (r"(?:(?:type [12] )?diabetes|cancer|(?:breast|lung|prostate|colon|skin|liver) cancer|hypertension|high blood pressure|depression|anxiety disorder|"
            r"schizophrenia|bipolar disorder|HIV|AIDS|epilepsy|asthma|dementia|alzheimer'?s(?: disease)?|parkinson'?s(?: disease)?|stroke|heart (?:disease|attack|failure)|"
            r"hepatitis(?: [ABC])?|tuberculosis|leukaemia|leukemia|kidney (?:disease|failure)|multiple sclerosis)")


_PHONE_SHAPE = r"\(?\d(?:[ .()-]{0,2}\d){6,14}"
STREET_WORD = (r"(?:Road|Rd|Street|St|Avenue|Ave|Drive|Lane|Ln|Crescent|Close|Walk|Terrace|Grove|Boulevard|Blvd|Mews|Parade|Highway|Hwy|Court|Place|Way|Rise|Hill|Row|Link|View|Gardens?|Square|Circle|Turn|Loop|Central|Vale|Heights?|Sector|Park)")


def _loose_phone(reason: str) -> Check:
    def check(m: re.Match, c: Context):
        v = m.group("v")
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}.*|\d{1,2}[-.]\d{1,2}[-.]\d{4}|\d{1,3}(?:\.\d{1,3}){3}", v):
            return None  # a date or an IP address
        if re.match(r"(?:1|\+1)?(?:800|833|844|855|866|877|888|900)\d{7}$|(?:44|0)?0?(?:800|808|3\d\d|84\d|87\d)\d{6,7}$", re.sub(r"[^\d+]", "", v)):
            return None  # company switchboard numbers
        return False, reason
    return check


def _street(m: re.Match, c: Context):
    """Street names. Needs a house number, or a street-only word with a word for a place before it."""
    if m.group("n") or m.group("m"):
        first = re.sub(r"^\d+[A-Z]?,?\s", "", m.group())
        return None if re.match(r"(?:Section|Article|Chapter|Figure|Table|The)\b", first) or m.group("n") and re.match(r"(?:19|20)\d\d$", m.group("n")) else (False, "street name with a house number")
    if re.search(r"(?:Road|Rd|Street|Avenue|Ave|Lane|Drive|Crescent|Terrace|Close|Boulevard|Blvd)(?: \d{1,3}[A-Z]?)?$", m.group()) and re.search(r"(?:\b(?:at|on|in|to|near|along|from|of|address|via)|:|,|\()\s$", c.before(12), re.I):
        return False, "street name without a house number"
    return None


def english_rules(currency: str, plain_number: str, *, credit_score: str = r"\d{3,4}") -> tuple[Rule, ...]:
    """currency: pattern for currency signs and codes. plain_number: currency codes that follow the amount."""
    unit = r"(?:\s?(?:k|m|bn|thousand|million|billion)\b)?"
    money = rf"(?:(?:{currency})\s?\d(?:[\d,]{{0,17}}\d)?(?:\.\d{{1,2}})?{unit}|\d(?:[\d,]{{0,17}}\d)?(?:\.\d{{1,2}})?{unit}\s?(?:{plain_number}))"

    def f(kind: str, reason: str, *patterns: str) -> list[Rule]:
        return facts("en", kind, reason, *patterns)

    def only(kind: str, reason: str, check: Check, *patterns: str) -> list[Rule]:
        return [Rule(kind, re.compile(p, re.I), check, 40, needs_identity=True) for p in patterns]

    score_label = r"(?:credit (?:score|rating)|FICO(?: score)?|VantageScore|(?:experian|equifax|transunion|clearscore|credit bureau|CBS) (?:credit )?(?:score|rating))"
    changed = r"(?:went|dropped|fell|declined|slipped|decreased|rose|increased|improved|climbed|jumped|moved|changed|down|up)"
    income_label = r"(?:salary|(?:annual|monthly|gross|net|household|yearly) (?:income|pay|salary)|income|wages?|bonus|take-home pay|commission)"
    pay_changed = rf"(?:{changed}|raised|cut|reduced|lowered)"

    return (
        *common_rules("en"),
        Rule("PERSON", re.compile(
            rf"(?i:(?<![A-Za-z])"
            rf"(?:(?<![A-Za-z] )name|(?:full|customer|client|cardholder|patient|first and last|legal|first|last|family|given|borrower|recipient|beneficiary|applicant|employee|participant|guest|student|member|tenant|reviewer|contact|owner|buyer|seller|witness|passenger|parent|spouse)(?:[ _]full)?[ _]name|account holder|payer|beneficiary|payee|recipient|card ?holder|policy ?holder|"
            rf"insured|applicant|borrower|guarantor|contact person|ship to|deliver to|bill to|sold to|attn|sender|patient|employee|tenant|landlord)[\"'*]{{0,3}}\s?(?:is\s|[:=][*\"'\s]{{0,6}}))"
            rf"(?P<v>{NAME}|{_CAPS_NAME})(?![A-Za-z])"), person("labelled as a name"), 52),
        Rule("PERSON", re.compile(
            rf"(?i:(?<![A-Za-z])(?:(?<![A-Za-z] )name|(?:full|legal|customer|client|patient|applicant|borrower|employee|member|insured|student|tenant|cardholder|contact)[ _]name|patient|applicant|borrower|beneficiary|payee|payer|insured|employee|tenant|guarantor|account holder|card ?holder|policy ?holder|spouse|physician|doctor)"
            rf"[\"'*]{{0,3}}\s?[:=][*\"'\s]{{0,6}})(?P<v>{_LAST_FIRST})(?![A-Za-z])"), _last_first, 53),
        Rule("PERSON", re.compile(rf"\"(?P<v>{_LAST_FIRST})\"(?=\s?<[^<>@\s]{{1,64}}@)"), _last_first, 53),  # "Carter, John" <john@example.com>
        Rule("PERSON", re.compile(rf"(?i:(?<![A-Za-z])(?:(?:first|last|family|given|middle)[ _]name|surname|forename)[\"'*]{{0,3}}(?:\s?[:=][*\"'\s]{{0,6}}|\sis\s))(?P<v>{_WORD}(?:[ ]{_WORD}){{0,3}})(?![A-Za-z])"), person("labelled as a name"), 51),
        Rule("PERSON", re.compile(rf"(?<![A-Za-z])(?:Mr|Mrs|Ms|Mx|Miss|Mister|Mdm|Madam|Madame|Dr|Doctor|Prof|Professor|MR|MRS|MS|MDM|DR)\.? (?P<v>{NAME}|{_CAPS_NAME}|{_WORD})(?![A-Za-z])"),
             person("name after a title"), 51),
        Rule("PERSON", re.compile(rf"(?<![A-Za-z])(?:Mstr|Master|Sir|Captain|Capt|Judge|Senator|Officer|Rev|Reverend|Sgt|Lt|Mayor|Mayoress|Councillor|Nurse)\.? (?P<v>{NAME}|{_WORD})(?![A-Za-z])"),
             lambda m, c: None if _NOT_NAME.search(m.group("v")) or TITLE_WORDS.search(m.group("v")) else (False, "could be a name after a title"), 31),
        Rule("PERSON", re.compile(rf"(?<![A-Za-z])I, (?P<v>{NAME}|{_WORD})(?=,)"), person("self-introduction"), 50),
        Rule("PERSON", re.compile(rf"(?:^|\n)[ \t]*(?:Dear|Hi|Hello) (?P<v>{NAME}|{_WORD})(?=[,!\n])"), person("name in a greeting"), 50),
        Rule("PERSON", re.compile(rf"(?i:my name is|i am|this is|i'm) (?P<v>{NAME})(?![A-Za-z])"), person("self-introduction"), 50),
        Rule("PERSON", re.compile(
            rf"(?<![A-Za-z])(?P<v>{NAME}|{_CAPS_NAME})(?=\s?[(,|]\s?(?:(?:NRIC|FIN|NINO|SSN|DOB|tel|email|mobile|HP)\b|\+\d{{2}}|[A-Za-z0-9._%+-]{{1,64}}@|[STFGM]\d{{7}}[A-Z]))"),
             person("name next to an identifier"), 49),

        Rule("PERSON", re.compile(
            rf"(?i:(?<![A-Za-z])(?:(?:requesting |authori[sz]ed )?user|(?:submitted|prepared|approved|reviewed|signed|authori[sz]ed|written|requested) by|representative|manager|director|supervisor|author|"
            rf"co-?borrower|spouse|witness|participant|member|agent|doctor|physician|nominee|trustee|executor|driver|traveller|traveler|passenger|emergency contact)[\"'*]{{0,3}}\s?[:=][*\"'\s]{{0,6}})"
            rf"(?P<v>{NAME}|{_CAPS_NAME})(?![A-Za-z])"), person("labelled as a person"), 51),
        # These fields often hold a company name, so they are only suspected.
        Rule("PERSON", re.compile(
            rf"(?i:(?<![A-Za-z])(?:supplier|consignee|shipper|consignor|seller|buyer|lender|vendor|from|to|cc|contact|party|owner|receiver|debtor|creditor|notify party)[\"'*]{{0,3}}\s?[:=][*\"'\s]{{0,6}})"
            rf"(?P<v>{NAME})(?![A-Za-z])"), person("labelled as a person or company", False), 30),
        Rule("PERSON", re.compile(rf"(?i:<(?:[\w-]+:)?(?:(?:full|first|last|middle|given|family|customer|client|employee|holder|person|borrower|contact|account)[_-]?name|customer|client|employee|borrower)(?: [^<>\n]{{0,60}})?>)\s{{0,3}}(?P<v>{NAME})(?=\s{{0,3}}<)"), person("value of a name field"), 51),
        Rule("PERSON", re.compile(rf"(?i:<(?:[\w-]+:)?name>)\s{{0,3}}(?P<v>{NAME})(?=\s{{0,3}}<)"), person("value of a name field, may be a company or product", False), 30),
        Rule("PERSON", re.compile(rf"(?<![A-Za-z])(?P<v>{NAME})(?=,? (?:\([^()\n]{{1,30}}\),? )?(?:residing at|who resides|an individual|born (?:on|in)|aged? \d))"), person("described as an individual"), 51),
        Rule("PERSON", re.compile(rf"(?:[Bb]etween|BETWEEN|[Aa]nd|AND|[Bb]y)[\s:]{{1,4}}(?P<v>{NAME})(?=,? \((?:the |hereinafter|[\"“]))"), person("party to an agreement", False), 30),
        Rule("PERSON", re.compile(rf"(?i:(?:regards|sincerely|faithfully|thank you|thanks|respectfully|cheers|truly),?)[ \t]*\n\s{{0,4}}(?P<v>{NAME})(?=[ \t]*(?:\n|$))"), person("name in a signature"), 50),
        _NAMES,
        Rule("PERSON", re.compile(rf"(?i:(?<![A-Za-z])(?:customer|client|member|account holder)[\"'*]{{0,3}}\s?:[*\"'\s]{{0,6}})(?P<v>{NAME}|{_CAPS_NAME})(?![A-Za-z])"), _customer, 9),

        # Phone numbers with a clear label but not in this country's format: foreign or mistyped numbers.
        Rule("PHONE", re.compile(rf"(?i:(?<![A-Za-z])(?:tele?phone|phone|mobile|cell|tel|fax|whatsapp|hotline|call(?:ing)?|text(?:ing)?|dial(?:ling|ing)?|ring|contact|reach(?:ed)?)(?![A-Za-z])[^\d\n+(@]{{0,24}})(?P<v>{_PHONE_SHAPE})(?![\w@]|[-.]\d)"),
             _loose_phone("labelled as a phone number"), 12),
        Rule("PHONE", re.compile(rf"(?<![\w+.-])(?P<v>\+(?!0|\d+\.00(?!\d)){_PHONE_SHAPE})(?![\w@]|[-.]\d)"), _loose_phone("international phone number"), 12),
        Rule("PHONE", re.compile(r"(?<![\w+.,$€£/#-])(?P<v>\(?0(?=(?:[ .()-]{0,2}\d){8,13}(?![ .-]?\d))\d{1,5}\)?(?:[ .-]{1,2}\d{2,7}){1,4})(?![\w@]|[-.]\d)"),
             _loose_phone("looks like a phone number"), 11),
        Rule("ACCOUNT", re.compile(r"(?i:(?<![A-Za-z])(?:account|acct|a/c)\.?[\s_]?(?:numbers?|no\.?|#)(?:(?: [a-z]+){1,6} is| (?:such as|like))?)" + SEP + r"(?P<v>(?=(?:[A-Z -]{0,6}\d){6})[A-Z]{0,2}\d[\dA-Z]{1,20}(?:[ -][\dA-Z]{1,7}){0,8})(?![\w*]|-\w)"),
             lambda m, c: (True, "labelled as an account number") if sum(ch.isdigit() for ch in m.group("v")) >= 6 else None, 80),
        Rule("ACCOUNT", re.compile(r"(?<![A-Za-z])(?:(?:bank|checking|savings|current|deposit|settlement) )?(?:account|acct|a/c)[ :#]{1,3}(?P<v>\d{8,17})(?![\w*]|[ -]\d)", re.I),
             lambda m, c: (False, "number after the word account"), 45),
        Rule("DRIVER_LICENSE", re.compile(r"(?i:driv(?:er|ing)['’]?s?[\s_\\-]*licen[sc]e(?:[\s_]*(?:card|numbers?|no\.?|data|details|#))?)" + SEP + r"(?P<v>(?=[A-Z .-]{0,8}\d)(?:[A-Z]{2} (?=[A-Z]?\d))?[A-Z\d][A-Z\d]{2,17}(?:[ .-][A-Z\d]{2,8}){0,4})(?![A-Za-z\d])"),
             lambda m, c: (False, "labelled as a driving licence") if sum(ch.isdigit() for ch in m.group("v")) >= 3 else None, 45),
        Rule("ADDRESS", re.compile(r"(?<![A-Za-z])(?i:(?:street|mailing|home|billing|shipping|delivery|postal|residential|site|property|office|registered|current)[ _]address|address|resid(?:es?|ing) at|lives? (?:at|on)|located at|property at)[\"'*]{0,3}(?:\s?[:=][*\"'\s]{0,6}|\s(?:is |of |at )?)(?P<v>\d{1,6}[A-Z]?,?(?:[ ](?:[A-ZÀ-ÖØ-Þ][\w'’.À-ÿ-]{0,24}|\d{1,4}(?:st|nd|rd|th)?[A-Z]?)(?![\w:])){1,6})"),
             lambda m, c: (False, "labelled as an address") if re.search(r"[A-Z][a-z]|\b[A-Z]{2,}", m.group("v")) and not re.search(r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)", m.group("v")) else None, 13),
        Rule("ADDRESS", re.compile(rf"(?<![\w.,$€£#-])(?:(?P<n>\d{{1,5}}[A-Z]?),?[ ])?(?:{_WORD}[ ]){{1,4}}{STREET_WORD}(?:[ ]\d{{1,3}}[A-Z]?(?![\w%]))?(?![A-Za-z])(?:,?[ ](?:No\.?[ ]|number[ ]|#)?(?P<m>\d{{1,5}}[A-Z]?)(?![\w%/:.-]))?"),
             _street, 11),
        Rule("ADDRESS", re.compile(r"(?i:(?<![A-Za-z])(?:post ?code|postal code|zip(?: ?code)?))[\"'*]{0,3}(?:\s?[:=][*\"'\s]{0,6}|\s(?:is |of )?)(?P<v>\d{5}(?:-\d{4})?|\d{6}|[A-Z]{1,2}\d[A-Z\d]?(?: ?\d[A-Z]{2})?)(?![\w-])"),
             lambda m, c: (False, "labelled as a postal code"), 12),

        Rule("BIRTH_DATE", re.compile(_DOB + r"(?P<v>(?P<d>\d{1,2})\s?[-/. ]\s?(?P<m>\d{1,2})\s?[-/. ]\s?(?P<y>\d{4}|\d{2}))(?!\d)", re.I), _birth, 87),
        Rule("BIRTH_DATE", re.compile(_DOB + r"(?P<v>(?P<y>\d{4})(?P<s>[-/. ]?)(?P<m>\d{1,2})(?P=s)(?P<d>\d{1,2}))(?!\d)", re.I), _birth, 87),
        Rule("BIRTH_DATE", re.compile(_DOB + r"(?P<v>(?P<d>\d{2})(?P<m>\d{2})(?P<y>(?:19|20)\d{2}))(?!\d)", re.I), _birth, 86),
        Rule("BIRTH_DATE", re.compile(
            _DOB + r"(?P<v>(?P<d>\d{1,2})(?:st|nd|rd|th)?[\s-](?:of\s)?(?P<mon>jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]{0,6}\.?,?[\s-](?P<y>\d{4}))(?!\d)", re.I), _birth, 87),
        Rule("BIRTH_DATE", re.compile(
            _DOB + r"(?P<v>(?P<mon>jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]{0,6}\.?\s(?P<d>\d{1,2})(?:st|nd|rd|th)?,?\s(?P<y>\d{4}))(?!\d)", re.I), _birth, 87),

        # In quotes, as in JSON: everything up to the closing quote
        Rule("SECRET", re.compile(r"(?<![A-Za-z])(?:password|passcode|passwd|pin|otp|(?:account|card)[_ -]?pin)[\"']\s?:\s?\"(?P<v>(?=[^\"\n]{0,80}\d)(?:[^\"\\\n]|\\.){4,80})(?=\")", re.I),
             _with_digit("labelled as a password or code"), 94),
        Rule("SECRET", re.compile(
            r"(?<![A-Za-z])(?:password|passcode|passwd|PIN|OTP|one[- ]time (?:password|passcode|code)|verification code|security answer)(?: (?:number|code))?[\"'*]{0,3}(?:\s?[:=][\s\"'*]{0,4}|,? (?:which )?is )(?P<v>(?![\"'])(?=[!-~]*\d)[!-~]{4,40}?)(?=[.,;\"']{0,2}(?:\s|$|[^\x00-\x7f])|[\"']\s?[,}\]]|,(?=\"[\w -]{1,40}\"\s?:)|\}(?=[,}\]\s]|$))", re.I),
             _with_digit("labelled as a password or code"), 92),
        Rule("SECRET", re.compile(
            r"(?<![A-Za-z])(?:(?:account|card)[\s_\\]*pin|accountPin|password|passcode)(?:[\s_\\]*(?:number|code))?" + SEP + r"(?P<v>(?![\"'])(?=[!-~]*\d)[!-~]{4,40}?)(?=[.,;:\"')<|]{0,3}(?:\s|$|[<|]|[^\x00-\x7f])|[\"']\s?[,}\]]|,(?=\"[\w -]{1,40}\"\s?:)|\}(?=[,}\]\s]|$))", re.I),
             _with_digit("labelled as a password or PIN"), 91),
        Rule("SECRET", re.compile(r"(?<![A-Za-z])(?:OTP|(?:verification|login|log-in|sign-in|one[- ]time|authentication|confirmation) (?:pass)?code|passcode)(?: is|:)? ?(?P<v>\d{3}[ -]\d{3}|\d{4,8})(?![\d-])", re.I), always("labelled as a one-time code"), 90),
        Rule("SECRET", re.compile(r"(?<![\w-])(?P<v>\d{3}[ -]?\d{3}|\d{4,8})(?= is your (?:[\w-]+ ){0,3}?(?:OTP|PIN|passcode|(?:verification|login|log-in|sign-in|security|authentication|confirmation|access|one-time|2FA) (?:pass)?code)\b)", re.I), always("one-time code"), 90),
        Rule("ACCOUNT", re.compile(r"(?:\bBBAN\b|\bIBAN\b|account[\s_]?(?:number|no\.?|#))(?:\s?\([A-Za-z ]{2,20}\))?" + SEP + r"(?P<v>[A-Z]{4}\d{8,20})(?![A-Za-z\d])"), always("labelled as a bank account number"), 90),
        Rule("ACCOUNT", re.compile(r"(?<![A-Za-z\d])[A-Z]{4}\d{14}(?![A-Za-z\d])"), lambda m, c: (False, "bank code followed by 14 digits, like a UK account number"), 60),
        Rule("ACCESS_CODE", re.compile(r"(?:gate|door|entry|lobby|building|key ?safe|lock ?box|entrance) (?:access )?(?:code|pin)(?:\s?[:=]\s?| is )(?P<v>[#*]?\d[\d#*]{2,11})", re.I),
             always("labelled as a door or gate code"), 93),
        Rule("INSURANCE", re.compile(rf"(?:insurance\s)?policy{_NO}{_ID_VALUE}", re.I), always("labelled as an insurance policy number"), 93),
        Rule("CUSTOMER_ID", re.compile(rf"(?<![A-Za-z])(?:(?:customer|client|member|membership|user|loyalty){_NO}|UID\s?[:=#]?\s?|account id\s?[:=]?\s?){_ID_VALUE}", re.I),
             always("labelled as a customer or member number"), 93),
        Rule("EMPLOYEE_ID", re.compile(rf"(?:staff|employee|payroll){_NO}{_ID_VALUE}", re.I), always("labelled as a staff number"), 93),
        Rule("ORDER_NO", re.compile(rf"(?<![A-Za-z])(?:order|invoice|booking|receipt){_NO}{_ID_VALUE}", re.I), always("labelled as an order number"), 93),
        Rule("TRACKING_NO", re.compile(rf"(?:tracking|parcel|consignment|waybill|shipment){_NO}{_ID_VALUE}", re.I), always("labelled as a tracking number"), 93),

        *crypto_facts("en"),
        *f("CREDIT_SCORE", "credit score value",
           r"(?:credit(?:[ _]?score|[ _]rating)|FICO(?: (?:score )?(?:8|9|10)(?!\d))?(?: score)?|VantageScore(?: [34]\.0)?|(?:experian|equifax|transunion|clearscore|credit bureau|CBS) (?:credit )?(?:score|rating))" + _GAP + rf"(?P<v>{credit_score})(?!\d|[.,]\d)"),
        *only("CREDIT_SCORE", "credit score value", _value_change("old or new credit score"),
              rf"{score_label}[^\d\n.;]{{0,30}}\b{changed} (?:[a-z]+ )?from (?P<v>{credit_score})(?= (?:points )?(?:down |up )?to \d)",
              rf"{score_label}[^\d\n.;]{{0,30}}\b{changed} (?:[a-z]+ )?from \d[\d,]{{2,4}} (?:points )?(?:down |up )?to (?P<v>{credit_score})(?!\d|[.,]\d)",
              rf"{score_label}{_GAP}\d[\d,]{{2,4}}[ ,(]{{1,3}}(?:down|up|was|previously|formerly)(?: from| at)? (?P<v>{credit_score})(?!\d|[.,]\d)"),
        *f("LOAN", "loan or debt amount",
           rf"(?:mortgage|(?:home|personal|car|student|renovation|business) loan|loan|overdraft|outstanding (?:balance|debt|amount)|(?<![A-Za-z])debts?|(?<![A-Za-z])ow(?:es?|ed|ing)|card balance){_GAP}(?P<v>{money})"),
        *only("LOAN", "loan or debt amount", named(fact("en", "loan or debt amount")),
              rf"(?:tax liens?|outstanding|(?:car|auto|loan|mortgage|monthly|minimum) (?:re)?payments?){_GAP}(?P<v>{money})",
              rf"(?P<v>{money})(?= (?:federal |state |IRS )?tax lien)"),
        *only("LOAN", "credit limit", named(fact("en", "credit limit")), rf"(?:credit|card|overdraft) limit{_GAP}(?P<v>{money})"),
        *only("LOAN", "debt ratio", named(fact("en", "debt ratio")), r"(?:\bDTI\b|debt[- ]to[- ]income(?: ratio)?|\bTDSR\b|\bMSR\b|credit utili[sz]ation)[^\d\n.;]{0,15}(?P<v>\d{1,3}(?:\.\d{1,2})?\s?%)"),
        *f("DELINQUENCY", "arrears or default",
           r"(?P<v>\d{1,3} (?:days?|months?|weeks?) (?:overdue|past due|late|in arrears))",
           rf"(?:arrears|charge[- ]?offs?|\bCCJs?\b|county court judge?ment|judge?ment (?:debt|of|for)|repossession){_GAP}(?P<v>{money})",
           r"(?P<v>charged off|sent to collections|in foreclosure|defaulted on (?:\w+ ){0,3}(?:loan|mortgage|payment|card|debt)|county court judge?ment|\bCCJs?\b)"),
        *only("DELINQUENCY", "arrears or default", named(_counted),
              r"(?<![\w-])(?P<v>foreclosure|evicted|eviction(?: notice| order)?|repossess(?:ion|ed)|(?:wage )?garnishment|tax liens?|rent arrears)(?![\w-])"),
        *(Rule("DELINQUENCY", re.compile(p, re.I), _counted, 40, needs_identity=True) for p in (
           rf"(?<![\w.,-])(?P<v>{_COUNT} (?:days?|months?|weeks?|(?:\w+ )?(?:re)?payments?) (?:overdue|past due|in arrears|behind(?= (?:on|with) )|late(?= (?:on|with) )))(?![\w-])",
           rf"(?<![\w-])(?P<v>missed (?:\d{{1,2}}|{_COUNT}) (?:\w+ )?(?:re)?payments?)",
        )),
        Rule("DELINQUENCY", re.compile(
            rf"(?<![\w-])(?:am|is|was|are|were|(?:has|have|had) (?:been|fallen)|remains?|fell|went)(?: (?:now|currently|still|already|again|also|seriously|further))?"
            rf" (?P<v>in(?:to)? (?:(?:rent|mortgage|loan|council tax) )?arrears|(?:past due|behind|overdue) (?:on|with) {_POSSESSIVE} (?:\w+ ){{0,2}}(?:loan|mortgage|rent|payments?|repayments?|card|bills?|account))(?![\w-])", re.I), _in_arrears, 39, needs_identity=True),
        *f("INCOME", "income amount",
           rf"{income_label}{_GAP}(?P<v>{money})"),
        *only("INCOME", "income amount", _value_change("old or new income"),
              rf"{income_label}[^\d\n.;£$]{{0,30}}\b{pay_changed} (?:[a-z]+ )?from (?P<v>{money})(?= (?:down |up )?to (?:{money}))",
              rf"{income_label}[^\d\n.;£$]{{0,30}}\b{pay_changed} (?:[a-z]+ )?from (?:{money}) (?:down |up )?to (?P<v>{money})",
              rf"{income_label}{_GAP}(?:{money})[ ,(]{{1,3}}(?:down|up|was|previously|formerly)(?: from| at)? (?P<v>{money})"),
        *only("INCOME", "income amount", named(fact("en", "income amount")),
              rf"(?<![A-Za-z])(?:alimony|child support|rental income|(?:social security|disability|unemployment|housing|welfare|child)(?: benefits?)|state pension|(?-i:SSDI?|SSI|PIP)|universal credit|pension income){_GAP}(?P<v>{money})"),
        *only("INCOME", "income amount", _about_subject("income amount"),
              rf"(?<![A-Za-z])(?:currently |now |also )?(?:earns?|earned|is earning|makes?|made|is paid|gets paid|takes home|am paid) (?:about |around |roughly |approximately |over |just over |nearly |almost )?(?P<v>{money})(?=\s?(?:/|per|an?|each|every)\s?(?:year|yr|annum|month|mo|week|wk|fortnight|day|hour|hr)\b|\s(?:annually|yearly|monthly|weekly|p\.?a\b|before tax|after tax|gross|net))",
              rf"(?<![A-Za-z])earns? (?:about |around |roughly |approximately |over |just over |nearly |almost )?(?P<v>{money})(?! (?:in |of )?(?:interest|cashback|points|rewards))"),
        *f("INCOME", "income amount", rf"(?:W-?2 wages|adjusted gross income|(?-i:\bAGI\b)){_GAP}(?P<v>{money}|\d{{1,3}}(?:,\d{{3}})+(?:\.\d{{2}})?)"),
        *f("INCOME", "income amount", r"[\"'](?:(?:annual|monthly|yearly|net|gross|household)[ _]?)?(?:income|salary)[\"']\s?:\s?[\"']?(?P<v>\d(?:,?\d){2,12}(?:\.\d+)?)(?!\d)"),
        *only("ASSET", "balance amount", named(fact("en", "balance amount")), rf"(?<![A-Za-z])balance(?: is| was| of|:)?\s(?P<v>{money})"),
        *only("ASSET", "property value", named(fact("en", "property value")),
              rf"(?:(?:home|house|property|collateral|market|appraised) value|appraised at|home equity){_GAP}(?P<v>{money})"),
        *f("ASSET", "asset or balance amount",
           rf"(?:account balance|available balance|savings|net worth|401\(k\)(?: balance)?|(?:Roth )?IRA(?: balance)?|brokerage account|portfolio(?: value)?|investments?|holdings|CPF balance|pension(?: pot)?|deposit balance){_GAP}(?P<v>{money})"),
        *only("DEBT_RELIEF", "bankruptcy", named(fact("en", "bankruptcy or debt arrangement")), r"(?<= in )(?P<v>chapter (?:7|11|13))(?! of|\.\d|[\w-])"),
        *f("DEBT_RELIEF", "bankruptcy or debt arrangement",
           r"(?P<v>(?:declared|undischarged|adjudged|made) bankrupt|filed (?:for )?chapter (?:7|11|13)(?: bankruptcy)?|chapter (?:7|11|13) (?:bankruptcy|petition|filing|discharge|repayment plan)|(?<=bankruptcy: )chapter (?:7|11|13)|(?<=bankruptcy type: )chapter (?:7|11|13)|filed (?:for )?bankruptcy|bankruptcy (?:order|application|petition)|individual voluntary arrangement|debt relief order|debt management plan|debt repayment scheme|(?-i:\bIVA\b))"),
        *f("INSURANCE", "insurance amount",
           rf"(?:insurance (?:claim|payout|premium)|claim (?:amount|payout)|sum assured|premium){_GAP}(?P<v>{money})"),
        *f("HEALTH", "medical condition",
           rf"(?:diagnosed with|suffer(?:s|ing|ed) from|treat(?:ed|ment) for|history of|living with|medical condition\s?[:=]?|diagnosis\s?[:=]?)\s(?:\w+ )?(?P<v>{_DISEASE})"),
        *only("HEALTH", "medical condition", _about_subject("medical condition"), rf"(?<![A-Za-z])(?:has|have|had) (?:been (?:diagnosed with|treated for) )?(?:an? )?(?:\w+ )?(?P<v>{_DISEASE})(?![A-Za-z])"),
        *only("HEALTH", "disability", named(fact("en", "disability")), r"(?<![\w-])(?P<v>disability benefits?|registered disabled|permanently disabled)(?![\w-])"),
        *f("SENSITIVE", "special category information",
           r"(?P<v>(?:trade )?union member(?:ship)?|criminal (?:record|conviction)s?|convicted of (?:\w+ ?){1,3})"),
        *f("JOB", "employment information",
           r"(?:employer|occupation|job title|employed (?:by|at)|works (?:at|for))(?:\s?[:=]\s?| is | )(?P<v>(?-i:[A-Z][\w&'-]*(?: [A-Z][\w&'-]*){0,4}))"),
    )


def labelled(pattern: str, chars: int = 30):
    """Build a check for whether one of these labels appears within the previous chars characters."""
    compiled = re.compile(pattern, re.I)
    return lambda c: compiled.search(c.before(chars))


__all__ = ["TITLE_WORDS", "always", "digits", "english_rules", "labelled"]
