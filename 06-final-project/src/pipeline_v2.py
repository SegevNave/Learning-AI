"""Pipeline v2: answer first, then a separate source-finding call for each claim.

Step 1 (one call, all sources in the cached system prompt): understanding, answer,
claims (text only) and gaps.
Step 2 (one call per claim): retrieve the top-k chunks by similarity to the claim
text, and ask for supporting and contradicting citations from those chunks only.
Code checks are the same as v1: verify every quote (with citation correction),
strength per claim, weakest claim wins, no-source rule. v2 does not use the
past_questionnaire_check relation or the consistency warnings.
"""

import threading
import time
from collections import Counter
from concurrent.futures import Executor
from dataclasses import dataclass, field

import anthropic

import config
from answer import Result, apply_no_source_rule, citation_gaps, structured_call
from prompt_v2 import SOURCES_INSTRUCTIONS, build_answer_prompt, build_sources_message
from retrieval import Index
from schemas_v2 import AnswerDraft
from sources import SourceDoc
from strength import claim_strength
from verify import check_citation


@dataclass
class ResultV2(Result):
    calls: int = 0           # model calls made for this question
    seconds: float = 0.0     # wall time for this question (both steps)
    step_usage: dict = field(default_factory=dict)  # {"answer": usage, "sources": usage summed}


@dataclass
class ClaimOutput:
    """What step 2 produced for one claim, before the code checks."""
    text: str
    parsed: object | None    # ClaimSources, or None on error
    usage: dict
    error: str | None
    retrieved: list[dict]    # [{"chunk": id, "document", "location", "score"}]
    seconds: float = 0.0


def _add_usage(total: Counter, usage: dict) -> None:
    total.update({k: v for k, v in usage.items() if isinstance(v, int)})


def check_claim(n: int, out: ClaimOutput, docs: dict[str, SourceDoc]) -> tuple[dict, str, list[str]]:
    """Code checks for one claim's step-2 output. Returns (claim dict, strength, gap notes)."""
    if out.parsed is None:
        sup, con = [], []
    else:
        sup = [check_citation(c.document, c.location, c.quote, docs) for c in out.parsed.supporting]
        con = [check_citation(c.document, c.location, c.quote, docs) for c in out.parsed.contradicting]
    strength, reason = claim_strength(sup, con, docs)
    gaps = citation_gaps(n, sup + con)
    if out.error:
        gaps.append(f"Automated check (claim {n}): source-finding call failed: {out.error}.")
    claim = {
        "text": out.text,
        "strength": strength,
        "reason": reason,
        "supporting": [c.to_dict() for c in sup],
        "contradicting": [c.to_dict() for c in con],
        "retrieved": out.retrieved,
        "usage": out.usage,
        "seconds": round(out.seconds, 2),
        "error": out.error,
    }
    return claim, strength, gaps


def assemble(qid: str, question: str, draft, draft_usage: dict, draft_error: str | None,
             outputs: list[ClaimOutput], docs: dict[str, SourceDoc], seconds: float = 0.0) -> ResultV2:
    """Turn step 1 and step 2 outputs into a result, applying the v1 code checks."""
    result = ResultV2(id=qid, question=question, seconds=round(seconds, 2))
    total = Counter()
    _add_usage(total, draft_usage)
    sources_usage = Counter()
    for o in outputs:
        _add_usage(sources_usage, o.usage)
    total.update(sources_usage)
    result.usage = dict(total)
    result.step_usage = {"answer": draft_usage, "sources": dict(sources_usage)}
    result.calls = 1 + len(outputs)

    if draft_error:
        result.error = draft_error
        result.answer = config.ERROR_ANSWER
        result.gaps = [f"Automated check: {draft_error}."]
        return result

    result.understanding = draft.understanding
    result.model_no_source_found = draft.no_source_found
    code_gaps: list[str] = []
    strengths: list[str] = []
    for n, out in enumerate(outputs, start=1):
        claim, strength, gaps = check_claim(n, out, docs)
        result.claims.append(claim)
        strengths.append(strength)
        code_gaps += gaps

    failed = [o for o in outputs if o.error]
    if failed:
        # A claim whose sources could not be looked for is not "unsourced": flag the question.
        result.error = f"source-finding failed for {len(failed)} of {len(outputs)} claims"
        result.strength = "error"
        result.answer = config.ERROR_ANSWER
        result.claims_discarded, result.claims = result.claims, []
        result.gaps = list(draft.gaps) + code_gaps
        return result

    apply_no_source_rule(result, draft.no_source_found, draft.answer, draft.gaps,
                         strengths, code_gaps)
    return result


class PipelineV2:
    def __init__(self, client: anthropic.Anthropic, docs_list: list[SourceDoc], index: Index,
                 sources_model, sources_text: str, claim_pool: Executor):
        self.client = client
        self.docs = {d.name: d for d in docs_list}
        self.index = index
        self.sources_model = sources_model
        self.answer_system = [{"type": "text", "text": build_answer_prompt(sources_text),
                               "cache_control": {"type": "ephemeral"}}]
        self.claim_pool = claim_pool
        self._embed_lock = threading.Lock()

    def retrieve(self, claim: str):
        with self._embed_lock:  # one encoder, shared by all threads
            return self.index.search(claim, config.RETRIEVAL_TOP_K)

    def find_sources(self, question: str, claim: str) -> ClaimOutput:
        t0 = time.monotonic()
        hits = self.retrieve(claim)
        retrieved = [{"chunk": c.id, "document": c.document, "location": c.location,
                      "score": round(s, 4)} for c, s in hits]
        parsed, usage, error = structured_call(
            self.client, SOURCES_INSTRUCTIONS,
            build_sources_message(question, claim, [c for c, _ in hits]),
            self.sources_model, config.V2_SOURCES_EFFORT, config.V2_SOURCES_MAX_TOKENS)
        return ClaimOutput(claim, parsed, usage, error, retrieved, time.monotonic() - t0)

    def run(self, qid: str, question: str) -> ResultV2:
        t0 = time.monotonic()
        draft, usage, error = structured_call(self.client, self.answer_system, question, AnswerDraft,
                                              config.EFFORT, config.MAX_TOKENS)
        outputs: list[ClaimOutput] = []
        if error is None and not draft.no_source_found:
            futures = [self.claim_pool.submit(self.find_sources, question, c.text) for c in draft.claims]
            outputs = [f.result() for f in futures]
        return assemble(qid, question, draft, usage, error, outputs, self.docs, time.monotonic() - t0)
