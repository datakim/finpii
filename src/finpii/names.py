"""Find English personal names from name lists and context. Results are always suspected."""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Iterator, Sequence

from .rules import Match

UP, LOW = "A-ZÀ-ÖØ-ÞĀ-ſ", "a-zß-öø-ÿĀ-ſ"
WORD = rf"(?:(?:O['’]|D['’]|Mc|Mac)?[{UP}][{LOW}]+)(?:['’-](?:O['’]|Mc|Mac)?[{UP}][{LOW}]+)?"
LINK = r"(?:bin|binte|bte|binti|s/o|d/o|a/l|a/p|de la|de|del|della|di|ap|ab|da|du|van der|van den|van|von|der|la|le|al|y)"
_RUN = re.compile(rf"(?<![\w@#$%&/\\'’-])(?:{WORD}|[{UP}]{{2,20}}|[A-Z]\.?)(?:[ ](?:{LINK}[ ])?(?:{WORD}|[{UP}]{{2,20}}|[A-Z]\.?(?![\w]))){{0,7}}(?![\w@/\\&-])")

# Names that more often mean something else. Not treated as a name when alone or at the start of a sentence.
_AMBIGUOUS = frozenset("""Ai Aide Alpha An Ana Angel Angle April Ara Art August Aura Aurora Autumn Bailey Bari Barton Beau Bee Bell Berry Bethel Beta Bill Birdie Blanch Blossom Bo Bong Booker Brad Brain Brandy Brook Buck Bud Buddy Bunny Buster 
Candy Caprice Carry Carter Chance Chang Charity Chase Chastity Cherish Cherry Chester Chi China Chin Christian Clay Clement Cliff Cole Conception Coral Coy Crystal Dale Dallas Dawn Dean Dee Dell Delta Desire Destiny Diamond Dick Dimple Dixie Do Dolly Don Dong Dot Dung Dusty 
Earl Earnest Easter Ebony Echo Else Emerald Era Eve Fairy Faith Fawn Fern Fe Florence Forest Foster Frank Franklin Freeman Gale Garland Garnet Gay Gene Genesis Geneva German Ginger Glory Golden Grace Grant Guy Ha Harmony Harley Hazel Heath Heather Holly Honey Hong Hope Houston Hue Hung Hyacinth In Iris Israel Ivory Ivy 
Jackson Jade Jasmine Jean Jewel Joy June Jordan Junior Ka Karma Kay Kent King Kit Kitty Lacy Lady Lai Lan Lance Lane Laurel Lean Lee Li Liberty Lily Lin Lincoln Lore Logan London Long Love Lucky Ma Mac Mack Madison Magnolia Major Man Manual Many Maple Marina Marine Mark Marquis Marry Marvel Mary Mason May Melody Mercy Merry Meta Mi Milan Min Mina Mission Miss Missy Misty Mike Mode Moon Morgan Morris My 
Na Nam Noble Nova Nu Olive Omega Opal Orlando Page Palma Palmer Pandora Pansy Paris Parker Pasty Patience Patria Pearl Penny Phoenix Pia Ping Porter Precious Prince Princess Providence Prudence Queen Ray Raven Rich Rod Robin Rocky Rose Rosemary Royal Ruby Rusty Sage Sal Salina Sandy Sang Savannah Scarlet Scot Season See Sierra Silver So Sol Son Song Soon Sparkle Spencer Spring Star Sterling Stormy Sue Summer Sun Sung Sunny Sunshine Sydney 
Ta Tai Tam Tan Temple Tequila Terra Tiffany Tiny Toi Trinity Troy Tu Tula Un Unity Val Valencia Valentine Van Velvet Vera Victoria Viola Violet Virginia Vita Viva Wade Walker Wan Ward Warner Warren Washington Water Will Willow Windy Winter Wood Yang Yen Yon Young Zion Asia Africa America Austin Boston Brooklyn Carolina Charlotte Chelsea Cheyenne Dakota Denver Georgia Germany Holland India Jamaica Kenya Kingston Marketta Montana Mercedes Porsha Lexus Tennessee Trinidad Vienna Wilmington 
Arlington Burton Clinton Columbus Dayton Denton Douglas Elton Evan Everett Fletcher Hilton Hollis Homer Lamont Lenox Lowell Marion Marshall Milton Newton Norfolk Oxford Preston Quincy Sherman Shelby Sutton Vernon Weldon Ok Le La Al El De Lu Su Shin Son Era Leo Max Rex Ace Star Page Sha Er Contessa Echo Fallon Lakeside Sheridan""".split())

