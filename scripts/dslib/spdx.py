"""Recognise licence texts. A heuristic, not legal advice.

A permissive or public-domain licence is only recognised when the file holds its
standard text and nothing else but a title, copyright lines, links and a stray
file path: a clause added to "MIT" or removed from it is exactly what must not
pass as MIT. The texts
are compared as word sequences (case, punctuation, line breaks and list markers
do not count) by their SHA-256, so none of them is stored here. Anything else is
``LicenseRef-Custom`` and needs a person.

Copyleft and Creative Commons BY licences are recognised by their titles only:
the catalog never treats a copyleft one as copyable.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from typing import Dict, List, NamedTuple, Set, Tuple

CUSTOM = "LicenseRef-Custom"
COMMONS = "LicenseRef-MIT-Commons-Clause"


class _Body(NamedTuple):
    spdx: str
    start: str  # words the text begins with
    end: str  # words it ends with
    digest: str  # first 16 hex digits of the SHA-256 of the whole word sequence


_MIT = ("permission is hereby granted free of charge to any person obtaining", "use or other dealings in the software")
_BSD = ("redistribution and use in source and binary forms with or without modification are permitted",
        "even if advised of the possibility of such damage")
_ISC = ("permission to use copy modify", "use or performance of this software")
_APACHE_TERMS = "terms and conditions for use reproduction and distribution"
_NOTICE_START = "licensed under the apache license version 2 0 the license"  # the short form, also quoted in the appendix
_BODIES = (
    _Body("MIT", _MIT[0], _MIT[1], "0cf21bdfd1964a97"),
    _Body("MIT-0", _MIT[0], _MIT[1], "a181c333030f65eb"),
    _Body("Apache-2.0", _APACHE_TERMS, "end of terms and conditions", "d9b58b41697ed332"),
    # The same terms with one added article, "submitted to the Licensor": it changes no term, and this copy is widespread.
    _Body("Apache-2.0", _APACHE_TERMS, "end of terms and conditions", "e30728b957a4443f"),
    _Body("Apache-2.0", _NOTICE_START, "limitations under the license", "d827a378848432dd"),
    _Body("BSD-2-Clause", _BSD[0], _BSD[1], "4fead2f7341b6bbb"),
    _Body("BSD-3-Clause", _BSD[0], _BSD[1], "beba9b4446d96451"),
    _Body("ISC", _ISC[0], _ISC[1], "87fda540ab051a9c"),
    _Body("ISC", _ISC[0], _ISC[1], "aa5b03215e5602cc"),  # the older "copy, modify, and distribute"
    _Body("0BSD", _ISC[0], _ISC[1], "4567f6a231526c1c"),
    _Body("Zlib", "this software is provided as is without any express or implied warranty",
          "removed or altered from any source distribution", "9ddc78a5797b5008"),
    _Body("Unlicense", "this is free and unencumbered software released into the public domain",
          "use or other dealings in the software", "e6e60d2037efe588"),
    _Body("CC0-1.0", "statement of purpose", "to this cc0 or use of the work", "b1124a04e346e36b"),
)
# Official text around a licence that adds nothing to it: may accompany the body, never stands for it.
_EXTRAS = (
    # the "how to apply" appendix after the Apache terms
    _Body("Apache-2.0", "appendix how to apply the apache license to your work", "limitations under the license", "e2508a45906e5168"),
    # the "not a law firm" preamble Creative Commons puts above the CC0 legal code
    _Body("CC0-1.0", "creative commons corporation is not a law firm",
          "disclaims liability for damages resulting from the use of this document or the information or works provided hereunder", "6306d25106a15ca1"),
)

# Bounds that keep a hostile file cheap: no standard text is longer, and none is quoted this often.
_MAX_BODY_WORDS = 2500
_MAX_OPENINGS = 20

# The only places where the standard texts name the holder. A captured name may not look like a condition.
_HOLDER = r"((?:\S+ ){0,11}?\S+?)"
_PLACEHOLDERS = tuple((re.compile(pattern), replacement) for pattern, replacement in (
    (r"neither the name (?:of )?%s nor the names (?:of )?(?:its |their |any |other )?contributors" % _HOLDER,
     "neither the name of h nor the names of its contributors"),
    (r"this software is provided by %s as is" % _HOLDER, "this software is provided by h as is"),
    (r"as is and %s disclaims all warranties" % _HOLDER, "as is and h disclaims all warranties"),
    (r"in no event shall %s be liable for any (special|direct)" % _HOLDER, r"in no event shall h be liable for any \2"),
))
# Words that turn a name, a title or a copyright line into a condition.
_CONDITION_RE = re.compile(
    r"\b(not|no|never|may|must|shall|only|except|unless|however|provided|subject|commercial\w*|non|prohibit\w*|require\w*|restrict\w*"
    r"|permi\w*|licen[cs]\w*|personal|evaluation|paid|pay|fees?|purchase\w*|sell\w*|sale|resale|redistribut\w*|terms|conditions"
    r"|use|used|using|agreement|forbid\w*|disallow\w*|allow\w*|cannot|should|would|if|your|buy\w*|charge\w*|price\w*|revok\w*"
    r"|please|consent|void|be|liable|damages|warrant\w*|free\s+(?:for|to)|noncommercial\w*|nonprofit\w*|unlicen[cs]\w*|exclud\w*|exclusiv\w*"
    r"|[al]?gpl\w*|eula|cc\W?by|resell\w*|academic\w*|educational|attribution|credits?|watermarks?|keep|retain\w*|remov\w*|links?|backlinks?)\b"
    "|[\u4ec5\u50c5\u7981]|\u4e0d\u5f97|\u5546\u7528|\u5546\u4e1a|\u5546\u696d|\u6388\u6743|\u6388\u6b0a|\u8bb8\u53ef|\u8a31\u53ef|\u672a\u7ecf|\u672a\u7d93|\u8f6c\u8f7d|\u8f49\u8f09"  # only, forbidden, commercial, licence ...
)
# The words in small letters that copyright lines are made of besides names. Two others make a sentence of the line,
# and a sentence can be a condition ("Keep the footer link in every page"); one can be a name ("shadcn").
_SMALL_WORDS = frozenset(
    "a ab affiliates ag al all amp an and are as at author authors bin bv bvba by c co collective community companies company contributor "
    "contributors copyright corp da dal de del della den der details developer developers di dos du e el et family file for formerly "
    "foundation from gmbh group gt held her his holder holders ibn ii iii in inc individual individuals is it its kg la las le les "
    "limited listed llc los lt ltd maintainer maintainers many member members more name now nv of on or organization organizations "
    "original other others our own owner owners oy part parts portions present project projects respective rights sa san see srl "
    "subsidiaries subsidiary team teams the their to und university van various ver von was with y year yyyy zu".split())
_SMALL_WORD_RE = re.compile(r"(?<![\w@.'/-])[^\W\d_]+(?:'[^\W\d_]+)?(?![\w@/-]|\.\w)")
_TITLES = frozenset((
    "license", "licence", "mit", "mit license", "the mit license", "the mit license mit", "mit license mit", "expat license",
    "isc", "isc license", "the isc license", "isc license isc", "0bsd", "bsd license", "bsd 2 clause license", "bsd 3 clause license",
    "bsd 2 clause simplified license", "bsd 3 clause new or revised license", "2 clause bsd license", "3 clause bsd license",
    "software license agreement bsd license", "zlib", "zlib license", "the zlib license", "unlicense", "the unlicense",
    "apache license", "apache license 2 0", "apache 2 0 license", "apache license version 2 0", "version 2 0 january 2004",
    "apache license version 2 0 january 2004", "cc0 1 0 universal", "creative commons legal code",
    "creative commons zero v1 0 universal", "all rights reserved", "for more information please refer to",
    "for more information please see", "mit license expat", "bsd zero clause license",
))
_PATH_RE = re.compile(r"(?:[\w.@-]+/)+[\w.@-]+\.[A-Za-z0-9]{1,5}", re.ASCII)
_TERM_STEM_RE = re.compile(r"commerc|licen|eula|gpl")  # inside a longer word, where _CONDITION_RE does not look
_PERSON_RE = re.compile(r"^[^<>()@]{2,60}[<(][^\s<>()]+@[^\s<>()]+[>)][.,]?$")  # a holder on a line of their own
_MARKER_RE = re.compile(r"^[ \t]*(?:[-*\u2022\u00b7]|\d{1,2}[.)]|\([0-9a-z]{1,3}\)|(?:[a-z]|[ivx]{1,4})[.)])[ \t]+")
_URL_RE = re.compile(r"<?\bhttps?://[^\s<>()\"']+>?")
_COPYRIGHT_LINE_RE = re.compile(
    # "Copyright Some Name", not a wrapped line of the licence itself ("COPYRIGHT HOLDERS BE LIABLE")
    r"^(?:(?i:portions\s+)?(?i:copyright)\s+(?!(?i:holders?|notices?|owners?|laws?|interests?|and|or)\b)[A-Z\u00c0-\u00de\[<{]"
    r"|(?i:(?:portions\s+)?(?:copyright\s*)?(?:\(c\)|\u00a9)|(?:portions\s+)?copyright\s*\d{4}))"
)

# Recognised by title; (spdx, required phrases, forbidden phrases). First match wins.
_TITLED: Tuple[Tuple[str, Tuple[str, ...], Tuple[str, ...]], ...] = (
    ("AGPL-3.0", ("gnu affero general public license", "version 3"), ()),
    ("LGPL-3.0", ("gnu lesser general public license", "version 3"), ()),
    ("GPL-3.0", ("gnu general public license", "version 3, 29 june 2007"), ()),
    ("GPL-2.0", ("gnu general public license", "version 2, june 1991"), ()),
    ("MPL-2.0", ("mozilla public license version 2.0",), ()),
    ("CC-BY-NC-SA-4.0", ("creative commons", "attribution-noncommercial-sharealike 4.0"), ()),
    ("CC-BY-NC-ND-4.0", ("creative commons", "attribution-noncommercial-noderivatives 4.0"), ()),
    ("CC-BY-NC-4.0", ("creative commons", "attribution-noncommercial 4.0"), ()),
    ("CC-BY-SA-4.0", ("creative commons", "attribution-sharealike 4.0"), ()),
    ("CC-BY-ND-4.0", ("creative commons", "attribution-noderivatives 4.0"), ()),
)
# Phrases that only say which standard text an altered file started from.
_RESEMBLES = (
    ("MIT", "permission is hereby granted, free of charge"),
    ("Apache-2.0", "apache license"),
    ("BSD", "redistribution and use in source and binary forms"),
    ("ISC", "permission to use, copy, modify"),
    ("Zlib", "this software is provided 'as-is'"),
    ("Unlicense", "free and unencumbered software"),
    ("CC-BY-4.0", "attribution 4.0"),
    ("CC0-1.0", "cc0"),
)
_HINTS = (
    ("commons clause", "Commons Clause: the software may not be sold, sublicensed or redistributed as such"),
    ("commons-clause", "Commons Clause: the software may not be sold, sublicensed or redistributed as such"),
    ("noncommercial", "non-commercial restriction"),
    ("non-commercial", "non-commercial restriction"),
    ("no derivative", "no-derivatives restriction"),
    ("noderivatives", "no-derivatives restriction"),
)


def _norm(text: str) -> str:
    text = text.replace("\u201c", '"').replace("\u201d", '"').replace("\u2018", "'").replace("\u2019", "'")
    return re.sub(r"\s+", " ", text.lower())


def _words(line: str) -> List[str]:
    return re.findall(r"[^\W_]+", _MARKER_RE.sub("", _URL_RE.sub(" ", line.casefold())))


def _is_condition(line: str) -> bool:
    """Whether a copyright line, or a holder on a line of their own, says more than who and when."""
    small = [word for word in _SMALL_WORD_RE.findall(re.sub(r"(?<!\S)[^\s@]+@\S+", " ", line)) if word.islower() and word not in _SMALL_WORDS]
    return len(small) > 1 or bool(_CONDITION_RE.search(line.lower()))


def _is_copyright_line(line: str) -> bool:
    bare = line.lstrip(" \t*#/;>!-_").rstrip()
    if not _COPYRIGHT_LINE_RE.match(bare) or len(bare) > 300:
        return False
    plain = re.sub(r"(?i)all rights reserved", " ", _URL_RE.sub(" ", bare))
    return len(plain.split()) <= 30 and not _is_condition(plain)


def _is_person_line(line: str) -> bool:
    bare = line.strip(" \t*#/;>-_")
    return len(bare) <= 200 and bool(_PERSON_RE.match(bare)) and not _is_condition(bare)


def _is_stray_path(line: str) -> bool:
    """A file path pasted in by accident, such as "app/page.tsx", adds no term. No other single word is let through:
    "noncommercial", "UNLICENSED" or "CC-BY-NC-4.0" alone on a line is a condition."""
    token = line.strip()
    named = token.lower().replace("_", " ")
    return len(token) <= 80 and bool(_PATH_RE.fullmatch(token)) and not (_CONDITION_RE.search(named) or _TERM_STEM_RE.search(named))


def _find(words: List[str], wanted: List[str], start: int, within: int = 0) -> int:
    """Index of ``wanted`` in ``words`` from ``start`` on (``within``: only that many words further), else -1."""
    first, size = wanted[0], len(wanted)
    last = len(words) - size
    for i in range(start, (min(last, start + within) if within else last) + 1):
        if words[i] == first and words[i:i + size] == wanted:
            return i
    return -1


def _digest(words: List[str]) -> str:
    text = " ".join(words)
    for pattern, replacement in _PLACEHOLDERS:
        match = pattern.search(text)
        if match and not _CONDITION_RE.search(match.group(1).replace("contributors", "")):
            text = text[: match.start()] + match.expand(replacement) + text[match.end():]
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _standard_texts(words: List[str]) -> Tuple[Set[str], List[bool]]:
    """(licences whose standard text is in ``words``, which words belong to one of them)."""
    found = set()  # type: Set[str]
    used = [False] * len(words)
    for body in _BODIES:
        if body.start == _NOTICE_START and "Apache-2.0" not in found and _find(words, _APACHE_TERMS.split(), 0) >= 0:
            continue  # the file holds the terms in an altered form: the notice quoted below them proves nothing
        start, end = body.start.split(), body.end.split()
        at = _find(words, start, 0)
        for _ in range(_MAX_OPENINGS):
            if at < 0:
                break
            stop = _find(words, end, at, _MAX_BODY_WORDS)
            if stop >= 0:
                stop += len(end)
                if not any(used[at:stop]) and _digest(words[at:stop]) == body.digest:
                    found.add(body.spdx)
                    used[at:stop] = [True] * (stop - at)
            at = _find(words, start, at + 1)
    for extra in _EXTRAS:
        if extra.spdx not in found:
            continue
        end = extra.end.split()
        at = _find(words, extra.start.split(), 0)
        stop = _find(words, end, at, _MAX_BODY_WORDS) if at >= 0 else -1
        if stop >= 0 and _digest(words[at:stop + len(end)]) == extra.digest:
            used[at:stop + len(end)] = [True] * (stop + len(end) - at)
    return found, used


def _hints(text: str) -> List[str]:
    lowered = _norm(text)
    return list(dict.fromkeys(message for needle, message in _HINTS if needle in lowered))


def detect(text: str) -> Tuple[str, List[str]]:
    """(SPDX id or a LicenseRef, hints about restrictions) for the text of one licence file."""
    text = unicodedata.normalize("NFKC", text.lstrip("\ufeff"))
    lowered = _norm(text)
    if "commons clause" in lowered or "commons-clause" in lowered:
        grant = "permission is hereby granted, free of charge" in lowered
        return (COMMONS if grant else CUSTOM), _hints(text)

    lines = text.splitlines()
    words = []  # type: List[str]
    where = []  # type: List[int]
    for number, line in enumerate(lines):
        if _is_copyright_line(line) or _is_person_line(line):
            continue
        for word in _words(line):
            words.append(word)
            where.append(number)
    found, used = _standard_texts(words)

    left: Dict[int, List[str]] = {}
    for index, word in enumerate(words):
        if not used[index]:
            left.setdefault(where[index], []).append(word)
    extra = sorted(number for number, rest in left.items()
                   if " ".join(rest) not in _TITLES and not _is_stray_path(lines[number])
                   and not (rest[:3] == ["spdx", "license", "identifier"] and len(found) == 1))

    if found:
        if len(found) > 1:
            return CUSTOM, ["holds the texts of more than one license: %s" % ", ".join(sorted(found))]
        spdx = found.pop()
        if not extra:
            return spdx, []
        hint = "has text beyond the standard %s license (first at line %d)" % (spdx, extra[0] + 1)
        return CUSTOM, [hint] + _hints("\n".join(lines[number] for number in extra))

    for spdx, required, forbidden in _TITLED:
        if all(phrase in lowered for phrase in required) and not any(phrase in lowered for phrase in forbidden):
            return spdx, _hints(text)
    for spdx, phrase in _RESEMBLES:
        if phrase in lowered:
            return CUSTOM, ["reads like %s but is not its standard text" % spdx] + _hints(text)
    return CUSTOM, _hints(text)
