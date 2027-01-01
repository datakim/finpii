"""Rules for South Korea."""
from __future__ import annotations

import re
from .common import NUM_L as _NUM_L, NUM_R as _NUM_R
from .common import always as _always, birth_check, common_rules, crypto_facts, digits as _digits, fact, facts, luhn, named, valid_date as _valid_date
from .korean import everyday, given_count, name_score, noun_is, noun_like, ordinary, strictly_ordinary
from .rules import Check, Context, Rule
from .tables import is_title


# ── Check digits ────────────────────────────────────────

def rrn_checksum(d: str, foreign: bool = False) -> bool:
    total = sum(int(c) * w for c, w in zip(d, (2, 3, 4, 5, 6, 7, 8, 9, 2, 3, 4, 5)))
    check = (11 - total % 11) % 10
    return (check + 2 * foreign) % 10 == int(d[12])


def business_checksum(d: str) -> bool:
    total = sum(int(c) * w for c, w in zip(d, (1, 3, 7, 1, 3, 7, 1, 3, 5))) + int(d[8]) * 5 // 10
    return (10 - total % 10) % 10 == int(d[9])


# ── Numbers ─────────────────────────────────────────────

def _resident(foreign: bool) -> Check:
    def check(m: re.Match, c: Context):
        d = _digits(m.group())
        g = int(d[6])
        if (g in (5, 6, 7, 8)) != foreign:
            return None
        century = {9: 1800, 0: 1800, 1: 1900, 2: 1900, 5: 1900, 6: 1900}.get(g, 2000)
        keyword = re.search(r"주민|외국인\s*등록|등록번호|신분", c.before(25))
        if not _valid_date(century + int(d[:2]), int(d[2:4]), int(d[4:6])):
            # With a label this may be a typo or a wrongly written number, so keep it.
            if _valid_date(1904, int(d[2:4]), int(d[4:6])) and (keyword or "-" in m.group()):
                return bool(keyword), "주민·외국인등록번호 형식이지만 생년과 성별자리가 맞지 않음"
            return None
        if "*" in m.group() or len(d) < 13:
            return False, "뒷자리 일부가 가려진 형식"
        if rrn_checksum(d, foreign):
            return True, "날짜와 검증번호가 맞음"
        # Numbers issued since October 2020 have random last digits, so the check digit may not match.
        if "-" in m.group() or keyword:
            return True, "날짜와 형식이 맞음 (검증번호는 불일치)"
        return False, "날짜는 맞지만 검증번호가 불일치"
    return check


_BANK = (r"국민|신한|우리|하나|농협|기업|산업|수협|신협|새마을금고|우체국|SC제일|씨티|카카오뱅크|케이뱅크|토스뱅크|"
         r"대구|부산|경남|광주|전북|제주|iM뱅크|아이엠뱅크|저축은행|카뱅|케뱅|토스|카카오|SC|시티|농축협|축협|미래에셋|키움")
_ACCOUNT_WORD = re.compile(rf"계좌|통장|입금|송금|이체|예금주|위탁|(?:{_BANK})(?:은행|뱅크|증권)?|은행|증권", re.I)


def _account(m: re.Match, c: Context):
    raw = m.group("v") if "v" in m.re.groupindex else m.group()
    d = _digits(raw)
    if not 10 <= len(d) <= 16:
        return None
    if re.fullmatch(r"\d{6}-\d{7}", raw) and _valid_date(1904, int(d[2:4]), int(d[4:6])):
        return None  # resident, foreigner and corporate registration number formats
    if re.fullmatch(r"[2-69]\d{3}([ -])\d{4}\1\d{4}\1\d{4}", raw):
        return None  # card number format
    if _ACCOUNT_WORD.search(c.before(30)) or re.match(rf"\s*(?:번)?\s*\(?\s*(?:계좌|통장|{_BANK})", c.after(15), re.I):
        return True, "계좌 문맥의 번호"
    if raw.count("-") >= 2:
        return False, "계좌번호와 비슷한 형식"
    return None


def _business(m: re.Match, c: Context):
    keyword = re.search(r"사업자|법인\s*등록", c.before(20))
    d = _digits(m.group())
    if len(d) == 13:
        return (True, "법인등록번호 문맥") if keyword else None
    if business_checksum(d) and (keyword or "-" in m.group()):
        return True, "사업자등록번호 검증번호가 맞음"
    return (False, "사업자등록번호 문맥이지만 검증번호가 불일치") if keyword else None


def _license(m: re.Match, c: Context):
    if m.group()[:2].isdigit() and not (11 <= int(m.group()[:2]) <= 28):
        return (True, "면허 문맥의 번호") if "면허" in c.before(20) else (False, "운전면허번호와 비슷한 형식")
    return True, "운전면허번호 형식과 지역 코드가 맞음"


def _passport(m: re.Match, c: Context):
    if re.search(r"여권|passport", c.before(25), re.I):
        return True, "여권 문맥의 번호"
    return False, "여권번호와 비슷한 형식"


def _customs(m: re.Match, c: Context):
    if re.search(r"통관|부호|수하인|수입자", c.before(30)):
        return True, "개인통관고유부호 항목의 값"
    return False, "개인통관고유부호와 비슷한 형식"


def _road(m: re.Match, c: Context):
    if re.search(r"주소|배송|거주|자택|댁|[시군구]\s?$", c.before(20)):
        return False, "도로명 주소와 비슷한 형식"
    return None


# ── Names ───────────────────────────────────────────────

_SURNAMES = ("김이박최정강조윤장임한오서신권황안송류전홍고문양손배백허유남심노하곽성차주우구민진지엄채원천방공"
             "현함변염여추도소석선설마길연위표명기반왕금옥육인맹제모탁국어은편용예경봉사부가복태목형피두감음빈동온호범"
             "좌팽승간상시갈단견당화창로라포렴란랑난낭돈묘순애야운증초춘탄판평풍필해환후흥나라옹완십별루매뇌궁")
_COMMON = set("김이박최정강조윤장임한오서신권황안송류전홍고문양손배백허유남심노하곽성차주우구민진지엄채원천방공현함변염여추도소석선설")
_COMPOUND = "남궁|황보|제갈|사공|선우|서문|독고|동방|망절|어금|강전|장곡|소봉|무본|황목"
_NAME = rf"(?:(?:{_COMPOUND})[가-힣]{{1,2}}|[{_SURNAMES}][가-힣]{{1,2}})"
_GIVEN = set("가강건겸경계고관광교구국권규균근금기길나난남내노누다단달담대덕도동두라란람래련렬령례로록롱루류륜률름리린림마만명모목무문미민"
             "바박반배백범벽별병보복봉부비빈사산상새서석선설섭성세소솔송수숙순슬승시식신실심아안애양언여연열영예오옥온완요용우욱운웅원"
             "월위유윤율은을음의이익인일임자잔장재전정제조종주준중지진찬창채천철청초춘충치칠탁태택하학한해향허헌혁현형혜호홍화환"
             "황효후훈휘흠희")
