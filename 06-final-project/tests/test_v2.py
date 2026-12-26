"""Offline tests for pipeline v2: chunking, chunk headers, index cache, step 2 output handling,
and the retrieval-recall check in score.py. No API calls, no embedding model download.

Run from the repository root:
    python -m unittest discover -s 06-final-project/tests -v
"""

import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT / "src"))
sys.path.insert(0, str(PROJECT / "scripts"))

import config  # noqa: E402
from pipeline_v2 import ClaimOutput, assemble, check_claim, handle_completeness  # noqa: E402
from retrieval import Index, build_chunks  # noqa: E402
from schemas_v2 import AnswerDraft, build_completeness_model, build_sources_model  # noqa: E402
from score import parse_expected_sources, retrieval_recall  # noqa: E402
from sources import load_sources  # noqa: E402
from verify import normalize, normalize_location  # noqa: E402

BACKUP = "04-backup-and-disaster-recovery-policy.md"
ENCRYPTION = "03-encryption-and-data-protection-policy.md"
ACCESS = "02-access-control-policy.md"
PAST = "2025-brightwater-security-questionnaire.xlsx"

DOCS_LIST = load_sources()
DOCS = {d.name: d for d in DOCS_LIST}
CHUNKS = build_chunks(DOCS_LIST)
BY_ID = {c.id: c for c in CHUNKS}


class TestChunking(unittest.TestCase):
    def test_one_chunk_per_past_question(self):
        past = [c for c in CHUNKS if c.document == PAST]
        self.assertEqual(len(past), 30)
        c = BY_ID[f"{PAST}#Q14"]
        self.assertIn("Question:", c.text)
        self.assertIn("Answer: Backups of production systems are retained for 14 days", c.text)

    def test_only_lowest_level_sections(self):
        locations = {c.location for c in CHUNKS if c.document == BACKUP}
        self.assertIn("4.1", locations)
        self.assertIn("6.1", locations)
        self.assertNotIn("4", locations)   # "## 4." has subsections
        self.assertNotIn("6", locations)
        self.assertIn("3", locations)      # "## 3. Backup location" has none
        self.assertIn("header", locations)
        self.assertIn("revision history", locations)

    def test_chunk_holds_only_its_section(self):
        c = BY_ID[f"{BACKUP}#4.1"]
        self.assertIn("retained for 35 days", c.text)
        self.assertTrue(c.text.startswith("### 4.1"))
        self.assertNotIn("### 4.2", c.text)

    def test_every_policy_line_is_in_a_chunk(self):
        # Every line except the headings of sections that have subsections.
        for d in DOCS_LIST:
            if d.kind != "policy":
                continue
            joined = "\n".join(c.text for c in CHUNKS if c.document == d.name)
            for line in d.text.splitlines():
                if line.strip() and not line.startswith("# ") and not self._is_parent_heading(d, line):
                    self.assertIn(line.strip(), joined, f"{d.name}: {line!r}")

    @staticmethod
    def _is_parent_heading(doc, line):
        if not line.startswith("#"):
            return False
        num = line.lstrip("#").strip().split(" ", 1)[0].rstrip(".")
        return any(c.document == doc.name and c.location.startswith(num + ".") for c in CHUNKS)

    def test_parent_headings_are_not_chunks(self):
        self.assertNotIn(f"{BACKUP}#4", BY_ID)
        self.assertTrue(self._is_parent_heading(DOCS[BACKUP], "## 4. Backups"))

    def test_chunk_locations_are_valid_citation_locations(self):
        for c in CHUNKS:
            self.assertIn(normalize_location(c.location), DOCS[c.document].locations, c.id)

    def test_chunk_ids_unique(self):
        self.assertEqual(len(BY_ID), len(CHUNKS))


