"""Pipeline v2: answer first, then a separate source-finding call for each claim.

Step 1 (one call, all sources in the cached system prompt): understanding, answer,
claims (text only) and gaps.
Step 2 (one call per claim): retrieve the top-k chunks by similarity to the claim
text, and ask for supporting and contradicting citations from those chunks only.
Code checks are the same as v1: verify every quote (with citation correction),
strength per claim, weakest claim wins, no-source rule. v2 does not use the
past_questionnaire_check relation or the consistency warnings.

Pipeline v2.1 adds step 3 after the source step: one completeness check per
question over the chunks already retrieved for its claims (no new search). Each
missing fact with a verified quote becomes a new claim: it goes through the
source step like any other claim, its sentence is appended to the answer, and a
line is added to gaps. Facts whose quote fails are dropped (recorded in the JSON).
"""

import threading
import time
from collections import Counter
from concurrent.futures import Executor
from dataclasses import dataclass, field

import anthropic

import config
from answer import Result, apply_no_source_rule, citation_gaps, structured_call
from prompt_v2 import (COMPLETENESS_INSTRUCTIONS, SOURCES_INSTRUCTIONS, build_answer_prompt,
                       build_completeness_message, build_sources_message)
from retrieval import Index
from schemas_v2 import AnswerDraft
from sources import SourceDoc
from strength import claim_strength
from verify import CheckedCitation, check_citation, normalize_location


@dataclass
class ResultV2(Result):
    calls: int = 0           # model calls made for this question
    seconds: float = 0.0     # wall time for this question (both steps)
    step_usage: dict = field(default_factory=dict)  # {"answer", "sources", "completeness"}: usage
    completeness: dict | None = None  # v2.1 only: chunks read, added and dropped facts, error


@dataclass
class ClaimOutput:
    """What step 2 produced for one claim, before the code checks."""
    text: str
    parsed: object | None    # ClaimSources, or None on error
    usage: dict
    error: str | None
    retrieved: list[dict]    # [{"chunk": id, "document", "location", "score"}]
    seconds: float = 0.0
    added_by: str | None = None                # "completeness_check" for claims added in step 3
    seed_citation: CheckedCitation | None = None  # the completeness check's verified citation
    question_part: str | None = None


@dataclass
class AddedFact:
    fact: str
    question_part: str
    citation: CheckedCitation


def handle_completeness(parsed, docs: dict[str, SourceDoc]) -> tuple[list[AddedFact], list[dict]]:
    """Verify each missing fact's quote. Returns (facts to add, dropped facts for the JSON)."""
    added, dropped = [], []
    for m in parsed.missing if parsed is not None else []:
        c = check_citation(m.citation.document, m.citation.location, m.citation.quote, docs)
        if c.found:
            added.append(AddedFact(m.fact.strip(), m.question_part, c))
        else:
            dropped.append({"fact": m.fact, "question_part": m.question_part, "citation": c.to_dict()})
    return added, dropped


def _add_usage(total: Counter, usage: dict) -> None:
    total.update({k: v for k, v in usage.items() if isinstance(v, int)})


def check_claim(n: int, out: ClaimOutput, docs: dict[str, SourceDoc]) -> tuple[dict, str, list[str]]:
    """Code checks for one claim's step-2 output. Returns (claim dict, strength, gap notes)."""
    if out.parsed is None:
        sup, con = [], []
    else:
        sup = [check_citation(c.document, c.location, c.quote, docs) for c in out.parsed.supporting]
        con = [check_citation(c.document, c.location, c.quote, docs) for c in out.parsed.contradicting]
    if out.seed_citation is not None:
        # The completeness check's citation is a source; the source step may add more.
        key = (out.seed_citation.document, normalize_location(out.seed_citation.location))
        sup = [out.seed_citation] + [c for c in sup
                                     if (c.document, normalize_location(c.location)) != key]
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
    if out.added_by:
        claim["added_by"] = out.added_by
        claim["question_part"] = out.question_part
    return claim, strength, gaps


