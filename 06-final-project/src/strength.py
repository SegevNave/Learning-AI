"""Answer strength, computed in code from verified citations.

Implements the "expected strength formula" sheet of eval/eval-questionnaire.xlsx,
with the decisions agreed for version 1:

- Only citations whose quote was found in the cited document count.
- A source is a distinct document (two quotes from one policy = one source;
  the whole past questionnaire = one source).
- strong: at least 2 sources, and no contradiction from any source.
- medium: answer from policies, contradicted only by a questionnaire older than
  those policies; or one source from a past questionnaire, no contradiction;
  or one source that matches the question's terminology.
- weak: contradicted by a policy (covers both "answer from a questionnaire,
  contradicted by a policy" and policies contradicting each other); any other
  contradiction case the sheet does not cover; or one source that does not
  match the question's terminology.
- A claim's strength is computed per claim; the answer's strength is that of its
  weakest claim. If no claim has any verified source, the answer is "none".
"""

from verify import CheckedCitation
from sources import SourceDoc

RANK = {"none": 0, "weak": 1, "medium": 2, "strong": 3}


def claim_strength(supporting: list[CheckedCitation],
                   contradicting: list[CheckedCitation],
                   matches_terminology: bool,
                   docs: dict[str, SourceDoc]) -> tuple[str, str]:
    """Return (strength, reason) for one claim."""
    sup = {docs[c.document].name: docs[c.document] for c in supporting if c.found}
    con = {docs[c.document].name: docs[c.document] for c in contradicting if c.found}

    if not sup:
        return "none", "no verified supporting source"

    if con:
        if any(d.kind == "policy" for d in con.values()):
            return "weak", "contradicted by a policy"
        sup_policies = [d for d in sup.values() if d.kind == "policy"]
        if sup_policies:
            oldest_policy = min(d.date for d in sup_policies)
            if all(d.date < oldest_policy for d in con.values()):
                return "medium", "policy answer contradicted by an older questionnaire"
        return "weak", "contradicted by a source that is not older than the supporting policies"

    if len(sup) >= 2:
        return "strong", f"{len(sup)} sources, no contradiction"
    only = next(iter(sup.values()))
    if only.kind == "questionnaire":
        return "medium", "one source (past questionnaire), no contradiction"
    if matches_terminology:
        return "medium", "one source, matches the question's terminology"
    return "weak", "one source, does not match the question's terminology"


def answer_strength(claim_strengths: list[str]) -> str:
    """Weakest claim wins. "none" only if no claim has a verified source.

    A claim without a verified source, inside an answer that has other sourced
    claims, counts as "weak" (the answer is drafted, but flagged).
    """
    if not claim_strengths or all(s == "none" for s in claim_strengths):
        return "none"
    effective = ["weak" if s == "none" else s for s in claim_strengths]
    return min(effective, key=RANK.__getitem__)