class TestChunkHeaders(unittest.TestCase):
    def test_policy_section_header(self):
        c = BY_ID[f"{BACKUP}#4.1"]
        first = c.indexed_text.splitlines()[0]
        self.assertEqual(first, f"[{BACKUP} | effective 2026-03-16 | section 4.1 {c.heading}]")
        self.assertTrue(c.indexed_text.endswith(c.text))

    def test_policy_header_chunk(self):
        c = BY_ID[f"{BACKUP}#header"]
        self.assertEqual(c.indexed_text.splitlines()[0], f"[{BACKUP} | effective 2026-03-16 | header]")
        self.assertIn("Effective date", c.text)

    def test_unnumbered_section_header(self):
        c = BY_ID[f"{BACKUP}#revision history"]
        self.assertEqual(c.indexed_text.splitlines()[0],
                         f"[{BACKUP} | effective 2026-03-16 | section Revision history]")

    def test_questionnaire_header(self):
        c = BY_ID[f"{PAST}#Q14"]
        self.assertRegex(c.indexed_text.splitlines()[0],
                         rf"^\[{PAST} \| answered_on 2025-11-18 \| Q14 \[.+\]\]$")


class _FakeEncoder:
    def __init__(self):
        self.calls = 0

    def encode(self, texts, normalize_embeddings=True, show_progress_bar=False):
        self.calls += 1
        v = np.array([[len(t) % 7 + 1.0, 1.0] for t in texts], dtype=np.float32)
        return v / np.linalg.norm(v, axis=1, keepdims=True)


class TestIndex(unittest.TestCase):
    def make(self, chunks, cache_dir, encoder):
        class TestIndex_(Index):
            @property
            def model(self):
                return encoder
        return TestIndex_(chunks, model_name="fake", cache_dir=cache_dir)

    def test_cache_is_reused_and_rebuilt_on_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            enc = _FakeEncoder()
            first = self.make(CHUNKS[:5], Path(tmp), enc)
            self.assertTrue(first.rebuilt)
            second = self.make(CHUNKS[:5], Path(tmp), enc)
            self.assertFalse(second.rebuilt)
            self.assertEqual(enc.calls, 1)
            np.testing.assert_array_equal(first.embeddings, second.embeddings)
            changed = self.make(CHUNKS[1:6], Path(tmp), enc)   # a "source change"
            self.assertTrue(changed.rebuilt)
            self.assertEqual(len(list(Path(tmp).glob("index-*.npz"))), 1)  # old cache removed

    def test_top_k_and_fewer_chunks_than_k(self):
        with tempfile.TemporaryDirectory() as tmp:
            idx = self.make(CHUNKS[:3], Path(tmp), _FakeEncoder())
            hits = idx.search_vector(idx.embeddings[1], k=8)
            self.assertEqual(len(hits), 3)                  # all of them
            self.assertEqual(hits[0][0].id, CHUNKS[1].id)   # most similar first
            self.assertEqual(len(idx.search_vector(idx.embeddings[0], k=2)), 2)


def _cite(document, location, quote):
    return SimpleNamespace(document=document, location=location, quote=quote)


def _sources(supporting=(), contradicting=()):
    return SimpleNamespace(supporting=list(supporting), contradicting=list(contradicting))


def _out(text, parsed, error=None):
    return ClaimOutput(text=text, parsed=parsed, usage={"input_tokens": 100, "output_tokens": 20},
                       error=error, retrieved=[{"chunk": "x", "document": BACKUP,
                                                "location": "4.1", "score": 0.8}])


QUOTE_POLICY = "All backups of Tier-1 systems are retained for 35 days"
QUOTE_PAST = "Backups of production systems are retained for 14 days"


