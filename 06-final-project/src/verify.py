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

    def to_dict(self) -> dict:
        return self.__dict__.copy()


def check_citation(document: str, location: str, quote: str,
                   docs: dict[str, SourceDoc]) -> CheckedCitation:
    doc = docs.get(document)
    if doc is None:
        return CheckedCitation(document, location, quote, False, False,
                               f"unknown document '{document}'")

    q = normalize(quote)
    if not q:
        return CheckedCitation(document, location, quote, False, False, "empty quote")

    if q not in normalize(doc.text):
        return CheckedCitation(document, location, quote, False, False,
                               f"quote not found in {document}")

    section_text = doc.locations.get(normalize_location(location))
    if section_text is None:
        return CheckedCitation(document, location, quote, True, False,
                               f"quote found in {document}, but location '{location}' does not exist")
    if q not in normalize(section_text):
        return CheckedCitation(document, location, quote, True, False,
                               f"quote found in {document}, but not in '{location}'")
    return CheckedCitation(document, location, quote, True, True)