# words that start with a surname and look like names but are not
_NOT_NAMES = set("""
필수 한자 전송일 이용 이용자 이용료 이용권 이자 이자율 이자액 이체 이체일 이체액 이력 이메일 이전 이후 이상 이하 이내 이번 이번달 이름 이의 이동 이미 이유 이사 이사회 이벤트
정보 정보의 정상 정산 정산일 정기 정지 정책 정정 정확 정확한 정당 정도 정부 정식 주소 주소지 주민 주문 주문자 주식 주택 주요 주의 주거 주거지 주주 주관
신용 신용도 신용정 신청 신청서 신청인 신청자 신청일 신규 신분 신분증 신고 신고서 신고인 신속 신속한 신탁 신한 전화 전화번 전체 전달 전자 전송 전문 전용 전세 전액 전산 전월 전년
고객 고객님 고객명 고객센 고지 고지서 고정 고유 고용 고용인 문의 문서 문자 문제 성명 성함 성별 성인 성공 성과 유효 유선 유의 유지 유형 유출 유가 유의사
조회 조건 조정 조치 조사 조합 조합원 조속 조속한 안내 안내문 안내서 안전 안전한 안녕 안녕하 연락 연락처 연체 연체료 연체율 연체금 연계 연결 연간 연금 연장 연소득 연봉 연도
최근 최종 최대 최소 최초 최고 최저 최신 지급 지급일 지급액 지점 지점장 지정 지연 지원 지원금 지역 지인 지금 지난 지난달 지난주 지참 지체
방문 방문자 방법 방지 방침 공지 공제 공인 공인인 공동 공식 공유 공공 공급 공급자 구매 구매인 구매자 구분 구성 구좌 우대 우리 우편 우선 우체국 원금 원리금 원본 원활 원활한 원하
강화 강남 강북 강원 강원도 서울 서울시 서비스 서류 서명 서면 서초 서초구 부산 부산시 부서 부서장 부동산 부부 부모 부모님 대구 광주 경기 경기도 경남 경북 경우 경영 경고 경력 경로
인증 인출 인원 인적 인사 인정 인상 인천 국민 국내 국가 국외 국세 국세청 은행 은행원 은행명 기본 기간 기업 기업은 기준 기존 기타 기록 기한 기관 기재 기일 금액 금융 금융사 금리 금일 금월
장기 장애 장애인 장치 장소 임대 임대인 임대료 임차 임차인 임시 임직원 임원 한도 한국 한글 한편 한화 오전 오후 오류 오늘 오시 권한 권리 권유 권고 황색 홍보 배송 배송지 배우자 배당 배당금
손해 손해액 손실 손님 백만 백만원 허위 허용 허가 남성 남은 남편 심사 심사역 심사자 심야 노동 노출 하나 하단 하락 하반기 하시 차량 차감 차액 차주 차용 차용인 차이 차단 차장 과장 부장 대리
민원 민원인 민감 민감한 민사 민간 주시 주시기 확인 본인 자택 번호 거주 이송 식별 발송 공무 공무원 정비사 별도 별도로 신원 상황 출장 출장지 공탁 공탁자 공탁금 장학 장학금 도서관 고소장 천도교 천주교 원불교 방화벽 금원 부서인 페이지 명단 매달 매월 원화 이수 이수한 사건 사건명 특정 배상 위탁자 소환장 감사실 선임의 주호소 입사 입사일 퇴사일 총무 등록 결제 월요일 연구 교수 학장 실장 영향 성실 약제팀 고도화 지도 안녕하세요 인사 인사팀 해당 진행 진단 진단서 진단비 진료 진료비 진위 채권 채권자 채무 채무자 채널 채용 천만 천만원 현금 현재 현황 현장 현지 현대 함께 변경 변경일 변동 변제 여권 여러 여부 여신 여성
추가 추천 추천인 추심 추후 도착 도로 도용 도움 도시 소득 소득세 소멸 소유 소유자 소유주 소송 소비 소비자 소속 석사 선택 선정 선물 설명 설명서 설정 설치 설계 설계사 마감 마지막 마케팅 마이너
표시 표준 명의 명의인 명의자 명세 명세서 반환 반드시 반영 반품 제공 제출 제출일 제도 제목 제한 제휴 제품 모든 모두 모바일 모집인 예금 예금주 예정 예정일 예약 예약자 예약금 예방 경과 사고 사업 사업자 사용 사용자 사항 사유 사본 사원 사전 사기 사기범
부탁 부탁드 부담 부담금 부여 부과 가입 가입자 가입일 가능 가능한 가족 가맹점 가상 가격 가까운 복사 복구 형식 형태 피해 피해자 피보험 피보험자 감사 감사합 감면 감액 동의 동의서 동일 동일한 동봉 온라인
상환 상환일 상환액 상담 상담원 상담사 상품 상품명 상세 상태 상기 상속 상속인 상속자 시간 시행 시스템 시작 시장 시점 당사 당행 당일 당월 당부 화면 화재 화요일 창구 창구에 로그인 로그 라며 포함 포인트 연구원 전담 전담자 담당자 관리자 책임자
가해자 후배 천원 기사 상무 고모 고모부 이모 이모부 권사 집사 전도사 필리핀 여기 거기 사장 사모 주임 매니저 신부 목사 선배 장모 상사 신령 부산비 남자 여자 방과후 모임 동네 동네로 오셔서 사무팀 기획부 위해 위한 위하 위원 위원장 위탁 위임 위임장 위반 위치 위험 강사 강의 간호사 운전자 피해자 원고 피고 성명은 주소는 이는 이를 이에 이와 이어 이런 이러한 이것 이곳 현행 장비 장부 정관 구조 구축 기술 기능 기여 기초 전략 전망 전반 전후 전국 전일 조직 조세 신뢰 신설 유동 유럽 유로 고액 고위험 고금리 성장 성능 문구 문항 안정 안정적 방식
""".split())
_JOSA = r"(?:은|는|이|가|을|를|의|에게|께서는|께서|께|이고요|과|와|도|로|으로|이며|이고|입니다|이라|님|씨|군|양)"
_TITLE = r"(?:고객님|고객|회원님|회원|님|씨|귀하|대리|과장|차장|부장|팀장|주임|사원|대표|지점장|상담원|상담사|매니저|선생님|선생|교수|변호사|설계사|심사역|강사|학생|간호사|행원|계장|상무|전무|이사|주무관|수석|책임|선임|실장|국장|소장|원장|본부장|반장|의사|기사|세무사|회계사|노무사|박사|위원|조교|교사|프로)"
_PERSON_LABEL = (r"(?:성\s{0,6}명|성\s{0,6}함|이\s{0,6}름|(?:고객|회원|주문자|구매자|입금자|수취인|예금주|직원|대표자)\s?명|예금주|계약자|피보험자|가입자|수익자|채무자|채권자|차주|(?:연대)?보증인|신청인|신청자|대표자|"
                 r"(?:환자|예약자|입금자|신청인|신청자|담당자|학생|보호자|수령인|발신자|수신자|대출자|조합원|교육생|참가자|지원자)\s?명|수신|참조|인계자|인수자|기안자|결재자|문의자|상담자|요청자|제출인|제출자|보고자|승인자|접수자|처리자|책임자|관리자|이용자|사용자|발신자|수신자|참가자|지원자|대상자|방문자|"
                 r"참석자|담당의|수검자|소유자|근로자|사고자|발신|환자\s?본인|청구인|위임인|수임인|증인|피의자|고소인|피고소인|변호인|(?:담당\s?)?(?:변호사|주무관|교사|의사|기사)|담임|보호자|학부모|자녀|학생|교육생|예약자|투숙객|탑승자|가해자|목격자|세대주|"
                 r"담당자|명의자|명의인|수취인|받는\s?(?:분|사람)|보내?[는낸]\s?(?:분|사람)|상속인|배우자|대리인|환자|작성자|임대인|임차인|매도인|매수인|원고|피고인?|피해자|운전자|의뢰인|수령인|수하인|구매자|주문자|주문하신\s?분|판매자|입금자|송금인|발신인|수신인|대출자|사무관|간호사|요원|고객|회원|직원|상담원|상담사|설계사|본인)")


# '보호자 성함은 ○○○': the name follows the second label, so the first label must not take '성함' as the name.
_LABEL_AGAIN = r"(?!(?:성\s?함|성\s?명|이\s?름)(?:[은는이을]|\s|[:|]|$))"
_IS_NAMED = r"(?:이다|이에요|예요|인데|이신데|이시)"


def _looks_like_name(name: str) -> bool:
    if name in _NOT_NAMES or name[:2] in _NOT_NAMES and len(name) == 3 and name[2] in "은는이가을를의에도로와과별률율용":
        return False
    given = name[2:] if name[:2] in _COMPOUND.split("|") and len(name) > 2 else name[1:]
    return _given(given) and (all(c in _GIVEN for c in given) or not strictly_ordinary(name))  # not 강연회 or 강우량


def _name_like(name: str) -> bool:
    """The same for names with any surname."""
    return all(c in _GIVEN for c in name[1:3]) or len(name) == 3 and _given(name[1:]) and not strictly_ordinary(name)


def _given(given: str) -> bool:
    """Can it be a given name? Uncommon syllables, as in 종필 or 갑수, count when people really have that name."""
    return all(c in _GIVEN for c in given) or given_count("-" + given) > 0