class TestStep2Handling(unittest.TestCase):
    def test_schema_restricts_document_names(self):
        model = build_sources_model(list(DOCS))
        model.model_validate({"supporting": [{"document": BACKUP, "location": "4.1", "quote": "q"}],
                              "contradicting": []})
        with self.assertRaises(Exception):
            model.model_validate({"supporting": [{"document": "made-up.md", "location": "1",
                                                  "quote": "q"}], "contradicting": []})

    def test_two_sources_strong(self):
        out = _out("c", _sources([_cite(BACKUP, "4.1", QUOTE_POLICY),
                                  _cite(ENCRYPTION, "4.1", "Customers can configure a retention period")]))
        claim, strength, gaps = check_claim(1, out, DOCS)
        self.assertEqual(strength, "strong")
        self.assertEqual(gaps, [])
        self.assertEqual(claim["retrieved"][0]["location"], "4.1")

    def test_contradiction_by_older_questionnaire(self):
        out = _out("c", _sources([_cite(BACKUP, "4.1", QUOTE_POLICY)], [_cite(PAST, "Q14", QUOTE_PAST)]))
        _, strength, _ = check_claim(1, out, DOCS)
        self.assertEqual(strength, "medium")

    def test_failed_quote_does_not_count_and_is_reported(self):
        out = _out("c", _sources([_cite(BACKUP, "4.1", "retained for 30 days")]))
        claim, strength, gaps = check_claim(2, out, DOCS)
        self.assertEqual(strength, "none")
        self.assertFalse(claim["supporting"][0]["found"])
        self.assertTrue(any(g.startswith("Automated check (claim 2): quote not found") for g in gaps))

    def test_wrong_document_is_corrected(self):
        out = _out("c", _sources([_cite(ENCRYPTION, "4.1", QUOTE_POLICY)]))
        claim, strength, gaps = check_claim(1, out, DOCS)
        self.assertEqual(strength, "medium")
        self.assertTrue(claim["supporting"][0]["citation_corrected"])
        self.assertEqual(claim["supporting"][0]["document"], BACKUP)
        self.assertTrue(any("citation corrected" in g for g in gaps))

    def _draft(self, n_claims=2, no_source=False):
        return AnswerDraft(understanding="u", no_source_found=no_source, answer="" if no_source else "A.",
                           claims=[{"text": f"c{i}"} for i in range(n_claims)], gaps=["model gap"])

    def test_weakest_claim_wins_and_usage_is_summed(self):
        outs = [_out("c0", _sources([_cite(BACKUP, "4.1", QUOTE_POLICY),
                                     _cite(ACCESS, "5.1", "Administrative access is performed through "
                                                          "separate named admin accounts")])),
                _out("c1", _sources([_cite(BACKUP, "4.1", QUOTE_POLICY)]))]
        r = assemble("7", "q?", self._draft(), {"input_tokens": 10, "output_tokens": 5}, None, outs, DOCS)
        self.assertEqual(r.strength, "medium")
        self.assertEqual(r.answer, "A.")
        self.assertEqual(r.calls, 3)
        self.assertEqual(r.usage["input_tokens"], 210)
        self.assertEqual(r.step_usage["sources"]["output_tokens"], 40)
        self.assertEqual(r.gaps[0], "model gap")
        self.assertEqual(r.warnings, [])

    def test_no_verified_source_discards_the_draft(self):
        outs = [_out("c0", _sources([_cite(BACKUP, "4.1", "invented quote")])), _out("c1", _sources())]
        r = assemble("7", "q?", self._draft(), {}, None, outs, DOCS)
        self.assertEqual(r.strength, "none")
        self.assertEqual(r.answer, config.NO_SOURCE_ANSWER)
        self.assertEqual(r.claims, [])
        self.assertEqual(len(r.claims_discarded), 2)

    def test_model_no_source_found_makes_no_step2_calls(self):
        r = assemble("4", "q?", self._draft(0, no_source=True), {}, None, [], DOCS)
        self.assertEqual(r.strength, "none")
        self.assertEqual(r.calls, 1)
        self.assertEqual(r.gaps[0], "model gap")   # model gaps first, then code gaps (as v1)
        self.assertIn("no relevant material", r.gaps[1])

    def test_step1_error(self):
        r = assemble("4", "q?", None, {}, "API error 500: x", [], DOCS)
        self.assertEqual(r.strength, "error")
        self.assertEqual(r.answer, config.ERROR_ANSWER)

    def test_step2_error_flags_the_question(self):
        outs = [_out("c0", _sources([_cite(BACKUP, "4.1", QUOTE_POLICY)])),
                _out("c1", None, error="API error 529: overloaded")]
        r = assemble("7", "q?", self._draft(), {}, None, outs, DOCS)
        self.assertEqual(r.strength, "error")
        self.assertEqual(r.answer, config.ERROR_ANSWER)
        self.assertEqual(len(r.claims_discarded), 2)
        self.assertTrue(any("source-finding call failed" in g for g in r.gaps))


