from __future__ import annotations

import re
import unicodedata
from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Literal

from . import kr, kr_profile, sg, thorough as _thorough, uk, us
from .common import IDENTITY
from .files import read_file
from .llm import LLM, ChatLLM, find_missed, judge_suspects
from .policy import Policy
from .redact import redact_file as _redact_file
from .rules import Match, Rule
from .tables import find_tables
from .types import Entity, Result, Status

Mode = Literal["rules", "hybrid", "llm"]
PACKS: dict[str, tuple[Rule, ...]] = {"kr": (*kr.RULES, *kr_profile.RULES), "sg": sg.RULES, "uk": uk.RULES, "us": us.RULES}
THOROUGH = {"kr": (*_thorough.KOREAN, *kr_profile.WEAK), "sg": _thorough.ENGLISH, "uk": _thorough.ENGLISH, "us": _thorough.ENGLISH}
ALIASES = {"gb": "uk", "usa": "us"}

# Map full-width digits, letters and symbols, and the many dashes and spaces, one to one. Lengths match, so offsets stay valid.
_WIDTH = {c: c - 0xFEE0 for c in range(0xFF01, 0xFF5F)}
_WIDTH.update({c: ord("-") for c in (0x2010, 0x2011, 0x2012, 0x2013, 0x2014, 0x2015, 0x2212, 0xFE63)})
_WIDTH.update({c: ord(" ") for c in (0x00A0, 0x2002, 0x2003, 0x2009, 0x202F, 0x3000)})


@dataclass
class _Normalized:
    text: str
    offsets: list[int] | None  # None means offsets are the same as in the original text

    def span(self, start: int, end: int) -> tuple[int, int]:
        if self.offsets is None:
            return start, end
        return self.offsets[start], self.offsets[end]


def _is_jamo_tail(c: str) -> bool:
    return "\u1160" <= c <= "\u11ff" or unicodedata.combining(c) != 0


_JSON = re.compile(r'"\s?:\s?["\[{\d]')
_BLANK = {"n": " \n", "r": " \n", "t": " \t"}


def _escape(m: re.Match) -> str:
    """The same length as the escape, so that offsets stay valid. Quotes and backslashes become spaces, because here they do not end the string."""
    if m[1]:
        c = chr(int(m[1], 16))
        return " " * 5 + (c if (c >= " " or c in "\n\t") and not "\ud800" <= c <= "\udfff" and c not in '"\\' else " ")
    return _BLANK.get(m[0][1], m[0])


def _normalize(text: str) -> _Normalized:
    if "\\" in text and _JSON.search(text):
        # A line break inside a JSON string is written as \n. Without this, 'n' would become part of the next word. The length stays the same.
        text = re.sub(r"\\(?:u([\da-fA-F]{4})|.)", _escape, text)
    if unicodedata.is_normalized("NFC", text):
        return _Normalized(text.translate(_WIDTH), None)
    # Compose decomposed Hangul (NFD, common in macOS files) and remember the original offsets.
    out: list[str] = []
    offsets: list[int] = []
    i = 0
    while i < len(text):
        j = i + 1
        while j < len(text) and _is_jamo_tail(text[j]):
            j += 1
        for c in unicodedata.normalize("NFC", text[i:j]):
            out.append(c)
            offsets.append(i)
        i = j
    offsets.append(len(text))
    return _Normalized("".join(out).translate(_WIDTH), offsets)


def _repeat_names(text: str, matches: list[Match], language: str) -> list[Match]:
    """A name confirmed once is treated as a name everywhere else in the same document."""
    names = {text[m.start:m.end] for m in matches if m.type == "PERSON" and m.confirmed}
    names = {n for n in names if (len(n) >= 3 if "가" <= n[0] <= "힣" else " " in n)}
    if not names:
        return []
    reason = "문서의 다른 곳에서 확정된 이름" if language == "ko" else "name confirmed elsewhere in the document"
    if len(names) > 50:
        # One pattern with thousands of names gets slow, so look the names up by length instead.
        sizes = sorted({len(n) for n in names}, reverse=True)
        out, end = [], 0
        for m in re.finditer(r"(?<![가-힣A-Za-z])\S", text):
            i = m.start()
            if i < end:
                continue
            for n in sizes:
                if i + n <= len(text) and text[i:i + n] in names and not re.match(r"[A-Za-z]", text[i + n:i + n + 1]):
                    end = i + n
                    out.append(Match("PERSON", i, end, True, reason, 48))
                    break
        return out
    pattern = "|".join(map(re.escape, sorted(names, key=len, reverse=True)))
    return [Match("PERSON", m.start(), m.end(), True, reason, 48)
            for m in re.finditer(rf"(?<![가-힣A-Za-z])(?:{pattern})(?![A-Za-z])", text)]


