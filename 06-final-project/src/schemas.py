"""Structured output the model returns for each question."""

from typing import Literal

from pydantic import BaseModel, Field


def build_answer_model(document_names: list[str]) -> type[BaseModel]:
    """Build the output schema, restricting `document` to the real source file names."""
    DocumentName = Literal[tuple(document_names)]  # type: ignore[valid-type]

    class Citation(BaseModel):
        document: DocumentName = Field(description="File name of the source document.")
        location: str = Field(
            description="Where the quote is: a policy section number such as '4.1' "
            "(or 'header' for the document header table), or a past questionnaire "
            "question ID such as 'Q14'."
        )
        quote: str = Field(
            description="Text copied exactly, character for character, from that location. "
            "Short: one sentence or phrase that supports or contradicts the claim."
        )

    class PastQuestionnaireCheck(BaseModel):
        related_question: str | None = Field(
            description="ID of the past questionnaire question that covers the same topic "
            "as this claim (for example 'Q11'), or null if none does."
        )
        same_fact: bool = Field(
            description="True if that past answer states the same fact as this claim "
            "(the wording may differ). False if it states a different fact, or if there "
            "is no related question."
        )
        note: str = Field(description="One short sentence explaining the decision.")

    class Claim(BaseModel):
        text: str = Field(description="One factual statement made in the answer.")
        # Filled before the citations, so the model checks the past questionnaire first.
        past_questionnaire_check: PastQuestionnaireCheck = Field(
            description="Fill this before the citations: look for a past questionnaire "
            "question on the same topic as this claim."
        )
        supporting: list[Citation] = Field(
            description="Sources that state this claim: each source location at most once, "
            "with one quote that covers the claim."
        )
        contradicting: list[Citation] = Field(
            description="Sources that state something different from this claim "
            "(a different number, period, yes/no, or scope). Different wording, or "
            "fewer details, is not a contradiction. Empty if none."
        )

    class QuestionAnswer(BaseModel):
        understanding: str = Field(
            description="How you understood the question, in one or two sentences."
        )
        no_source_found: bool = Field(
            description="True if the sources contain nothing that answers the question."
        )
        answer: str = Field(
            description="The answer to send to the customer, based only on the sources. "
            "Empty if no_source_found is true."
        )
        claims: list[Claim] = Field(
            description="The answer broken into its factual claims. Empty if no_source_found is true."
        )
        gaps: list[str] = Field(
            description="Possible gaps or weak points the security lead should check: parts "
            "of the question not covered, assumptions, ambiguous wording, conflicting sources."
        )

    return QuestionAnswer