# Labels at the start of a line, followed by a colon. Not names.
_LABEL_WORD = re.compile(rf"(?:{_PERSON_LABEL}|.*(?:일자|일시|날짜|시간|장소|내용|제목|번호|시설명|회사명|기관명|상품명|부서|직위|직책|소속|금액|비고|사유|목적|기간|구분|유형|상태|결과|항목|서류|안내|요청|주소|이메일)|.*(?:장|자|원|객|인|회|품|설|사|병|계|법|서|문|주|업|점)명)$")
_INSTITUTION_IN = re.compile(r"(?:신청|임차|임대|상속|대리|보증|매도|매수|의뢰|수취|명의|발신|수신|고용|청구|송금|수하|위임|수임|채무|채권|외국|한국|장애|관리|고소|법|본|개|지|증)인$")


def _threshold(name: str, c: Context) -> bool:
    """'700점 이상인 고객', '900점 사이': a condition, not a person called 이상인."""
    return re.fullmatch(r"(?:이상|이하|미만|초과|이내)인|사이", name) is not None and re.search(r"(?:\d|[점원세살회건%급월년만억천일개명])\s?$", c.before(4)) is not None


def _word(m: re.Match, c: Context) -> str:
    """The space-separated Korean chunk that contains the candidate."""
    return m.group("v") + re.match(r"[가-힣]{0,12}", c.after(12)).group()


def _sure(name: str) -> bool:
    """A rare name that can also be read as an ordinary word stays suspected, even with a cue."""
    return not noun_like(name)


# what customers do or have, as in '고객 ○○○ 상담'
_DEALS = "상담|문의|방문|내방|신청|접수|요청|통화|연락|계좌|대출|계약|가입|해지|민원|본인|명의"


def _statement(name: str, m: re.Match, c: Context) -> bool:
    """Is it a statement such as '고객 대상이며' (is for customers)? What follows a name field ('성명은 …이며') is a name."""
    if name[2:] == "임" and name[0] in "봉맹탁빈피편옥왕육좌마길목" and given_count(name) >= 10 and re.match(rf"{_JOSA}?\s(?:{_DEALS})", c.after(12)):
        return False  # '고객 봉정임 상담': a sentence that ends in 임 has nothing after it
    return noun_is(name, _word(m, c)) and not re.search(r"(?:명|성\s?함|이\s?름)\s?(?:은|는|이|인)?\s{0,3}$", c.before(12))


def _any_after_name_label(m: re.Match, c: Context):
    """A value written in a name field, as in '성명: ○○○'. Rare surnames and foreign names are accepted."""
    name = m.group("v")
    if name in _NOT_NAMES or _LABEL_WORD.match(name) or is_title(name) or name in ("미정", "없음", "해당없음", "미상", "본인", "동일", "비공개", "확인", "필수"):
        return None
    if re.search(r"명$|성\s?함$|이\s?름$|(?:분|사람)$", m.group("label")):
        return True, "이름 항목의 값"
    return False, "사람을 적는 칸의 값"


def _spaced_name(m: re.Match, c: Context):
    """Letters set apart, as in '성명: 박 서 연'. Headings such as '안 내 문' are dropped."""
    name = re.sub(r"\s", "", m.group("v"))
    if name in _NOT_NAMES or _LABEL_WORD.match(name) or is_title(name) or not _looks_like_name(name) or everyday(name, name, cue=True):
        return None
    field = bool(re.search(r"[:|\t]", m.group("sep")))
    if not field and len(m.group("v").split()) < 3:
        return None  # '고객 이 용한'
    return field and _sure(name), "이름 항목에 띄어 쓴 이름"


def _rare_after_label(m: re.Match, c: Context):
    name = m.group("v")
    if name in _NOT_NAMES or name[:2] in _NOT_NAMES or _LABEL_WORD.match(name) or not _name_like(name) or everyday(name, _word(m, c), cue=True) or _statement(name, m, c):
        return None
    return False, "사람을 가리키는 말 뒤의 드문 성씨"


def _speaker(m: re.Match, c: Context):
    name = m.group("v")
    if name in _NOT_NAMES or name[:2] in _NOT_NAMES or _LABEL_WORD.match(name) or name[-1] in "자일명" and name[:2] + "자" in _NOT_NAMES:
        return None
    if not _given(name[1:]):
        return None
    return name[0] in _COMMON, "대화나 발신인 표시의 이름"


def _person_label(m: re.Match, c: Context):
    name = m.group("v")
    if name in _NOT_NAMES or _LABEL_WORD.match(name) or is_title(name):
        return None
    if ":" in m.group("sep") or "|" in m.group("sep"):
        return True, "이름 항목의 값"
    if m.group("sep").strip() == "이" and strictly_ordinary(name):
        return None  # '이름이 이상한 파일'
    if _looks_like_name(name) and not everyday(name, _word(m, c), cue=True) and not _statement(name, m, c):
        return _sure(name), "사람을 가리키는 말 뒤의 이름"
    return None


def _person_title(m: re.Match, c: Context):
    name = m.group("v")
    if _threshold(name, c):
        return None
    if name in _NOT_NAMES or name[:2] in _NOT_NAMES and not _looks_like_name(name):
        return None
    if len(name) == 2 and not _looks_like_name(name) or len(name) == 3 and name[2] in "대팀과":
        return None
    if everyday(name, name, cue=True):
        return None
    return _sure(name), "호칭이나 직함이 붙은 이름"


def _person_any(m: re.Match, c: Context):
    # Surnames not on the list and foreign names. Never confirmed.
    name = m.group("v")
    if _threshold(name, c) or name[:2] in _NOT_NAMES or name in _NOT_NAMES or _INSTITUTION_IN.search(name) or re.search(rf"(?:{_TITLE}|자|사|원|장|머|버|주)$", name) or everyday(name, name, cue=True):
        return None
    return False, "호칭이 붙었지만 드문 성씨"


def _person_intro(m: re.Match, c: Context):
    return (True, "자기소개나 발신인 표시의 이름") if _looks_like_name(m.group("v")) else None


def _person_adjacent(m: re.Match, c: Context):
    name = m.group("v")
    if not _looks_like_name(name) or everyday(name, name, cue=True):
        return None
    return _sure(name), "연락처나 식별번호와 붙어 있는 이름"


def _person_bare(m: re.Match, c: Context):
    """A name with no cue around it. It must be a common surname with a common given name, and not readable as an ordinary word."""
    name = m.group("v")
    if _threshold(name, c) or name[0] not in _COMMON or not _looks_like_name(name) or name in _NOT_NAMES:
        return None
    score = name_score(name)
    if score < 5 or score < 400 and ordinary(_word(m, c)) or score < 3000 and ordinary(name):
        return None
    return False, "이름과 비슷한 낱말"


# ── Credit and health facts ─────────────────────────────

_UNIT = r"(?:조|억|천만|백만|십만|만|천|백|십)"
_NUMERAL = r"[일이삼사오육칠팔구십백천]"
MONEY = rf"(?:(?<![가-힣])(?:{_NUMERAL}{{1,7}}\s?[만억조]\s?){{1,3}}(?:{_NUMERAL}{{1,7}}\s?)?원|₩\s*\d(?:[\d,]{{0,17}}\d)?|(?:\d[\d,]{{0,18}}(?:\.\d{{1,4}})?\s?{_UNIT}\s?){{1,6}}(?:\d[\d,]{{0,8}}\s?)?원?|\d[\d,]{{0,18}}\s?원)"
# Keep the label gap narrow so it cannot swallow a currency code or an exchange-rate label.
_FX_GAP = r"[ \t]?(?:은|는|이|가)?[ \t]?[:：|]?[ \t]{0,3}(?:(?:약|총|현재|미화)[ \t]?){0,2}"
_FX_NUMBER = r"(?:\d{1,3}(?:,\d{3}){1,5}|\d{1,18})(?:\.\d{1,2})?(?!\d|[.,]\d)"
_FX_CODE = r"(?:USD|EUR|JPY|CNY|CNH|RMB|GBP|SGD|HKD|AUD|CAD|CHF|NZD|TWD|THB|VND)"
_FX_SIGN = r"(?:(?:US|HK|[SAC])?\$|[€¥£])"
_FX_WORD = r"(?:(?:미국\s?|미|홍콩\s?|싱가포르\s?|호주\s?|캐나다\s?)?달러|유로화?|엔화?|위안화?|파운드화?|스위스\s?프랑|불(?![이가]))"
# 1만 2천 달러, 5만 달러, 1.5만 달러
_FX_KOREAN = rf"(?:\d[\d,]{{0,11}}(?:\.\d{{1,4}})?[ \t]?{_UNIT}[ \t]?){{1,4}}(?:\d[\d,]{{0,8}}[ \t]?)?"
# '외화예금 USD 1,000 이상 가입 시' is a condition, not what someone holds.
_FX_CONDITION = r"(?![ \t]?(?:부터|(?:이상|이하|미만|초과)[ \t]?(?:부터|이면|이어야|이신|인[ \t]|일[ \t]?(?:때|경우)|시(?![가-힣])|유지|필요|고객|가입|예치|입금|신규|거래)))"
_FX_MONEY = (rf"(?:(?:{_FX_CODE}[ \t]?{_FX_SIGN}?|{_FX_SIGN})[ \t]?{_FX_NUMBER}(?:[ \t]?(?:{_UNIT}[ \t]?)?달러|(?![A-Za-z]|[ \t]?(?:원|%|개월|년|월|일|주|회|건|{_UNIT})))"
             rf"|(?:{_FX_KOREAN}|{_FX_NUMBER}[ \t]?)(?:{_FX_WORD}|{_FX_CODE})(?=$|[^\w]|은|는|이|가|을|를|의|에|로|씩|과|와|만|도|정도|쯤|라고|인데|입))")