QUOTE_ADMIN = "Administrative access is performed through separate named admin accounts, never shared accounts."


def _missing(*facts):
    """A parsed CompletenessCheck: facts are (fact, document, location, quote)."""
    model = build_completeness_model(list(DOCS))
    return model.model_validate({"missing": [
        {"fact": f, "question_part": "part", "citation": {"document": d, "location": l, "quote": q}}
        for f, d, l, q in facts]})


class TestCompletenessHandling(unittest.TestCase):
    def test_empty_list(self):
        self.assertEqual(handle_completeness(_missing(), DOCS), ([], []))

    def test_error_means_nothing_added(self):
        self.assertEqual(handle_completeness(None, DOCS), ([], []))

    def test_verified_fact_is_added_and_failed_fact_dropped(self):
        added, dropped = handle_completeness(_missing(
            ("We use named admin accounts.", ACCESS, "5.1", QUOTE_ADMIN),
            ("We keep backups for 60 days.", BACKUP, "4.1", "retained for 60 days")), DOCS)
        self.assertEqual([a.fact for a in added], ["We use named admin accounts."])
        self.assertTrue(added[0].citation.found and added[0].citation.in_location)
        self.assertEqual(len(dropped), 1)
        self.assertEqual(dropped[0]["fact"], "We keep backups for 60 days.")
        self.assertFalse(dropped[0]["citation"]["found"])

    def test_wrong_document_is_corrected(self):
        added, _ = handle_completeness(_missing(("We use named admin accounts.", BACKUP, "5.1", QUOTE_ADMIN)), DOCS)
        self.assertEqual(added[0].citation.document, ACCESS)
        self.assertTrue(added[0].citation.citation_corrected)

    def _added_output(self, step2_sources):
        c = handle_completeness(_missing(("We use named admin accounts.", ACCESS, "5.1", QUOTE_ADMIN)), DOCS)[0][0]
        out = _out(c.fact, step2_sources)
        out.added_by, out.seed_citation, out.question_part = "completeness_check", c.citation, c.question_part
        return out

    def test_added_claim_keeps_its_citation_without_duplicates(self):
        out = self._added_output(_sources([_cite(ACCESS, "5.1", "separate named admin accounts")]))
        claim, strength, _ = check_claim(3, out, DOCS)
        self.assertEqual(len(claim["supporting"]), 1)       # same location: counted once
        self.assertEqual(strength, "medium")
        self.assertEqual(claim["added_by"], "completeness_check")
        self.assertEqual(claim["question_part"], "part")

    def test_added_claim_can_get_a_second_source_or_a_contradiction(self):
        two = self._added_output(_sources([_cite(BACKUP, "4.1", QUOTE_POLICY)]))
        self.assertEqual(check_claim(1, two, DOCS)[1], "strong")
        contra = self._added_output(_sources([], [_cite(BACKUP, "4.1", QUOTE_POLICY)]))
        self.assertEqual(check_claim(1, contra, DOCS)[1], "weak")

    def test_assemble_appends_sentence_and_gap_line(self):
        draft = AnswerDraft(understanding="u", no_source_found=False, answer="No standing access.",
                            claims=[{"text": "c0"}], gaps=[])
        outs = [_out("c0", _sources([_cite(BACKUP, "4.1", QUOTE_POLICY), _cite(PAST, "Q14", QUOTE_PAST)])),
                self._added_output(_sources())]
        record = {"called": True, "usage": {"input_tokens": 1000, "output_tokens": 50},
                  "error": None, "added": [], "dropped": []}
        r = assemble("12", "q?", draft, {"input_tokens": 10}, None, outs, DOCS, completeness=record)
        self.assertEqual(r.answer, "No standing access. We use named admin accounts.")
        self.assertIn(f"Added by the completeness check: We use named admin accounts. ({ACCESS} §5.1)", r.gaps)
        self.assertEqual(r.strength, "medium")              # the added single-source claim is the weakest
        self.assertEqual(r.calls, 4)                        # answer + 2 source calls + completeness
        self.assertEqual(r.usage["input_tokens"], 10 + 200 + 1000)
        self.assertEqual(r.step_usage["completeness"]["output_tokens"], 50)
        self.assertEqual(r.claims[1]["added_by"], "completeness_check")
        self.assertNotIn("added_by", r.claims[0])

    def test_completeness_error_keeps_answer_and_reports_it(self):
        draft = AnswerDraft(understanding="u", no_source_found=False, answer="A.", claims=[{"text": "c0"}], gaps=[])
        outs = [_out("c0", _sources([_cite(BACKUP, "4.1", QUOTE_POLICY)]))]
        r = assemble("7", "q?", draft, {}, None, outs, DOCS,
                     completeness={"called": True, "usage": {}, "error": "API error 500: x", "added": [], "dropped": []})
        self.assertEqual(r.answer, "A.")
        self.assertEqual(r.strength, "medium")
        self.assertTrue(any("completeness check failed" in g for g in r.gaps))

    def test_v2_without_completeness_is_unchanged(self):
        draft = AnswerDraft(understanding="u", no_source_found=False, answer="A.", claims=[{"text": "c0"}], gaps=[])
        r = assemble("7", "q?", draft, {}, None, [_out("c0", _sources([_cite(BACKUP, "4.1", QUOTE_POLICY)]))], DOCS)
        self.assertIsNone(r.completeness)
        self.assertNotIn("completeness", r.step_usage)
        self.assertEqual(r.calls, 2)


