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

    class Claim(BaseModel):
        text: str = Field(description="One factual statement made in the answer.")
        supporting: list[Citation] = Field(description="Sources that state this claim.")
        contradicting: list[Citation] = Field(
            description="Sources that state something different from this claim "
            "(for example a different number or period). Empty if none."
        )
        matches_question_terminology: bool = Field(
            description="True if the supporting source uses the same terms and framing "
            "as the question, so it clearly answers what was asked. False if matching "
            "the source to the question required interpretation."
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