_GAP = r"[^\d\n.;:₩]{0,14}[:]?\s{0,3}(?:약\s?)?"
# Periods in digits or in words: 2개월, 두 달, 석 달, 보름, 삼 개월, 수개월
_PERIOD = (r"(?:(?:\d{1,4}|한|두|세|석|네|넉|다섯|여섯|일곱|여덟|아홉|열|열한|열두|몇|여러)\s?(?:달|주|개월|차례|번)|(?:일|이|삼|사|오|육|칠|팔|구|십|십일|십이|수)\s?개월"
           r"|\d{1,4}\s?(?:회|일|건|년)|하루|이틀|사흘|나흘|닷새|열흘|보름|일주일|반년)")
_OVERDUE_TERMS = re.compile(r"\s?(?:이\s?|가\s?)?(?:하면|되면|한다면|된다면|이면|시(?![가-힣])|발생\s?시|(?:할|될|한|된|하는|되는|발생할|발생한|했을|됐을|되었을)\s?(?:경우|때|시)|(?:중인?|한|된|하신)\s?(?:고객|회원|분|차주|사람|자)(?:들)?(?:은|는|도|께|에게|이라면))")
_OVERDUE_NOT = re.compile(r"이?\s?아(?:니|닌|님|닙)|[가-힣]{0,2}던?\s?(?:적|일)[이은]?\s?없")


def _overdue(bare: bool) -> Check:
    """Overdue debt. bare means the text gives no period or amount, so it counts only when a person is identified nearby."""
    reason = "연체·채무불이행 사실"
    check = fact("ko", reason)

    def run(m: re.Match, c: Context):
        general = _OVERDUE_TERMS.match(c.text, m.start("v") + m.group("v").rfind("연체") + 2)
        if general and (bare or not c.identity_in_sentence()):
            return None
        if bare:
            if not c.near_identity(80) or _OVERDUE_NOT.match(c.after(18)):
                return None
            if not c.identity_in_sentence():
                return False, f"{reason}, 가까이에 개인을 식별하는 정보가 있음"
        return check(m, c)
    return run


def _income_change(m: re.Match, c: Context):
    """New amount after '5천만원에서'. The word that makes it general, such as '평균' (average), is before the label."""
    before = c.text[max(0, m.start() - 24):m.start()].rsplit("\n", 1)[-1]
    if not c.identity_in_sentence() and re.search(r"(?:평균|중위|최대|최소|최저|최고|예시|기준)[^\n.]{0,8}$", before):
        return None
    return c.near_identity(), "이전 또는 현재 소득 금액"


# '주' also means weeks: '투자 12주' and '강의 8주' are not holdings.
_WEEKS = (r"(?:(?:모의|실전|장기|단기|가치|소액|재활|온라인|주식)?(?:투자|강의|강좌|교육|과정|수업|스터디|기초|초급|중급|고급|입문|심화|실습|공부|학습|연습|훈련|프로그램|코스|챌린지|치료|재활|운동|상담|거래|매매|정지|제한|기간)"
          r"|최근|지난|향후|이후|앞으로|매주|최소|최대|평균)")
_COUNT = r"\d[\d,]{0,9}\s?주(?![차간])"
_HOLDING = rf"(?P<v>(?!{_WEEKS}\s?\d)(?:[가-힣A-Za-z&][가-힣A-Za-z&.-]{{1,14}}|[A-Z]{{3,8}}\s?\d{{2,3}}(?=\s))(?:\s?\([\dA-Z]{{4,6}}\))?\s?{_COUNT})"
_HOLDING_END = r"(?=[ \t]*(?:$|[\n,.;。/|)(+·]|및\s)|[와과]\s|하고\s|입니다|이며|이고|임(?![가-힣]))"
_STOCK_LABEL = r"(?<!\w)주식(?:[ \t]?(?:보유|종목|현황|내역))?(?:은|는)?(?:[ \t]*[:：|–-][ \t]*|[ \t]+)"
_INCOME = r"(?:연\s?소득|월\s?소득|소득\s?(?:금액|총액)?|연봉|월급|급여|월\s?수입|연\s?수입)"


def _next_holding(m: re.Match, c: Context):
    """Second and later items in '주식 삼성전자 100주, 현대차 50주'. The line must be about stocks, because '치료 2주, 재활 4주' is written the same way."""
    line = c.text[max(0, m.start() - 120):m.start()].rsplit("\n", 1)[-1]
    if not c.person_in_sentence() or not re.search(r"주식|종목|보유|매수|매도", line):
        return None
    return c.near_identity(), "주식 보유 수량"


def _field(reason: str) -> Check:
    """A field on its own line, such as '잔액: 1,234,567원' under '고객명: 박서연'."""
    check = fact("ko", reason)
    return lambda m, c: check(m, c) if c.near_identity() else None


def _balance(reason: str) -> Check:
    """A bare 잔액. A person in the same sentence is enough. With only a suspected name, as in '박서연 잔액 50,000원', the amount is suspected too."""
    check = fact("ko", reason)

    def run(m: re.Match, c: Context):
        if c.person_in_sentence():
            return check(m, c)
        if c.likely_name_in_sentence() and check(m, c):
            return False, f"{reason}, 이름과 비슷한 낱말이 같은 문장에 있음"
        return None
    return run


_BALANCE_GAP = r"(?:\([^()\n]{1,16}\)\s?)?(?:약|총)?\s?"
# The lookahead plus backreference takes the whole amount, so the condition after it is always seen. '잔액 1,000원 이상부터' is a condition, not a balance.
_BALANCE = (rf"(?=(?P<v>{MONEY}|\d{{1,3}}(?:,\d{{3}}){{1,4}}(?![\d,]|\s?(?:점|P\b))))(?P=v)"
            r"(?!\s?(?:부터|(?:이상|이하|미만|초과)\s?(?:부터|이면|이어야|이신|인\s|일\s?(?:때|경우)|시(?![가-힣])|유지|필요|고객)))")


def _facts(kind: str, reason: str, *patterns: str) -> list[Rule]:
    return facts("ko", kind, reason, *patterns)


def _named(kind: str, reason: str, *patterns: str) -> list[Rule]:
    """Facts written in words that product pages use too, such as '한도 500만원'. Only when a person is identified in the same sentence."""
    return [Rule(kind, re.compile(p, re.I), named(fact("ko", reason)), 38, needs_identity=True) for p in patterns]


_DISEASE = (r"(?:당뇨병?|고혈압|(?:위|폐|간|대장|유방|갑상선|췌장|전립선|자궁|자궁경부|혈액|신장|방광|난소)암|뇌종양|백혈병|우울증|조현병|조울증|공황장애|"
            r"불면증|치매|뇌졸중|뇌경색|뇌출혈|심근경색|협심증|부정맥|간염|간경변|결핵|뇌전증|디스크|에이즈|HIV|파킨슨병?|천식)")