def _resolve(matches: Iterable[Match]) -> list[Match]:
    """Keep one of each group of overlapping candidates: confirmed first, then priority, then length."""
    ranked = sorted(matches, key=lambda m: (not m.confirmed, -m.priority, m.start - m.end, m.start))
    # Kept candidates never overlap, so with them sorted by start only the two neighbours need checking.
    kept: list[Match] = []
    starts: list[int] = []
    for m in ranked:
        i = bisect_left(starts, m.start)
        if (i == 0 or kept[i - 1].end <= m.start) and (i == len(kept) or m.end <= starts[i]):
            kept.insert(i, m)
            starts.insert(i, m.start)
    return kept


# What can follow an address: ' (성건동)', ', London, SE1 1BB, UK'
_ADDRESS_TAIL = {
    "ko": re.compile(r"\s?\([가-힣\d][가-힣A-Za-z\d ,]{1,24}\)"),
    "en": re.compile(r"(?:,?[ ](?:Apt|Apartment|Unit|Suite|Ste)\.?[ ][A-Z\d]{1,5}(?![\w-])|[ ]\d{1,4}[A-Z]?(?=[.,;\n]|$))?(?:,?[ ](?:West|East|North|South|[NSEW]{1,2})(?![A-Za-z]))?(?:,[ ]?(?:\d{4,5}(?![\d-])|[A-Z]{1,2}\d[A-Z\d]?[ ]\d[A-Z]{2}|[A-Z]\d[A-Z][ ]?\d[A-Z]\d"
                     r"|[A-ZÀ-ÖØ-Þ][\w'’.À-ÿ-]{1,24}(?:[ ][A-ZÀ-ÖØ-Þ][\w'’.À-ÿ-]{0,24}){0,2}(?:[ ]\d{5}(?:-\d{4})?|[ ][A-Z]{1,2}\d[A-Z\d]?[ ]\d[A-Z]{2})?)(?![A-Za-z\d])){0,4}"),
}


# A field label alone on its line, with the value on the next line
_LABEL_LINE = re.compile(r"(?m)^[ ]{0,8}(?=\S)[^\n\t|,;:=.!?]{2,40}[:：][ ]{0,3}(?P<b>\r?\n)(?![ ]{0,8}[A-Za-z가-힣][^\n:：]{0,40}[:：])(?=[ ]{0,8}\S[^\n]{0,80}(?:\n|\Z))")


def _stacked(text: str) -> tuple[str, list[tuple[int, int, int]]]:
    """Labels and the values on the line below them, put on one line each: (new text, [(start and end of the value in it, start in the document)])."""
    out, spans, size = [], [], 0
    for m in _LABEL_LINE.finditer(text):
        a, b = m.end(), text.find("\n", m.end())
        label, value = text[m.start():m.start("b")].rstrip() + " ", text[a:len(text) if b < 0 else b]
        out += [label, value, "\n"]
        spans.append((size + len(label), size + len(label) + len(value), a))
        size += len(label) + len(value) + 1
    return "".join(out), spans


def _put_back(matches: Iterable[Match], spans: list[tuple[int, int, int]]) -> list[Match]:
    """Matches in the values of _stacked, at their place in the document."""
    starts, out = [a for a, _, _ in spans], []
    for m in matches:
        i = bisect_right(starts, m.start) - 1
        if i >= 0 and m.end <= spans[i][1]:
            shift = spans[i][2] - spans[i][0]
            out.append(m._replace(start=m.start + shift, end=m.end + shift))
    return out


def _extend_addresses(text: str, kept: list[Match], language: str, bounds: list[tuple[int, int]] = ()) -> list[Match]:
    """Extend an address over the district, city and postcode that follow it, without running into the next item."""
    out: list[Match] = []
    starts = [a for a, _ in bounds]
    for i, m in enumerate(kept):
        if out and m.start < out[-1].end:
            continue  # a weak thorough-mode candidate that is part of the address
        if m.type == "ADDRESS":
            following = next((k.start for k in kept[i + 1:i + 8] if k.confirmed or k.priority >= 10), len(text))
            j = bisect_left(starts, m.start + 1) - 1
            if j >= 0 and m.end <= bounds[j][1]:
                following = min(following, bounds[j][1])  # stay inside the CSV cell
            tail = _ADDRESS_TAIL[language].match(text, m.end, min(following, m.end + 120))
            if tail and tail.end() > m.end:
                m = m._replace(end=tail.end())
        out.append(m)
    return out


def _people(found: list[Match]) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    """Places of confirmed identifiers, and of names that are only suspected."""
    return ([(m.start, m.end) for m in found if m.confirmed and m.type in IDENTITY],
            [(m.start, m.end) for m in found if not m.confirmed and m.type == "PERSON"])


