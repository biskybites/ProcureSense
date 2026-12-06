"""Text normalisation shared by quote verification and the document store."""
from __future__ import annotations

import re
import unicodedata

_QUOTES = {"\u2018": "'", "\u2019": "'", "\u201a": "'", "\u201b": "'",
           "\u201c": '"', "\u201d": '"', "\u201e": '"', "\u00ab": '"', "\u00bb": '"'}
_DASHES = {"\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-",
           "\u2014": "-", "\u2015": "-", "\u2212": "-"}
_NUM_RE = re.compile(r"\d+(?:[.,]\d+)*")


def normalize(s: str) -> str:
    """Case-fold and unify quotes, dashes and whitespace. Joins words that were
    hyphenated across a line break."""
    if not s:
        return ""
    s = unicodedata.normalize("NFKC", s)
    s = re.sub(r"(\w)-[ \t]*\r?\n[ \t]*(\w)", r"\1\2", s)
    for table in (_QUOTES, _DASHES):
        for k, v in table.items():
            s = s.replace(k, v)
    s = s.replace("\u00a0", " ").replace("\u200b", "")
    s = re.sub(r"\s+", " ", s).strip()
    return s.casefold()


def numbers_in(s: str) -> list[str]:
    """All numbers in a string, with thousands commas removed ('65,000' -> '65000')."""
    return [n.replace(",", "").rstrip(".") for n in _NUM_RE.findall(s)]