# Common surnames that are also ordinary words, as in 'Emily Green' or 'Linda Park'. They count as a surname only after a common first name.
SURNAMES_TOO = frozenset("Best Bond Case Church Day Field Gold Grant Green Hill House King Lane Law Long Low May Page Park Power Price West".split())
_PLACE_TOO = frozenset("Church Field Hill House Lane Park".split())
_AT_PLACE = re.compile(r"(?:\b(?:at|in|near|on|to|via|visit(?:ed|ing)?|the)|\bSt\.?|,)\s$", re.I)
_ACRONYM = frozenset("AGI APR CCJ CPF DOB DTI EIN FICO FIN HELOC IBAN IRA ISA ITIN IVA LTV MRN MSR NHS NINO NRIC PIN SSN TDSR UTR VIN".split())

# A role written right before a name with a capital letter, as in 'Tenant John King'
_ROLE = re.compile(r"(?:Co-?)?(?:Customer|Client|Borrower|Tenant|Landlord|Applicant|Patient|Employee|Member|Policyholder|Cardholder|Holder|Guarantor|Beneficiary|Claimant|Debtor|Payee|Payer|Buyer|Seller|"
                   r"Resident|Student|User|Officer|Manager|Director|Agent|Advis[oe]r|Analyst|Attorney|Doctor|Nurse|Teacher|Professor|Witness|Defendant|Plaintiff|Dear|Hi|Hello)", re.I)

# what comes before a name
_BEFORE = re.compile(
    r"(?:(?:\b(?:(?:signed|approved|reviewed|prepared|submitted|written|led|managed|supervised|authored|curated|hosted|presented|completed|conducted|requested|represented|authori[sz]ed|owned|handled|created|verified|issued|assigned|granted|belong(?:s|ing)|registered|known|named|called|introduc\w+) (?:by|to|as)|"
    r"named|resident|students?|patients?|participants?|applicants?|clients?|customers?|employees?|owner|manager|coordinator|analyst|director|supervisor|leader|volunteers?|guests?|members?|users?|speaker|mentor|instructor|agent|advisor|adviser|"
    r"tenant|borrower|driver|colleague|attorney|nurse|teacher|parent|spouse|wife|husband|son|daughter|brother|sister|friend|witness|like|such as|including|hello|hi|hey|dear|thanks|regards|sincerely|contact(?:ing)?|between|I|I['’]m|am|name(?: is)?)|(?:regards|sincerely|cheers|thanks|you|truly))[,:]?\s{1,3}|"
    r"\bI, )[\"“'*]{0,3}$", re.I)
# what comes after a name
_AFTER = re.compile(
    r"(?:['’]s (?:SSN|social|date of birth|DOB|phone|email|e-mail|address|account|passport|name|record|application|profile|medical|password|PIN|age|employ|health|card|contact|home|residence|identity|information|personal)|"
    r",? (?:who|whose|a resident|aged?|born|resid(?:es|ing|ent)|lives|living|can be (?:reached|contacted)|said|says|notes|noted|wrote|writes|signed|reports?|reported|replies|replied|asked|asks|works|worked|identifies|agrees|hereby|\d{2} years)\b|"
    r"\s?[(<](?:aged?\b|DOB|SSN|sex|gender|he/|she/|they/|[\w.+-]{1,40}@|\d{1,2}:\d{2}|\d{2}\))|:\s?[\"“'‘]|,? \d{2},| <)", re.I)
_SPEAKER = re.compile(r":\s?[\"“'‘]")
_BEFORE_COMPANY = re.compile(r"(?:company|bank|city|county|town|hotel|brand|firm|product|project|at|in|near) $", re.I)


_PLAIN = str.maketrans({"ł": "l", "Ł": "L", "ø": "o", "Ø": "O", "đ": "d", "Đ": "D", "ß": "ss", "æ": "ae", "Æ": "Ae", "œ": "oe", "Œ": "Oe", "ı": "i", "’": "'"})


def plain(name: str) -> str:
    """The name without accents, as it is written in the name lists: 'José' is 'Jose'."""
    if name.isascii():
        return name
    return "".join(c for c in unicodedata.normalize("NFD", name.translate(_PLAIN)) if not unicodedata.combining(c))


@lru_cache(maxsize=1)
def _lists() -> tuple[frozenset[str], frozenset[str]]:
    first, last = (Path(__file__).parent / "names_en.txt").read_text(encoding="utf-8").splitlines()
    return frozenset(first.split()), frozenset(last.split())


