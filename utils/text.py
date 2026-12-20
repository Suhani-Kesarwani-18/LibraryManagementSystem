"""Text helpers used to standardize data before it is compared or stored."""
from __future__ import annotations

import re
import unicodedata

_WS = re.compile(r"\s+")
_NON_ALNUM = re.compile(r"[^\w\s]", re.UNICODE)


def collapse_whitespace(value: str | None) -> str:
    """Trim and replace runs of whitespace by a single space."""
    return _WS.sub(" ", (value or "")).strip()


def normalize_for_match(value: str | None) -> str:
    """Return a lower-case, punctuation-free form used to detect near-duplicates.

    'The  C Programming Language!' and 'the c programming language' both become
    'the c programming language'. This is only used for *matching*; the value shown
    to users keeps the original spelling.
    """
    text = unicodedata.normalize("NFKD", collapse_whitespace(value))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = _NON_ALNUM.sub(" ", text.casefold())
    return collapse_whitespace(text)
