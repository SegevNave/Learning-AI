"""Check, in code, that every quote the model cites really appears in its source."""

import re
from dataclasses import dataclass

from sources import SourceDoc

# Typographic variants treated as equal. Everything else must match exactly
# (including capital letters and punctuation).
_CHAR_MAP = str.maketrans({
    "‘": "'", "’": "'", "“": '"', "”": '"',
    "–": "-", "—": "-", "|": " ",
})


def normalize(text: str) -> str:
    """Ignore whitespace, Markdown emphasis/code markers, table pipes and quote/dash styles."""
    text = text.replace("**", "").replace("`", "").translate(_CHAR_MAP)
    return re.sub(r"\s+", " ", text).strip()


_END_PUNCTUATION = ".,;:"


def _contains(text: str, quote: str) -> tuple[bool, bool]:
    """Return (found, found_only_after_trimming).

    A single full stop, comma, semicolon or colon at the end of the quote is
    ignored. Everything else in the quote must match exactly.
    """
    if quote in text:
        return True, False
    if len(quote) > 1 and quote[-1] in _END_PUNCTUATION:
        trimmed = quote[:-1].rstrip()
        if trimmed and trimmed in text:
            return True, True
    return False, False


def normalize_location(location: str) -> str:
    loc = location.strip().lower()
    loc = re.sub(r"^(section|sec\.?|§)\s*", "", loc)
    return loc.rstrip(".").strip()


@dataclass
class CheckedCitation:
    document: str
    location: str
    quote: str
    found: bool                 # quote appears word for word in the cited document
    in_location: bool           # ...and inside the cited section / question
    problem: str | None = None  # human-readable reason when either check fails
    punctuation_trimmed: bool = False  # found only after ignoring final . , ; or :
    citation_corrected: bool = False   # document/location were changed to where the quote really is
    original_document: str | None = None
    original_location: str | None = None

    def to_dict(self) -> dict:
        return self.__dict__.copy()


def _count(text: str, quote: str) -> int:
    """Occurrences of the quote (or of the quote without one final mark) in the text."""
    n = text.count(quote)
    if n == 0 and len(quote) > 1 and quote[-1] in _END_PUNCTUATION:
        trimmed = quote[:-1].rstrip()
        n = text.count(trimmed) if trimmed else 0
    return n


def _smallest_location(doc: SourceDoc, quote: str) -> str:
    """The most specific location of the document whose text contains the quote.

    Sections include their subsections, so the shortest matching section is the
    deepest one. A section number is preferred over the heading text as the key.
    """
    matches = [(len(text), not re.match(r"^\d", key), key)
               for key, text in doc.locations.items() if _contains(normalize(text), quote)[0]]
    return min(matches)[2] if matches else "header"


def _find_elsewhere(quote: str, docs: dict[str, SourceDoc]) -> tuple[str, str] | None:
    """If the quote appears exactly once in all the sources, return (document, location)."""
    hits = [(name, n) for name, d in docs.items() if (n := _count(normalize(d.text), quote))]
    if len(hits) != 1 or hits[0][1] != 1:
        return None
    name = hits[0][0]
    return name, _smallest_location(docs[name], quote)


def check_citation(document: str, location: str, quote: str,
                   docs: dict[str, SourceDoc]) -> CheckedCitation:
    doc = docs.get(document)
    if doc is None:
        return CheckedCitation(document, location, quote, False, False,
                               f"unknown document '{document}'")

    q = normalize(quote)
    if not re.search(r"\w", q):  # empty, or only punctuation: nothing to verify
        return CheckedCitation(document, location, quote, False, False, "empty quote")

    found, trimmed = _contains(normalize(doc.text), q)
    if not found:
        elsewhere = _find_elsewhere(q, docs)
        if elsewhere is None:
            return CheckedCitation(document, location, quote, False, False,
                                   f"quote not found in {document}")
        new_doc, new_loc = elsewhere
        corrected = check_citation(new_doc, new_loc, quote, docs)
        corrected.citation_corrected = True
        corrected.original_document = document
        corrected.original_location = location
        return corrected

    section_text = doc.locations.get(normalize_location(location))
    if section_text is None:
        return CheckedCitation(document, location, quote, True, False,
                               f"quote found in {document}, but location '{location}' does not exist",
                               trimmed)
    in_section, trimmed_in_section = _contains(normalize(section_text), q)
    if not in_section:
        return CheckedCitation(document, location, quote, True, False,
                               f"quote found in {document}, but not in '{location}'", trimmed)
    return CheckedCitation(document, location, quote, True, True, None, trimmed_in_section)