class NameRule:
    """Pick personal names out of runs of capitalised words.

    known: common first names. surname_first: surnames of names written surname first. stops: patterns for words that are not names.
    loose: accept words that are not on the lists when the context fits (thorough mode).
    """
    type, needs_identity, priority = "PERSON", False, 10

    def __init__(self, known: frozenset[str], surname_first: frozenset[str], stops: Sequence[re.Pattern], loose: bool = False):
        self.known, self.surname_first, self.stops, self.loose = frozenset(map(plain, known)), surname_first, stops, loose
        self.priority = 6 if loose else 10

    def find(self, text: str, identities: Sequence[tuple[int, int]]) -> Iterator[Match]:
        for run in _RUN.finditer(text):
            piece: list[re.Match] = []
            words = [*re.finditer(r"\S+", run.group())]
            while len(words) > 2 and words[-1].group() in _ACRONYM and not words[0].group().isupper():
                words.pop()  # 'John Smith DTI 43%'
            words = words[self._after_role(words):]
            for i, w in enumerate([*words, None]):
                if w is not None and (not self._stop(w.group()) or self._surname(text, run.start(), words, i, piece)):
                    piece.append(w)
                    continue
                if piece:
                    yield from self._judge(text, run.start(), piece, followed=w is not None)
                piece = []

    def _after_role(self, words: list[re.Match]) -> int:
        """Where the name starts in 'Loan Officer John King'. 0 if no role comes before a common first name."""
        if plain(words[0].group()) in self.known:
            return 0
        return next((i for i in range(1, len(words)) if _ROLE.fullmatch(words[i - 1].group()) and plain(words[i].group()) in self.known), 0)

    def _stop(self, word: str) -> bool:
        return any(p.fullmatch(word) for p in self.stops)

    def _surname(self, text: str, base: int, words: list[re.Match], i: int, piece: list[re.Match]) -> bool:
        """Is this ordinary word a surname here? 'Emily Green' and 'Low Wei Jie' are names, 'Victoria Park' and 'Low Risk' are not."""
        word = words[i].group()
        if word not in SURNAMES_TOO:
            return False
        if i == 0:
            return word in self.surname_first and len(words) in (2, 3) and any(w.group() in self.known for w in words[1:])
        head = plain(piece[0].group()) if piece else ""
        if i != len(words) - 1 or len(piece) not in (1, 2) or piece[0] is not words[0] or head not in self.known:
            return False
        start = base + words[0].start()
        before = text[max(0, start - 40):start]
        if _BEFORE.search(before) or _AFTER.match(text, base + words[i].end()):
            return True
        return head not in _AMBIGUOUS and word != "House" and not (word in _PLACE_TOO and _AT_PLACE.search(before))

    def _judge(self, text: str, base: int, piece: list[re.Match], followed: bool) -> Iterator[Match]:
        words = [w.group() for w in piece]
        start, end = base + piece[0].start(), base + piece[-1].end()
        first, last = _lists()
        shape = [plain(w.capitalize() if w.isupper() and len(w) > 2 else w) for w in words]
        shouting = all(w.isupper() for w in words)
        before, after = text[max(0, start - 40):start], text[end:end + 30]
        cue = bool(_BEFORE.search(before) or _AFTER.match(after))
        if followed or not re.search(r"\d:\d\d\s{1,2}$", before) and re.search(r"(?<![\w,.$£€/:-])\d{1,6}[A-Z]?\s$", before) and not re.search(r"[a-z]{3}\s\d{4}\s$", before):
            return  # 'Morgan Stanley Bank', '9842 John Isle'
        head = shape[0].split("-")[0]
        if len(words) == 1:
            if shouting or len(words[0]) < 3 or _BEFORE_COMPANY.search(before):
                return
            if _SPEAKER.match(after) and re.search(r"(?:^|\n|\\n|\d)\s{0,3}$", before):
                yield Match("PERSON", start, end, False, "looks like a speaker's name", self.priority)
            elif head in first | self.known and head not in _AMBIGUOUS or cue and (head in first or head in last or self.loose):
                yield Match("PERSON", start, end, False, "looks like a person's name", self.priority)
            return
        if len(words) > 5:
            return
        surname = shape[-1].split("-")[0]
        strong = head in self.known or head in self.surname_first and len(words) in (2, 3) and not shouting
        if (strong and not shouting or head in first and (surname in last or cue or not shouting and head not in _AMBIGUOUS)
                or cue and not shouting and (surname in last or self.loose or bool(_AFTER.match(after)))):
            yield Match("PERSON", start, end, False, "looks like a person's name", self.priority)