def assemble(qid: str, question: str, draft, draft_usage: dict, draft_error: str | None,
             outputs: list[ClaimOutput], docs: dict[str, SourceDoc], seconds: float = 0.0,
             completeness: dict | None = None) -> ResultV2:
    """Turn the step outputs into a result, applying the v1 code checks.

    `outputs` holds the draft's claims first, then any claims added by the completeness
    check (added_by set). `completeness` is the step-3 record (v2.1), or None.
    """
    result = ResultV2(id=qid, question=question, seconds=round(seconds, 2))
    total = Counter()
    _add_usage(total, draft_usage)
    sources_usage = Counter()
    for o in outputs:
        _add_usage(sources_usage, o.usage)
    total.update(sources_usage)
    result.step_usage = {"answer": draft_usage, "sources": dict(sources_usage)}
    result.calls = 1 + len(outputs)
    if completeness is not None:
        _add_usage(total, completeness.get("usage", {}))
        result.step_usage["completeness"] = completeness.get("usage", {})
        result.calls += 1 if completeness.get("called") else 0
        result.completeness = completeness
    result.usage = dict(total)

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

    answer = draft.answer
    for n, out in enumerate(outputs, start=1):
        if out.added_by:
            answer = f"{answer.rstrip()} {out.text}"
            c = out.seed_citation
            code_gaps.append(f"Added by the completeness check: {out.text} ({c.document} §{c.location})")
    if completeness is not None and completeness.get("error"):
        code_gaps.append(f"Automated check: completeness check failed: {completeness['error']}.")

    apply_no_source_rule(result, draft.no_source_found, answer, draft.gaps,
                         strengths, code_gaps)
    return result


class PipelineV2:
    def __init__(self, client: anthropic.Anthropic, docs_list: list[SourceDoc], index: Index,
                 sources_model, sources_text: str, claim_pool: Executor, completeness_model=None):
        self.client = client
        self.docs = {d.name: d for d in docs_list}
        self.index = index
        self.sources_model = sources_model
        self.answer_system = [{"type": "text", "text": build_answer_prompt(sources_text),
                               "cache_control": {"type": "ephemeral"}}]
        self.claim_pool = claim_pool
        self.completeness_model = completeness_model  # set: pipeline v2.1
        self.chunks_by_id = {c.id: c for c in index.chunks}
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
            self.sources_model, config.V2_SOURCES_EFFORT, config.V2_SOURCES_MAX_TOKENS,
            model=config.V2_SOURCES_MODEL or config.MODEL)
        return ClaimOutput(claim, parsed, usage, error, retrieved, time.monotonic() - t0)

    def run(self, qid: str, question: str) -> ResultV2:
        t0 = time.monotonic()
        draft, usage, error = structured_call(self.client, self.answer_system, question, AnswerDraft,
                                              config.EFFORT, config.MAX_TOKENS)
        outputs: list[ClaimOutput] = []
        completeness = None
        if error is None and not draft.no_source_found:
            futures = [self.claim_pool.submit(self.find_sources, question, c.text) for c in draft.claims]
            outputs = [f.result() for f in futures]
            if self.completeness_model is not None and outputs and not any(o.error for o in outputs):
                completeness, added = self.check_completeness(question, draft, outputs)
                futures = [self.claim_pool.submit(self.find_sources, question, a.fact) for a in added]
                for a, f in zip(added, futures):
                    out = f.result()
                    out.added_by, out.seed_citation, out.question_part = \
                        "completeness_check", a.citation, a.question_part
                    outputs.append(out)
        return assemble(qid, question, draft, usage, error, outputs, self.docs, time.monotonic() - t0,
                        completeness)

    def check_completeness(self, question: str, draft, outputs: list[ClaimOutput]):
        """Step 3: one call over the distinct chunks already retrieved for the claims."""
        best: dict[str, float] = {}
        for o in outputs:
            for r in o.retrieved:
                best[r["chunk"]] = max(best.get(r["chunk"], -1.0), r["score"])
        chunks = [self.chunks_by_id[cid] for cid in sorted(best, key=lambda c: -best[c])]
        parsed, usage, error = structured_call(
            self.client, COMPLETENESS_INSTRUCTIONS,
            build_completeness_message(question, draft.answer, [o.text for o in outputs], chunks),
            self.completeness_model, config.V2_COMPLETENESS_EFFORT, config.V2_SOURCES_MAX_TOKENS)
        added, dropped = handle_completeness(parsed, self.docs)
        record = {"called": True, "chunks": len(chunks), "usage": usage, "error": error,
                  "proposed": len(parsed.missing) if parsed is not None else 0,
                  "added": [{"fact": a.fact, "question_part": a.question_part,
                             "citation": a.citation.to_dict()} for a in added],
                  "dropped": dropped}
        return record, added
