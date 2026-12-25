"""Ask the model to answer one question, and post-process the result in code."""

from dataclasses import dataclass, field

import anthropic
from pydantic import BaseModel, ValidationError

import config
from consistency import past_questionnaire_warnings
from sources import SourceDoc
from strength import answer_strength, claim_strength
from verify import check_citation


@dataclass
class Result:
    id: str
    question: str
    understanding: str = ""
    answer: str = ""
    claims: list[dict] = field(default_factory=list)
    claims_discarded: list[dict] = field(default_factory=list)  # draft claims dropped by the no-source rule
    gaps: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)  # consistency checks; JSON only
    strength: str = "error"
    model_no_source_found: bool = False
    error: str | None = None
    usage: dict = field(default_factory=dict)


def call_model(client: anthropic.Anthropic, system_prompt: str,
               answer_model: type[BaseModel], question: str):
    """One structured-output call. Returns (parsed, usage dict, error message).

    Only the question text is sent; the question ID stays in code for the output file.
    """
    try:
        resp = client.messages.parse(
            model=config.MODEL,
            max_tokens=config.MAX_TOKENS,
            system=[{
                "type": "text",
                "text": system_prompt,
                "cache_control": {"type": "ephemeral"},  # sources are identical for every question
            }],
            messages=[{"role": "user", "content": question}],
            output_format=answer_model,
            output_config={"effort": config.EFFORT},
        )
    except anthropic.APIStatusError as e:
        return None, {}, f"API error {e.status_code}: {e.message}"
    except anthropic.APIConnectionError as e:
        return None, {}, f"connection error: {e}"
    except ValidationError as e:
        return None, {}, f"model output did not match the schema: {e.error_count()} errors"

    u = resp.usage
    usage = {
        "input_tokens": u.input_tokens,
        "cache_creation_input_tokens": u.cache_creation_input_tokens or 0,
        "cache_read_input_tokens": u.cache_read_input_tokens or 0,
        "output_tokens": u.output_tokens,
    }
    if resp.stop_reason == "refusal":
        return None, usage, "the model declined to answer (refusal)"
    if resp.stop_reason == "max_tokens":
        return None, usage, "the answer was cut off (max_tokens reached)"
    if resp.parsed_output is None:
        return None, usage, f"no structured output (stop reason: {resp.stop_reason})"
    return resp.parsed_output, usage, None


def process(qid: str, question: str, parsed, usage: dict, error: str | None,
            docs: dict[str, SourceDoc]) -> Result:
    """Verify quotes, compute strength, and apply the no-source rule."""
    result = Result(id=qid, question=question, usage=usage)
    if error:
        result.error = error
        result.answer = config.ERROR_ANSWER
        result.gaps = [f"Automated check: {error}."]
        return result

    result.understanding = parsed.understanding
    result.model_no_source_found = parsed.no_source_found
    code_gaps: list[str] = []
    strengths: list[str] = []

    for n, claim in enumerate(parsed.claims, start=1):
        sup = [check_citation(c.document, c.location, c.quote, docs) for c in claim.supporting]
        con = [check_citation(c.document, c.location, c.quote, docs) for c in claim.contradicting]
        strength, reason = claim_strength(sup, con, docs)
        strengths.append(strength)
        for c in sup + con:
            if c.problem:
                code_gaps.append(f"Automated check (claim {n}): {c.problem}.")
            if c.citation_corrected:
                code_gaps.append(f"Automated check (claim {n}): citation corrected; the quote is not in "
                                 f"{c.original_document} §{c.original_location}, but in "
                                 f"{c.document} §{c.location}.")
        claim_dict = {
            "text": claim.text,
            "strength": strength,
            "reason": reason,
            "past_questionnaire_check": claim.past_questionnaire_check.model_dump(),
            "supporting": [c.to_dict() for c in sup],
            "contradicting": [c.to_dict() for c in con],
        }
        result.warnings += past_questionnaire_warnings(
            n, claim_dict["past_questionnaire_check"],
            claim_dict["supporting"], claim_dict["contradicting"], docs)
        result.claims.append(claim_dict)

    result.strength = "none" if parsed.no_source_found else answer_strength(strengths)

    if result.strength == "none":
        # No verified source: don't send a drafted answer (product doc, section 3.4).
        result.answer = config.NO_SOURCE_ANSWER
        if parsed.no_source_found:
            code_gaps.insert(0, "The model found no relevant material in the sources.")
        else:
            code_gaps.insert(0, "Automated check: the model drafted an answer, but none of its "
                                "quotes could be verified, so the draft was discarded.")
            result.claims_discarded = result.claims
        result.claims = []
    else:
        result.answer = parsed.answer
        for n, c in enumerate(result.claims, start=1):
            if c["strength"] == "none":
                code_gaps.append(f"Automated check (claim {n}): no verified source for this claim.")

    result.gaps = list(parsed.gaps) + code_gaps
    return result