class Scanner:
    """A scanner you can reuse for many documents. It keeps no changing state, so threads can share it.

    country: kr (South Korea), sg (Singapore), uk (United Kingdom, gb also works), us (United States). Sets both the rules and the default level policy.
    mode:
      rules  - rules only, no network access.
      hybrid - an LLM reviews only the items the rules marked as suspected.
      llm    - like hybrid, and the LLM also looks for items the rules missed. New items are suspected.
    thorough: also report weak candidates as suspected. Misses less, but raises many more false alarms.
    """

    def __init__(self, country: str = "kr", policy: Policy | None = None, mode: Mode = "rules",
                 llm: LLM | str | None = None, extra_rules: Iterable[Rule] = (), thorough: bool = False):
        country = ALIASES.get(country.lower(), country.lower())
        if country not in PACKS:
            raise ValueError(f"Unsupported country: {country} (supported: {', '.join(PACKS)})")
        if mode not in ("rules", "hybrid", "llm"):
            raise ValueError(f"Unknown mode: {mode}")
        if mode != "rules" and llm is None:
            raise ValueError(f"mode='{mode}' needs an llm")
        self.policy = policy or Policy.builtin(country)
        self.country = country
        self.mode, self.llm = mode, ChatLLM.choose(llm) if isinstance(llm, str) else llm
        self.rules = (*PACKS[country], *(THOROUGH[country] if thorough else ()), *extra_rules)
        unknown = {r.type for r in self.rules} - self.policy.types.keys()
        if unknown:
            raise ValueError(f"The policy has no level for these types: {sorted(unknown)}")

    def scan(self, text: str) -> Result:
        norm = _normalize(text)
        bounds: list[tuple[int, int]] = []
        found = [m for rule in self.rules if not rule.needs_identity for m in rule.find(norm.text, ())]
        stacked, places = _stacked(norm.text)
        below = [m for rule in self.rules if not rule.needs_identity for m in rule.find(stacked, ())] if places else []
        found += _put_back(below, places)
        found += find_tables(norm.text, set(self.policy.types), self.policy.language == "ko", bounds)
        found += _repeat_names(norm.text, _resolve(found), self.policy.language)
        identities, likely_names = _people(_resolve(found))
        found += [m for rule in self.rules if rule.needs_identity for m in rule.find(norm.text, identities, likely_names)]
        if places:
            near, likely_near = _people(_resolve(below))
            found += _put_back([m for rule in self.rules if rule.needs_identity for m in rule.find(stacked, near, likely_near)], places)

        entities = []
        for m in _extend_addresses(norm.text, _resolve(found), "ko" if self.country == "kr" else "en", bounds):
            start, end = norm.span(m.start, m.end)
            e = Entity(m.type, start, end, text[start:end],
                       Status.CONFIRMED if m.confirmed else Status.SUSPECTED, m.reason)
            self.policy.apply(e)
            entities.append(e)
        result = Result(text, entities, self.policy.id)
        if self.llm is not None and self.mode != "rules":
            judge_suspects(result, self.llm, self.policy)
            if self.mode == "llm":
                find_missed(result, self.llm, self.policy)
        return result

    def scan_file(self, path: str | Path) -> Result:
        """Extract the text of a file (PDF, Excel, Word, HWP and more) and scan it.

        Offsets (start, end) and redact() refer to the extracted text (result.text), not to the original file.
        Parts that could not be read, such as scanned pages and pictures, are listed in result.warnings.
        """
        document = read_file(path)
        result = self.scan(document.text)
        result.warnings[:0] = document.warnings
        return result


    def redact_file(self, path: str | Path, output: str | Path, levels: Iterable[int] = (1, 2, 3), include_suspected: bool = True,
                    overwrite: bool = False, dpi: int = 200) -> Result:
        """Save a masked copy to output with the original layout. The original file is not changed.

        Supports txt, csv, json, html, docx, xlsx, pptx, hwpx and pdf. Masked PDF pages become pictures (dpi sets their resolution).
        The copy is read again before it is saved. If a masked value is still there, nothing is saved and RedactionError is raised.
        Parts that could not be masked, such as text inside pictures, are listed in result.warnings.
        """
        return _redact_file(self.scan, path, output, levels, include_suspected, overwrite, dpi)


def scan_file(path: str | Path, **options) -> Result:
    """Scan one file. Options are the same as for :class:`Scanner`."""
    return Scanner(**options).scan_file(path)


def scan(text: str, **options) -> Result:
    """Shortcut for a single scan. Options are the same as for :class:`Scanner`."""
    return Scanner(**options).scan(text)


def redact_file(path: str | Path, output: str | Path, levels: Iterable[int] = (1, 2, 3), include_suspected: bool = True, overwrite: bool = False,
                dpi: int = 200, **options) -> Result:
    """Mask the personal data in a file and save it as a new file. Same as :meth:`Scanner.redact_file`."""
    return Scanner(**options).redact_file(path, output, levels, include_suspected, overwrite, dpi)