class TestRetrievalRecall(unittest.TestCase):
    def test_parse_expected_sources(self):
        self.assertEqual(parse_expected_sources(
            "01-information-security-policy; sections 3.1, 3.2\n2025-brightwater-security-questionnaire; Q8, Q17"),
            [("01-information-security-policy", "3.1"), ("01-information-security-policy", "3.2"),
             ("2025-brightwater-security-questionnaire", "Q8"), ("2025-brightwater-security-questionnaire", "Q17")])
        self.assertEqual(parse_expected_sources("no source"), [])

    def test_recall_over_all_claims_and_subsections(self):
        result = {"claims": [
            {"retrieved": [{"document": BACKUP, "location": "4.1"}]},
            {"retrieved": [{"document": PAST, "location": "Q14"}, {"document": BACKUP, "location": "6.2"}]}],
            "claims_discarded": []}
        expected = [("04-backup-and-disaster-recovery-policy", "4.1"),
                    ("2025-brightwater-security-questionnaire", "Q14"),
                    ("04-backup-and-disaster-recovery-policy", "6"),     # parent of 6.2
                    ("04-backup-and-disaster-recovery-policy", "4.2"),
                    ("2025-brightwater-security-questionnaire", "Q1")]   # not Q14's prefix
        r = retrieval_recall(expected, result)
        self.assertEqual(r["total"], 5)
        self.assertEqual(len(r["found"]), 3)
        self.assertEqual(r["missing"], ["04-backup-and-disaster-recovery-policy; 4.2",
                                        "2025-brightwater-security-questionnaire; Q1"])


if __name__ == "__main__":
    unittest.main()