_LOAN = (r"(?:주택담보대출|담보대출|신용대출|전세자금대출|전세대출|학자금대출|사업자대출|마이너스\s?통장|카드론|현금서비스|대출|채무|부채|할부금)"
         r"\s?(?:원금|잔액|잔금|총액|금액|금)?")

RULES: tuple[Rule, ...] = (
    *common_rules("ko"),
    Rule("RRN", re.compile(rf"{_NUM_L}\d{{6}}\s?-?\s?[0-49](?:\d{{6}}|\d{{0,5}}\*{{1,6}}){_NUM_R}(?!\*)"), _resident(False), 100),
    Rule("FRN", re.compile(rf"{_NUM_L}\d{{6}}\s?-?\s?[5-8](?:\d{{6}}|\d{{0,5}}\*{{1,6}}){_NUM_R}(?!\*)"), _resident(True), 100),
    # Rear digits split into groups, only after a label
    Rule("RRN", re.compile(rf"(?:주민|외국인)\s?(?:등록)?\s?번호[^\d\n]{{0,10}}(?P<v>\d{{6}}\s?-?\s?[0-49](?:[ -]?\d){{6}}){_NUM_R}"), _resident(False), 100),
    Rule("FRN", re.compile(rf"(?:주민|외국인)\s?(?:등록)?\s?번호[^\d\n]{{0,10}}(?P<v>\d{{6}}\s?-?\s?[5-8](?:[ -]?\d){{6}}){_NUM_R}"), _resident(True), 100),
    Rule("DRIVER_LICENSE", re.compile(
        rf"(?:{_NUM_L}\d{{2}}|(?:서울|부산|경기|강원|충북|충남|전북|전남|경북|경남|제주|대구|인천|광주|대전|울산)\s?(?:\d{{2}})?)"
        rf"[- ]\d{{2}}-\d{{6}}-\d{{2}}{_NUM_R}"), _license, 85),
    Rule("PASSPORT", re.compile(r"(?<![A-Za-z\d-])[MSRODG](?:\d{8}|\d{3}[A-Z]\d{4})(?![A-Za-z\d-])"), _passport, 60),
    Rule("PASSPORT", re.compile(r"(?<![A-Za-z\d-])[A-Z]{2}\d{7}(?![A-Za-z\d-])"), _passport, 58),
    Rule("DRIVER_LICENSE", re.compile(rf"면허증?\s?(?:번호)?[^\d\n]{{0,6}}(?P<v>\d{{2}}-\d{{1,2}}-\d{{6}}-\d{{2}}){_NUM_R}"), _always("면허 항목의 값"), 86),
    Rule("HEALTH_ID", re.compile(rf"(?:건강\s?보험|건보|국민\s?연금|요양기관)[^\d\n]{{0,20}}(?P<v>\d{{8,11}}){_NUM_R}(?!\s?원)"), _always("건강보험·국민연금 문맥의 번호"), 84),
    Rule("HEALTH_ID", re.compile(rf"{_NUM_L}(?P<v>\d{{11}}){_NUM_R}(?=[^\d\n]{{0,12}}(?:건강\s?보험|국민\s?연금))"), _always("건강보험·국민연금 문맥의 번호"), 84),
    Rule("PASSPORT", re.compile(r"(?:여권|passport)\s?(?:번호|No\.?)?\s?[:=]?\s?(?:은|는)?\s?(?P<v>[A-Z]{2}\d{7})(?![A-Za-z\d])", re.I), _always("여권번호 항목의 값"), 93),
    Rule("PHONE", re.compile(
        rf"(?:(?<![\dA-Za-z])(?<!\d-)|(?<=\())(?:(?:\+|(?<!\d ))82[ -]?\(?0?\)?|0)(?:1[016-9]|50\d|70|2|3[1-3]|4[1-4]|5[1-5]|6[1-4])"
        rf"[)\-. ]{{0,2}}\d{{3,4}}[\-. ]?\d{{4}}{_NUM_R}"), _always("전화번호 형식"), 80),
    Rule("BUSINESS_NO", re.compile(rf"{_NUM_L}(?:\d{{3}}-\d{{2}}-\d{{5}}|\d{{10}}|\d{{6}}-?\d{{7}}){_NUM_R}"), _business, 88),
    Rule("ACCOUNT", re.compile(rf"{_NUM_L}(?:\d{{2,6}}(?:-\d{{1,8}}){{1,4}}|\d{{10,16}}){_NUM_R}"), _account, 55),
    # Account numbers written with spaces count only right next to a bank name or '계좌' (account).
    Rule("ACCOUNT", re.compile(
        rf"(?:(?:{_BANK})(?:은행|뱅크|뱅킹|증권)?|계좌(?:번호)?)(?:은|는)?\s?[:]?\s?(?P<v>\d{{2,6}}(?:[ -]\d{{2,8}}){{2,4}}){_NUM_R}", re.I), _account, 56),
    Rule("ACCOUNT", re.compile(rf"{_NUM_L}(?P<v>\d{{2,6}}(?:[ -]\d{{2,8}}){{2,4}})(?=\s?(?:{_BANK}))", re.I), _account, 56),
    Rule("VEHICLE", re.compile(r"(?<![\d가-힣])(?:[가-힣]{2}\s?)?\d{2,3}[가나다라마거너더러머버서어저고노도로모보소오조구누두루무부수우주바사아자허하호배]\s?\d{4}(?!\d|[,-]\d|\s?(?:원|만|억|년))"),
         _always("차량번호 형식"), 65),
    # Six digits in a row, as in '생년월일 900305'. The next rule would read them as the year 9003.
    Rule("BIRTH_DATE", re.compile(
        r"(?:생\s{0,3}년\s{0,3}월\s{0,3}일|생년|생일|출생일?|Date\s?of\s?Birth|DOB|주민\s?(?:등록)?\s?번호\s?앞\s?(?:6\s?|여섯\s?)?자리)[^\d\n]{0,10}(?P<v>(?P<y>\d{2})(?P<m>\d{2})(?P<d>\d{2}))(?![\d*]|-\d)", re.I), birth_check("생년월일 문맥의 날짜"), 76),
    Rule("BIRTH_DATE", re.compile(
        r"(?:생\s{0,3}년\s{0,3}월\s{0,3}일|생년|생일|출생일?|Date\s?of\s?Birth|DOB)[^\d\n]{0,10}(?P<v>(?P<y>\d{4}|\d{2}|\d(?=년))\s?[-./년]?\s?(?P<m>\d{1,2})\s?[-./월]?\s?(?P<d>\d{1,2})일?)(?!\d)", re.I), birth_check("생년월일 문맥의 날짜"), 75),
    Rule("BIRTH_DATE", re.compile(
        r"(?<!\d)(?P<v>(?P<y>\d{4}|\d{2})\s?[-./년]\s?(?P<m>\d{1,2})\s?[-./월]\s?(?P<d>\d{1,2})일?)(?=\s?(?:생(?![가-힣])|생(?:이|인)|출생|태어|인?[^\d\n.]{0,10}생년월일))"), birth_check("생년월일 문맥의 날짜"), 75),
    Rule("ADDRESS", re.compile(
        r"(?<![가-힣])(?:(?:서울|부산|대구|인천|광주|대전|울산|세종|경기|강원|충청?[북남]|전라?[북남]|경상?[북남]|제주)"
        r"(?:특별자치시|특별자치도|특별시|광역시|도|시)?\s{1,2}(?:[가-힣]{1,5}[시군구]\s{1,2}){0,2}|(?:[가-힣]{1,5}[시군구]\s{1,2}){1,2})"
        r"(?:[가-힣]{1,6}[읍면]\s{1,2})?[가-힣]{1,8}\d{0,3}(?:대로|로|길|동|리|가)(?:\s?\d{1,4}(?:번?가?길|가))?\s?\d{1,5}(?:-\d{1,4})?(?:번지)?"
        r"(?:,?\s?(?:\([가-힣\d, ]{1,20}\)\s?)?(?:[가-힣A-Za-z\d]{1,15}\s?)?(?:\d{1,4}동\s?)?\d{1,5}호|,?\s?\d{1,3}층)?"), _always("행정구역과 번지가 있는 주소"), 45),
    Rule("ADDRESS", re.compile(
        r"(?<![가-힣])(?:[가-힣]{1,6}동\s)?[가-힣A-Za-z\d]{2,15}(?:아파트|빌라|오피스텔|맨션|타운|빌|푸르지오|자이|힐스테이트|래미안|캐슬|파크|주공)?\s?\d{1,4}동\s?\d{1,5}호"),
         _always("공동주택 동·호수"), 44),
    Rule("ADDRESS", re.compile(r"(?<![가-힣])[가-힣]{1,8}(?:대로|로)(?:\s?\d{1,4}번?길)?\s\d{1,4}(?:-\d{1,3})?(?!\d|[,.-]\d|\s?(?:원|만|억|천|회|건|명|개|일|월|년|시|분|점|등급|%|차|번|호선|조|항))"),
         _road, 15),
    Rule("ADDRESS", re.compile(rf"(?:주소지?|거주지|배송지|소재지|출장지|방문지|자택|본적)(?:는|은|가|인)?\s?[:]?\s{{1,2}}(?P<v>[가-힣]{{1,12}}\d{{0,4}}(?:대로|로|길|동|리|읍|면|아파트|빌라|연립|맨션|마을))(?=(?:은|는|이|가|을|를|의|에|으로|로|인데|이며|입니다|이신|이고)?(?:[\s,.)]|$))"),
         lambda m, c: None if strictly_ordinary(m.group("v")) else (False, "주소 항목 뒤의 지명"), 14),
    Rule("SECRET", re.compile(
        r"(?:비밀번호|패스워드|password|passwd|\bPIN\b|인증번호|OTP|보안카드\s?번호)(?:\s?번호)?\s?(?:[:=]|은|는)\s?(?P<v>(?=[!-~]*\d)[!-~]{4,40})", re.I),
         _always("비밀번호·인증번호 항목의 값"), 92),
    Rule("SECRET", re.compile(r"(?:인증\s?(?:번호|코드)|\bOTP\b)\s?(?:은|는|:)?\s?[\[(<【]?\s?(?P<v>\d{3}[ -]\d{3}|\d{4,8})(?!\d|-\d|\s?자리)", re.I), _always("인증번호 항목의 값"), 91),
    Rule("INSURANCE", re.compile(r"(?:보험\s?)?증권\s?(?:번호|No\.?)\s?[:=]?\s?(?:은|는)?\s?(?P<v>[A-Za-z]{0,4}-?\d[\d-]{5,18}\d)", re.I), _always("보험증권번호 항목의 값"), 93),
    Rule("CUSTOMER_ID", re.compile(r"(?:고객|회원|조합원)\s?(?:관리)?\s?(?:번호|ID|코드)\s?[:=]?\s?(?:은|는)?\s?(?P<v>(?=[A-Za-z_-]{0,8}\d)[A-Za-z\d][A-Za-z\d_-]{3,24})", re.I), _always("고객·회원번호 항목의 값"), 93),
    Rule("CUSTOMER_ID", re.compile(r"\bUID\s?[:=]?\s?(?:은|는)?\s?(?P<v>\d{5,15})(?!\d)", re.I), _always("거래소·서비스 이용자번호 항목의 값"), 93),
    Rule("CUSTOMS_ID", re.compile(r"(?<![A-Za-z\d])P\d{12}(?![A-Za-z\d])", re.I), _customs, 94),
    Rule("ORDER_NO", re.compile(r"(?:주문|결제|예약|구매|승인)\s?(?:번호|ID|코드)\s?[:=]?\s?(?:은|는)?\s?(?P<v>(?=[A-Za-z_-]{0,8}\d)[A-Za-z\d][A-Za-z\d_-]{4,30})", re.I), _always("주문·결제번호 항목의 값"), 93),
    Rule("TRACKING_NO", re.compile(r"(?:운송장|송장|택배|배송\s?조회|등기)\s?(?:번호)?\s?[:=]?\s?(?:은|는)?\s?(?P<v>\d[\d-]{8,18}\d)(?!\d)"), _always("운송장번호 항목의 값"), 93),
    Rule("ACCESS_CODE", re.compile(r"(?:(?:공동\s?현관|현관(?:문)?|1층|출입문|대문|무인\s?택배함|택배함)\s?(?:출입)?\s?(?:비밀번호|비번|번호|코드|호출)?)\s?[:=]?\s?(?:은|는)?\s?(?P<v>[#*]?\d[\d#*]{2,11})(?![\d-]|\s?(?:원|층|호|동|번째))"),
         _always("출입문 비밀번호 항목의 값"), 93),
    Rule("EMPLOYEE_ID", re.compile(r"(?:사번|사원번호|직원번호|행번)\s?[:=]?\s?(?:은|는)?\s?(?P<v>(?=[A-Za-z_-]{0,8}\d)[A-Za-z\d][A-Za-z\d_-]{2,15})", re.I), _always("사번 항목의 값"), 93),
    Rule("CI", re.compile(r"(?<![A-Za-z\d+/])[A-Za-z\d+/]{86}==(?![A-Za-z\d+/=])"), _always("CI 형식 (88자)"), 98),
    Rule("CI", re.compile(r"(?:\bCI\b|\bDI\b|연계정보|중복가입확인정보)\s?(?:값)?\s?[:=]\s?(?P<v>[A-Za-z\d+/=]{40,88})", re.I), _always("CI/DI 항목의 값"), 97),

    Rule("PERSON", re.compile(rf"(?<![가-힣]){_PERSON_LABEL}(?P<sep>(?:인|은|는|이)?\s{{0,3}}[:|]\s{{0,3}}|(?:인|은|는)?\s{{1,3}}|(?<=[함름명])이\s{{1,3}}|\(){_LABEL_AGAIN}(?P<v>{_NAME})(?=(?:\s?{_TITLE})?(?:{_JOSA}|{_IS_NAMED})?(?![가-힣]))"), _person_label, 52),
    Rule("PERSON", re.compile(rf"(?<![가-힣])(?P<v>{_NAME})(?=\s?{_TITLE}(?:{_JOSA}|께서는|께는|에게는|의|이신|이시|\W|$))"), _person_title, 51),
    Rule("PERSON", re.compile(rf"(?<![가-힣])(?P<v>{_NAME})(?=[\"']?\s{{0,2}}[(<,/|\t:]?\s{{0,2}}(?:\+?82|01[016-9]|\d{{6}}-[1-8]|[A-Za-z0-9._%+-]{{1,64}}@))"), _person_adjacent, 50),
    Rule("PERSON", re.compile(r"(?<![가-힣])(?P<v>[가-힣]{3,4})(?=\s?님(?![가-힣]|\s?들)|\s?님(?:께|의|은|이|을))"), _person_any, 20),
    Rule("PERSON", re.compile(rf"(?<![가-힣])(?P<v>[가-힣]{{3}})(?=\s?(?:학생|사원|대리|과장|차장|부장|팀장|교수|변호사|선생|고객|회원|환자|매니저|상담원|주무관)(?:님|{_JOSA})?(?![가-힣]))"), _rare_after_label, 19),
    Rule("PERSON", re.compile(r"(?<![가-힣])(?P<v>[가-힣]{3,4}?)(?=(?:은|는|이|가)?\s?\((?:연락처|전화|생년|주민|이메일|아이디|[A-Za-z0-9._%+-]{1,64}@|0\d{1,2}-))"), _rare_after_label, 19),
    Rule("PERSON", re.compile(rf"(?<![가-힣])(?P<label>{_PERSON_LABEL})(?:\s{{0,2}}[:|]\s{{0,3}}|\t{{1,3}})(?P<v>[가-힣]{{3}}(?=(?:\s?{_TITLE})?{_JOSA}?(?![가-힣]))|[가-힣]{{2,4}}?)(?=(?:\s?{_TITLE})?{_JOSA}?(?![가-힣]))"), _any_after_name_label, 45),
    Rule("PERSON", re.compile(rf"(?<![가-힣]){_PERSON_LABEL}(?P<sep>(?:은|는)?[ \t]{{0,3}}[:|]?[ \t]{{0,4}})(?P<v>(?:[{_SURNAMES}][ ]{{1,3}}[가-힣][ ]{{1,3}}[가-힣]|(?:{_COMPOUND}|[{_SURNAMES}])[ ]{{1,3}}[가-힣]{{2}}))(?=(?:\s{{0,3}}{_TITLE})?{_JOSA}?(?!\s?[가-힣](?:\s|$)|[가-힣]))"), _spaced_name, 46),
    Rule("PERSON", re.compile(rf"(?<![가-힣]){_PERSON_LABEL}(?:인|은|는|께서는)?\s{{1,2}}{_LABEL_AGAIN}(?P<v>[가-힣]{{3,4}}?)(?=(?:\s?{_TITLE})?{_JOSA}?(?![가-힣]))"), _rare_after_label, 25),
    Rule("PERSON", re.compile(r"(?:^|\n)[ \t]*(?P<v>[가-힣]{3}|(?:"+_COMPOUND+r")[가-힣]{2})(?=\d?\s?:\s)"), _speaker, 49),
    Rule("PERSON", re.compile(rf"(?:저는|팀|부|과|(?<!\d)점|은행|센터)\s(?P<v>{_NAME})(?=입니다|이라고)"), _person_intro, 49),
    Rule("PERSON", re.compile(rf"(?<![가-힣])(?P<v>[{_SURNAMES}][가-힣]{{2}})(?={_JOSA}?(?![가-힣]))"), _person_bare, 10),

    *crypto_facts("ko"),
    *_facts("CREDIT_SCORE", "신용평점·등급 값",
            rf"(?:신용\s?(?:점수|평점)|개인신용평점|(?<![A-Za-z])CB\s?(?:점수|평점)|(?:NICE|나이스|KCB|올크레딧)\s?(?:신용)?\s?(?:점수|평점)?){_GAP}(?P<v>(?:\d{{3,4}}|1,000)(?:\s?점)?)(?!\d|,\d{{3}}\s?(?:원|만|천|점|달러)|,\d{{3}},\d)",
            rf"(?:신용\s?(?:점수|평점)|개인신용평점|(?<![A-Za-z])CB\s?(?:점수|평점)|(?:NICE|나이스|KCB|올크레딧)\s?(?:신용)?\s?(?:점수|평점)?){_GAP}\d[\d,]{{2,4}}(?:\s?점)?\s?(?:에서|→|->|=>)\s?(?P<v>(?:\d{{3,4}}|1,000)(?:\s?점)?)(?!\d|\s?점?\s?(?:사이|까지|범위|구간))",
            rf"신용\s?등급{_GAP}(?P<v>\d{{1,2}}\s?등급)"),
    *_named("LOAN", "대출 한도 금액", rf"(?:대출|카드|이용|신용|마이너스\s?통장)?\s?한도{_GAP}(?P<v>{MONEY})"),
    *_named("ASSET", "적금·연금 납입액", rf"(?:적금|청약|펀드|저축|연금)[^\d\n.;]{{0,10}}(?:납입|불입)\s?(?:금액|액|금)?{_GAP}(?P<v>{MONEY})"),
    *_named("LOAN", "카드 이용·상환 금액",
            rf"(?:카드\s?(?:이용|사용|결제|청구)\s?(?:금액|대금|액)|카드\s?(?:대금|값)|(?<![가-힣])이용\s?금액|할부(?!\s?(?:금리|수수료|이자율)))[은는이가]?{_GAP}(?P<v>{MONEY})",
            rf"(?:(?<![가-힣])월|매월|매달)\s?(?:상환|납입|납부|불입|할부|이자)\s?(?:금액|액|금|원리금)?{_GAP}(?P<v>{MONEY})"),
    *_named("LOAN", "부채 비율", r"(?:\bDSR\b|\bDTI\b|\bLTV\b|총부채원리금상환비율|총부채상환비율)[^\d\n.;]{0,8}(?P<v>\d{1,3}(?:\.\d{1,2})?\s?%)"),
    *_named("ASSET", "보증금·퇴직금 금액", rf"(?:(?:전세|임대|임차)\s?보증금|전세금|보증금|퇴직금|퇴직연금(?:\s?적립금)?|상속(?:액|재산)?|증여(?:액|재산)?){_GAP}(?P<v>{MONEY})"),
    *_named("ASSET", "부동산·담보 가액", rf"(?:시세|감정가액?|공시\s?(?:가격|지가)|담보\s?(?:평가액|가액|가치|가격)|매매가[격액]?|분양가){_GAP}(?P<v>{MONEY})"),
    *_named("INCOME", "연금·매출 금액",
            rf"연금(?!\s?(?:보험료|저축|납[부입]|불입|펀드|미납|체납|계좌|적립)){_GAP}(?P<v>{MONEY})",
            rf"매출액?{_GAP}(?P<v>{MONEY})"),
    *_named("INCOME", "복지 수급 사실", r"(?P<v>기초\s?생활\s?(?:보장\s?)?수급(?:권?자|\s?가구)|차상위(?:\s?계층)?)(?!\s?(?:대상|전용|할인|지원|우대|신청))"),
    *_named("DELINQUENCY", "압류·미납 사실",
            r"(?P<v>(?:가압류|압류|강제\s?집행)\s?(?:중(?![가-힣]*\s?(?:경우|때))|됨|되었|됐|당함|당했|결정|통지|등기|진행|개시|예정|이력|상태))(?!\s?(?:시(?![가-힣])|방법|절차|안내))",
            rf"(?P<v>(?:보험료|대출금|이자|카드\s?대금|할부금|월세|관리비|통신비|통신\s?요금|공과금)\s?미납\s?(?:{_PERIOD}|중(?![가-힣])|이력|상태))(?!\s?(?:이상|이면|시(?![가-힣])|하면))"),
    *_named("HEALTH", "장애 정보", r"(?<![가-힣])(?P<v>(?:중증\s?|경증\s?)?장애\s?[1-6]급)(?!\s?(?:발생|장애|대응))",
            r"(?<![가-힣])(?P<v>장애인)(?=\s?등록(?!\s?(?:방법|안내|절차|신청|기준|여부|된\s?경우))|입니다|이며|이고|임(?![가-힣]))"),
    *_named("ASSET", "주식 보유 수량",
            rf"(?<![가-힣A-Za-z\d]){_HOLDING}(?=\s?(?:를\s?|을\s?)?(?:보유|매수|매도|평가))",
            rf"(?:보유\s?주식|보유\s?종목)\s?(?:은|는)?\s?[:：]?\s?{_HOLDING}",
            rf"{_STOCK_LABEL}{_HOLDING}{_HOLDING_END}",
            rf"(?<=[가-힣A-Za-z]\s)(?P<v>주식\s?{_COUNT}){_HOLDING_END}"),
    Rule("ASSET", re.compile(rf"\d\s?주(?:\s?[,/+·]\s?|[와과]\s|하고\s|\s및\s)(?={_HOLDING}(?:{_HOLDING_END}|\s?(?:를\s?|을\s?)?(?:보유|매수|매도|평가)))"), _next_holding, 38, needs_identity=True),
    Rule("ASSET", re.compile(rf"(?m)^[ \t]*(?:[-*•|][ \t]*)?(?:보유\s?)?주식[ \t]*[:：|][ \t]*{_HOLDING}{_HOLDING_END}"), _field("주식 보유 수량"), 38, needs_identity=True),
    *_named("DELINQUENCY", "이자·원리금 미납 사실",
            rf"(?<![가-힣\d])(?P<v>{_PERIOD}\s?(?:째|간|동안|이상|넘게)?\s?(?:대출금?|대출\s?이자|이자|원리금|원금|카드\s?대금|카드값|할부금|월세|보험료|상환금?)(?:을|를|이|가|도)?\s?(?:계속\s?)?(?:못\s?(?:내|냄|낸|냈|갚|갚음)|안\s?(?:내|냄|낸|냈)|미납|밀[렸린려림리]))",
            rf"(?<![가-힣\d])(?P<v>(?:대출금?|대출\s?이자|이자|원리금|카드\s?대금|카드값|할부금|월세|보험료)(?:을|를|이|가|도)?\s?(?:{_PERIOD}\s?(?:째|간|동안|이상|넘게)?\s?)(?:못\s?(?:내|냄|낸|냈|갚|갚음)|안\s?(?:내|냄|낸|냈)|미납|밀[렸린려림리]))"),
    *_facts("LOAN", "대출·채무 금액",
            rf"{_LOAN}{_GAP}(?P<v>{MONEY})",
            rf"{_LOAN}{_FX_GAP}(?P<v>{_FX_MONEY}){_FX_CONDITION}"),
    *_facts("DELINQUENCY", "연체·채무불이행 사실",
            rf"(?P<v>연체\s?(?:이력|횟수|일수|금액|금|기간)?\s?[:은는이가]?\s?(?:\d{{1,4}}\s?(?:회|일|개월|건|차례)|{MONEY}))",
            r"(?P<v>(?:신용불량자?|채무불이행자?|금융채무불이행자?|대위변제)(?:\s?(?:명부|정보))?\s?(?:등록|등재|해제|발생|이력))"),
    *(Rule("DELINQUENCY", re.compile(p), _overdue(bare), 39 if bare else 40, needs_identity=True) for p, bare in (
        (rf"(?<!\d)(?:(?<![가-힣])|(?=\d))(?P<v>{_PERIOD}\s?(?:째|간|동안|이상|넘게|정도|가량)?\s?(?:(?:대출금?|이자|원리금|원금|카드\s?대금|카드값|할부금|납입금|상환)(?:을|를|이|가)?\s?)?연체)(?!\s?\d)", False),
        (rf"(?P<v>연체(?:한\s?지|된\s?지|\s?(?:기간|일수|횟수))?\s?[:은는이가]?\s?(?:약\s?|벌써\s?)?{_PERIOD})(?![가-힣]*\s?연체)", False),
        (r"(?<![무비])(?P<v>연체\s?(?:중(?=인|이|임|입|으로|에|[^가-힣]|$)(?!\s?여부)|상태(?!\s?(?:여부|확인|조회|변경))|자(?=입니다|이며|이고|임|로\s?(?:등록|분류))|(?:이력|기록|사실|내역)(?=[이가은]?\s?(?:있|존재|확인됨|확인되었))))", True),
        (r"(?<![무비])(?P<v>연체)(?=\s?(?:했(?!을)|하였(?!을)|하고\s?있|해\s?왔|됐(?!을)|되었(?!을)|되어\s?있|돼\s?있|된\s?상태|한\s?상태|[가이]?\s?발생(?:했|하였|함|하여)))", True),
    )),
    *_facts("INCOME", "소득 금액", rf"{_INCOME}{_GAP}(?P<v>{MONEY})", rf"{_INCOME}{_FX_GAP}(?P<v>{_FX_MONEY}){_FX_CONDITION}"),
    # The lookahead plus backreference keeps the amount from shrinking past the range check (no atomic groups in 3.10).
    Rule("INCOME", re.compile(rf"{_INCOME}{_GAP}{MONEY}\s?(?:에서|→|->|=>)\s?(?:약\s?)?(?=(?P<v>{MONEY}))(?P=v)(?!\s?(?:사이|까지|범위|구간|이상|이하|미만|이내))"),
         _income_change, 40, needs_identity=True),
    *_facts("INCOME", "소득 금액", r"[\"'](?:연\s?소득|월\s?소득|소득|연봉|월급|급여)[\"']\s?:\s?[\"']?(?P<v>\d(?:,?\d){5,14})(?!\d)"),
    *_facts("ASSET", "재산·금융자산 금액",
            rf"(?:(?:예금|적금|예수금|외화\s?(?:통장|계좌))\s?(?:잔액|잔고|금액)?|(?:계좌|통장|펀드|주식)\s?(?:잔액|잔고|평가액)|평가\s?(?:금액|액)|잔고|총\s?자산|순자산){_FX_GAP}(?P<v>{_FX_MONEY}){_FX_CONDITION}",
            rf"(?:평가\s?(?:금액|액)|예수금|(?:예금|적금|계좌|통장|펀드|주식)\s?(?:잔액|잔고|평가액)|잔고|총\s?자산|순자산|재산\s?(?:총액|가액)?|보유\s?자산){_GAP}(?P<v>{MONEY})"),
    # A bare 잔액 is common in general text, so it needs a person. A tight gap keeps out '잔액 부족으로 수수료 500원'.
    Rule("ASSET", re.compile(rf"(?<!최소)(?<!최소\s)잔액\s?[은는이]?\s?[:：|]?\s{{0,3}}{_BALANCE_GAP}{_BALANCE}", re.I), _balance("잔액 금액"), 38, needs_identity=True),
    Rule("ASSET", re.compile(rf"(?m)^[ \t]*(?:[-*•|][ \t]*)?(?:현재\s?|출금\s?가능\s?)?잔액[ \t]*[:：|][ \t]*{_BALANCE_GAP}{_BALANCE}", re.I), _field("잔액 금액"), 38, needs_identity=True),
    Rule("ASSET", re.compile(rf"(?<!최소)(?<!최소\s)잔액{_FX_GAP}(?P<v>{_FX_MONEY}){_FX_CONDITION}", re.I), _balance("잔액 금액"), 38, needs_identity=True),
    Rule("ASSET", re.compile(rf"(?m)^[ \t]*(?:[-*•|][ \t]*)?(?:현재\s?|출금\s?가능\s?)?잔액[ \t]*[:：|][ \t]*(?P<v>{_FX_MONEY}){_FX_CONDITION}", re.I), _field("잔액 금액"), 38, needs_identity=True),
    # No amount, but it still tells how someone's money stands. '잔액 부족 시 수수료' is a general notice.
    Rule("ASSET", re.compile(r"(?P<v>(?:잔액|잔고)[ \t]?(?:이|가)?[ \t]?부족)(?![ \t]?(?:시(?![가-힣])|하면|하거나|하지|하더라도|이면|이라면|(?:할|한|일|인|될)[ \t]?(?:경우|때|시|고객|회원|계좌|분)|등(?![가-힣])|여부|방지|알림|안내))"),
         _balance("잔액 부족 사실"), 38, needs_identity=True),
    *_facts("DEBT_RELIEF", "채무조정·회생·파산 사실",
            r"(?P<v>(?:개인\s?회생|개인\s?파산|파산|회생|채무\s?조정|신용\s?회복|워크아웃|면책)\s?(?:절차|결정|지원)?\s?(?:신청|개시|인가|이력|진행|선고|결정|폐지|확정|중))"),
    *_facts("TAX_ARREARS", "세금 체납 사실", rf"(?P<v>(?:국세|지방세|세금|건강보험료|국민연금)?\s?체납(?:액|금|이력|사실)?{_GAP}{MONEY})",
            r"(?P<v>(?:국세|지방세|세금)\s?체납(?:\s?(?:이력|사실|중|자))?)"),
    *_facts("INSURANCE", "보험계약·보험금 금액", rf"(?:보험금|보험료|해약\s?환급금|보험가입금액){_GAP}(?P<v>{MONEY})"),
    *_facts("HEALTH", "병명과 진료 표현",
            rf"(?P<v>{_DISEASE}(?:으로|로|을|를|이|가)?\s?(?:인한|인해|판정|진단|투병|치료|수술|병력|확진|입원|환자|앓|약\s?복용))",
            rf"(?:병명|진단명|상병명?|병력|기왕증)\s?[:은는]?\s?(?P<v>{_DISEASE})"),
    *_named("HEALTH", "병명과 상태 표현", rf"(?<![가-힣])(?P<v>{_DISEASE})(?=\s?(?:이|가|도)?\s?(?:있(?!는\s?(?:고객|분|경우))|심하|심해|재발|완치))"),
    *_facts("SENSITIVE", "민감정보 표현",
            r"(?P<v>(?:노동조합|노조)\s?(?:에\s)?(?:가입|탈퇴|조합원)|전과\s?\d{1,2}범|(?<!성)범죄\s?경력(?!\s?(?:조회|증명|확인|회보))(?:\s?있음|\s?자료)?|(?:정당|[가-힣]{2,6}당)에?\s(?:가입|탈당|입당))"),
    *_facts("JOB", "직장 정보", r"(?:재직\s?(?:회사|중인\s?회사)?|직장명?|근무처|회사명|직업)\s?(?:[:은는]\s?|\s)(?P<v>[가-힣A-Za-z㈜()&]{2,20}?)(?=(?:에서|에|이며|이고|입니다|으로|로|\s?근무)?(?:[\s,.)]|$))"),
)
