"""Structured outputs for pipeline v2."""

from typing import Literal

from pydantic import BaseModel, Field


class ClaimText(BaseModel):
    text: str = Field(description="One factual statement made in the answer.")


class AnswerDraft(BaseModel):
    """Step 1: the answer and its claims, without citations."""
    understanding: str = Field(description="How you understood the question, in one or two sentences.")
    no_source_found: bool = Field(
        description="True if the sources contain nothing that answers the question.")
    answer: str = Field(description="The answer to send to the customer, based only on the sources. "
                                    "Empty if no_source_found is true.")
    claims: list[ClaimText] = Field(
        description="The answer broken into its factual claims. Empty if no_source_found is true.")
    gaps: list[str] = Field(
        description="Possible gaps or weak points the security lead should check: parts "
                    "of the question not covered, assumptions, ambiguous wording, conflicting sources.")


def build_sources_model(document_names: list[str]) -> type[BaseModel]:
    """Step 2: supporting and contradicting citations for one claim."""
    DocumentName = Literal[tuple(document_names)]  # type: ignore[valid-type]

    class Citation(BaseModel):
        document: DocumentName = Field(description="The excerpt's document name.")
        location: str = Field(description="The excerpt's location, copied exactly.")
        quote: str = Field(description="Text copied exactly, character for character, from the "
                                       "excerpt. Short: one sentence or phrase.")

    class ClaimSources(BaseModel):
        supporting: list[Citation] = Field(
            description="Excerpts that state this claim: each location at most once.")
        contradicting: list[Citation] = Field(
            description="Excerpts that state something different on the same specific point "
                        "(a different number, period, yes/no, or scope). Different wording, or "
                        "fewer details, is not a contradiction. Empty if none.")

    return ClaimSources


def build_completeness_model(document_names: list[str]) -> type[BaseModel]:
    """Step 3 (v2.1): facts the answer is missing, each with one citation."""
    DocumentName = Literal[tuple(document_names)]  # type: ignore[valid-type]

    class Citation(BaseModel):
        document: DocumentName = Field(description="The excerpt's document name.")
        location: str = Field(description="The excerpt's location, copied exactly.")
        quote: str = Field(description="Text copied exactly, character for character, from the "
                                       "excerpt. Short: one sentence or phrase.")

    class MissingFact(BaseModel):
        fact: str = Field(description="One sentence to add to the answer, in the first person plural.")
        question_part: str = Field(description="The part of the question this fact answers.")
        citation: Citation

    class CompletenessCheck(BaseModel):
        missing: list[MissingFact] = Field(description="Facts the answer is missing. Empty if none.")

    return CompletenessCheck
