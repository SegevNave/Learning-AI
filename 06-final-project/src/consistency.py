"""Consistency checks between what the model says and what it cites.

These checks only produce warnings for the JSON output. They never change the
answer or the strength (strength comes only from verified citations).
"""

from sources import SourceDoc


def past_questionnaire_warning(claim_number: int, check: dict, supporting: list[dict],
                               docs: dict[str, SourceDoc]) -> str | None:
    """Warn if the model says a past answer states the same fact but doesn't cite it.

    `check` is the claim's past_questionnaire_check; `supporting` is the claim's
    supporting citations (CheckedCitation dicts).
    """
    if not check.get("same_fact"):
        return None
    cited_past = [c for c in supporting
                  if c["document"] in docs and docs[c["document"]].kind == "questionnaire"]
    if cited_past:
        return None
    related = check.get("related_question") or "an unnamed question"
    return (f"Claim {claim_number}: past_questionnaire_check says {related} states the same fact, "
            "but no past questionnaire citation supports this claim.")
