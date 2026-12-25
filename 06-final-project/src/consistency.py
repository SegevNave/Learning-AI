"""Consistency checks between what the model says and what it cites.

These checks only produce warnings for the JSON output. They never change the
answer or the strength (strength comes only from verified citations).
"""

from sources import SourceDoc
from verify import normalize_location


def _cites_past_question(citations: list[dict], question_id: str,
                         docs: dict[str, SourceDoc]) -> bool:
    """True if any citation points at that question of the past questionnaire."""
    target = normalize_location(question_id)
    return any(
        c["document"] in docs
        and docs[c["document"]].kind == "questionnaire"
        and normalize_location(c["location"]) == target
        for c in citations
    )


def past_questionnaire_warnings(claim_number: int, check: dict, supporting: list[dict],
                                contradicting: list[dict],
                                docs: dict[str, SourceDoc]) -> list[str]:
    """Warn when past_questionnaire_check and the citations disagree.

    - relation "same" but no supporting citation from that past question;
    - relation "different" but no contradicting citation from that past question.
    `supporting` / `contradicting` are CheckedCitation dicts.
    """
    related = check.get("related_question")
    relation = check.get("relation")
    if not related:
        return []
    if relation == "same" and not _cites_past_question(supporting, related, docs):
        return [f"Claim {claim_number}: past_questionnaire_check says {related} states the same "
                f"fact, but {related} is not cited as supporting."]
    if relation == "different" and not _cites_past_question(contradicting, related, docs):
        return [f"Claim {claim_number}: past_questionnaire_check says {related} states a different "
                f"fact, but {related} is not cited as contradicting."]
    return []
