"""Offline tests (no API calls) for the quote check and the strength formula.

Run from the repository root, with the repo's .venv active:
    python -m unittest discover -s 06-final-project/tests -v
"""

import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from pydantic import ValidationError  # noqa: E402

from consistency import past_questionnaire_warnings  # noqa: E402
from schemas import build_answer_model  # noqa: E402
from sources import SourceDoc, load_sources  # noqa: E402
from strength import answer_strength, claim_strength  # noqa: E402
from verify import check_citation  # noqa: E402

BACKUP = "04-backup-and-disaster-recovery-policy.md"
ENCRYPTION = "03-encryption-and-data-protection-policy.md"
PAST = "2025-brightwater-security-questionnaire.xlsx"


class TestSources(unittest.TestCase):
    def setUp(self):
        self.docs = {d.name: d for d in load_sources()}

    def test_all_sources_loaded_with_dates(self):
        self.assertEqual(len(self.docs), 7)
        self.assertEqual(self.docs[BACKUP].date, date(2026, 3, 16))
        self.assertEqual(self.docs[PAST].date, date(2025, 11, 18))
        self.assertEqual(self.docs[PAST].kind, "questionnaire")


class TestVerify(unittest.TestCase):
    def setUp(self):
        self.docs = {d.name: d for d in load_sources()}

    def check(self, doc, loc, quote):
        return check_citation(doc, loc, quote, self.docs)

    def test_exact_quote_in_right_section(self):
        c = self.check(BACKUP, "4.1", "All backups of Tier-1 systems are retained for 35 days")
        self.assertTrue(c.found and c.in_location, c.problem)

    def test_section_prefix_and_parent_section(self):
        c = self.check(BACKUP, "Section 4", "retained for 35 days")
        self.assertTrue(c.found and c.in_location, c.problem)

    def test_whitespace_and_markdown_ignored(self):
        c = self.check(BACKUP, "6.1", "Recovery Point Objective (RPO):   6 hours")
        self.assertTrue(c.found and c.in_location, c.problem)

    def test_changed_word_fails(self):
        c = self.check(BACKUP, "4.1", "All backups of Tier-1 systems are retained for 30 days")
        self.assertFalse(c.found)

    def test_case_matters(self):
        c = self.check(BACKUP, "4.1", "all backups of tier-1 systems are retained for 35 days")
        self.assertFalse(c.found)

    def test_quote_in_document_but_wrong_section(self):
        c = self.check(BACKUP, "2.1", "retained for 35 days")
        self.assertTrue(c.found)
        self.assertFalse(c.in_location)

    def test_questionnaire_row(self):
        c = self.check(PAST, "Q14", "Backups of production systems are retained for 14 days")
        self.assertTrue(c.found and c.in_location, c.problem)

    def test_header_effective_date(self):
        c = self.check(BACKUP, "header", "Effective date | 2026-03-16")
        self.assertTrue(c.found and c.in_location, c.problem)

    def test_unknown_document(self):
        self.assertFalse(self.check("made-up-policy.md", "1", "anything").found)

    # Final punctuation rule (v1.4)
    def test_exact_quote_is_not_marked_trimmed(self):
        c = self.check(BACKUP, "4.1", "retained for 35 days")
        self.assertTrue(c.found and c.in_location)
        self.assertFalse(c.punctuation_trimmed)

    def test_final_full_stop_where_source_has_comma_passes(self):
        # Source (past Q21): "... in the admin console, and delete individual transcripts ..."
        c = self.check(PAST, "Q21",
                       "You can set a retention period anywhere between 30 and 365 days in the admin console.")
        self.assertTrue(c.found and c.in_location, c.problem)
        self.assertTrue(c.punctuation_trimmed)

    def test_final_comma_semicolon_colon_pass(self):
        # Source: "... retained for 35 days, and are then deleted automatically."
        for mark in ",;:":
            c = self.check(BACKUP, "4.1", f"and are then deleted automatically{mark}")
            self.assertTrue(c.found and c.in_location, f"{mark!r}: {c.problem}")
            self.assertTrue(c.punctuation_trimmed, mark)

    def test_only_one_final_mark_is_ignored(self):
        c = self.check(PAST, "Q21", "anywhere between 30 and 365 days in the admin console.,")
        self.assertFalse(c.found)

    def test_other_final_marks_are_not_ignored(self):
        for mark in "!?)":
            self.assertFalse(self.check(BACKUP, "4.1", f"retained for 35 days{mark}").found, mark)

    def test_punctuation_in_the_middle_must_still_match(self):
        # Source: "All backups of Tier-1 systems are retained for 35 days, and are then deleted automatically."
        self.assertTrue(self.check(BACKUP, "4.1", "retained for 35 days, and are then deleted").found)
        self.assertFalse(self.check(BACKUP, "4.1", "retained for 35 days and are then deleted").found)
        self.assertFalse(self.check(BACKUP, "4.1", "retained for 35 days; and are then deleted.").found)

    def test_quote_of_only_punctuation_fails(self):
        self.assertFalse(self.check(BACKUP, "4.1", ".").found)

    def test_trimmed_quote_still_needs_right_section(self):
        c = self.check(BACKUP, "2.1", "retained for 35 days.")
        self.assertTrue(c.found)
        self.assertFalse(c.in_location)

    # --- v1.5: wrong-document citations are corrected when the quote is unique ---

    def test_wrong_document_is_corrected(self):
        quote = "All backups of Tier-1 systems are retained for 35 days"
        c = self.check(ENCRYPTION, "4.1", quote)
        self.assertTrue(c.found and c.in_location, c.problem)
        self.assertTrue(c.citation_corrected)
        self.assertEqual((c.document, c.location), (BACKUP, "4.1"))
        self.assertEqual((c.original_document, c.original_location), (ENCRYPTION, "4.1"))

    def test_corrected_location_is_the_deepest_section(self):
        c = self.check(ENCRYPTION, "4", "Recovery Point Objective (RPO): 6 hours")
        self.assertTrue(c.citation_corrected)
        self.assertEqual((c.document, c.location), (BACKUP, "6.1"))

    def test_correction_also_ignores_final_mark(self):
        c = self.check(ENCRYPTION, "4.1", "retained for 35 days, and are then deleted automatically;")
        self.assertTrue(c.found and c.citation_corrected)
        self.assertEqual(c.document, BACKUP)

    def test_quote_not_found_anywhere_fails(self):
        c = self.check(ENCRYPTION, "4.1", "All backups of Tier-1 systems are retained for 30 days")
        self.assertFalse(c.found)
        self.assertFalse(c.citation_corrected)
        self.assertEqual(c.document, ENCRYPTION)
        self.assertIn("not found", c.problem)

    def test_quote_found_in_several_documents_fails(self):
        c = self.check(PAST, "q1", "FICTIONAL COMPANY. Created for a learning project.")
        self.assertFalse(c.found)
        self.assertFalse(c.citation_corrected)

    def test_correct_document_is_not_marked_corrected(self):
        c = self.check(BACKUP, "4.1", "All backups of Tier-1 systems are retained for 35 days")
        self.assertFalse(c.citation_corrected)
        self.assertIsNone(c.original_document)

    def test_right_document_wrong_section_is_not_corrected(self):
        c = self.check(BACKUP, "2.1", "retained for 35 days")
        self.assertFalse(c.citation_corrected)
        self.assertFalse(c.in_location)


class TestStrength(unittest.TestCase):
    def setUp(self):
        self.docs = {d.name: d for d in load_sources()}

    def cite(self, doc, loc, quote):
        return check_citation(doc, loc, quote, self.docs)

    def strength(self, sup, con=()):
        return claim_strength(list(sup), list(con), self.docs)[0]

    def test_two_sources_no_contradiction_is_strong(self):
        sup = [self.cite(ENCRYPTION, "2.1", "encrypted at rest using AES-256"),
               self.cite(PAST, "Q17", "encrypted at rest using AES-256")]
        self.assertEqual(self.strength(sup), "strong")

    def test_two_quotes_same_document_count_once(self):
        sup = [self.cite(BACKUP, "4.1", "retained for 35 days"),
               self.cite(BACKUP, "4.1", "deleted automatically")]
        self.assertEqual(self.strength(sup), "medium")

    def test_single_policy_source_is_medium(self):
        sup = [self.cite(BACKUP, "4.1", "retained for 35 days")]
        self.assertEqual(self.strength(sup), "medium")

    def test_policy_contradicted_by_older_questionnaire_is_medium(self):
        sup = [self.cite(BACKUP, "4.1", "retained for 35 days")]
        con = [self.cite(PAST, "Q14", "retained for 14 days")]
        self.assertEqual(self.strength(sup, con), "medium")

    def test_any_contradiction_caps_at_medium(self):
        # Decision C: 2 sources + older contradicting questionnaire -> medium, not strong.
        sup = [self.cite(BACKUP, "4.1", "retained for 35 days"),
               self.cite(ENCRYPTION, "5.1", "Data in backups expires within the backup retention period")]
        con = [self.cite(PAST, "Q14", "retained for 14 days")]
        self.assertEqual(self.strength(sup, con), "medium")

    def test_questionnaire_contradicted_by_policy_is_weak(self):
        sup = [self.cite(PAST, "Q14", "retained for 14 days")]
        con = [self.cite(BACKUP, "4.1", "retained for 35 days")]
        self.assertEqual(self.strength(sup, con), "weak")

    def test_policy_contradicted_by_policy_is_weak(self):
        sup = [self.cite(BACKUP, "4.1", "retained for 35 days")]
        con = [self.cite(ENCRYPTION, "4.1", "retained for 90 days")]
        self.assertEqual(self.strength(sup, con), "weak")

    def test_policy_contradicted_by_newer_questionnaire_is_weak(self):
        docs = dict(self.docs)
        old = docs[PAST]
        docs[PAST] = SourceDoc(old.name, old.kind, date(2027, 1, 1), old.text, old.locations)
        sup = [self.cite(BACKUP, "4.1", "retained for 35 days")]
        con = [self.cite(PAST, "Q14", "retained for 14 days")]
        self.assertEqual(claim_strength(sup, con, docs)[0], "weak")

    def test_single_questionnaire_source_is_medium(self):
        sup = [self.cite(PAST, "Q10", "revoked within 4 hours")]
        self.assertEqual(self.strength(sup), "medium")

    def test_unverified_quote_does_not_count(self):
        sup = [self.cite(BACKUP, "4.1", "retained for 35 days"),
               self.cite(ENCRYPTION, "2.1", "this sentence is not in the policy")]
        self.assertEqual(self.strength(sup), "medium")  # one verified source, not two
        self.assertEqual(self.strength([sup[1]]), "none")

    def test_unverified_contradiction_is_ignored(self):
        sup = [self.cite(BACKUP, "4.1", "retained for 35 days"),
               self.cite(ENCRYPTION, "5.1", "backup retention period")]
        con = [self.cite(PAST, "Q14", "retained for 7 days")]  # not in the source
        self.assertEqual(self.strength(sup, con), "strong")

    def test_answer_strength(self):
        self.assertEqual(answer_strength(["strong", "medium"]), "medium")
        self.assertEqual(answer_strength(["strong", "weak", "medium"]), "weak")
        self.assertEqual(answer_strength(["strong", "none"]), "weak")
        self.assertEqual(answer_strength(["none", "none"]), "none")
        self.assertEqual(answer_strength([]), "none")


def _claim(check, supporting=None):
    return {
        "text": "Engineers do not have standing access to production.",
        "past_questionnaire_check": check,
        "supporting": supporting if supporting is not None else [],
        "contradicting": [],
    }


class TestSchema(unittest.TestCase):
    def setUp(self):
        self.docs = {d.name: d for d in load_sources()}
        self.Model = build_answer_model(list(self.docs))
        self.claim_schema = self.Model.model_json_schema()["$defs"]["Claim"]

    def test_check_is_required_and_comes_before_citations(self):
        props = list(self.claim_schema["properties"])
        self.assertIn("past_questionnaire_check", self.claim_schema["required"])
        self.assertLess(props.index("past_questionnaire_check"), props.index("supporting"))
        self.assertLess(props.index("past_questionnaire_check"), props.index("contradicting"))

    def test_check_fields(self):
        check = self.Model.model_json_schema()["$defs"]["PastQuestionnaireCheck"]
        self.assertEqual(set(check["required"]), {"related_question", "relation", "note"})
        self.assertNotIn("same_fact", check["properties"])

    def test_relation_has_exactly_three_values_or_null(self):
        claim = _claim({"related_question": "Q11", "relation": "same", "note": ""})
        for value in ("same", "different", "not_mentioned", None):
            claim["past_questionnaire_check"]["relation"] = value
            self.Model.model_validate(self.payload(claim))
        claim["past_questionnaire_check"]["relation"] = "similar"
        with self.assertRaises(ValidationError):
            self.Model.model_validate(self.payload(claim))

    def test_terminology_field_removed(self):
        self.assertNotIn("matches_question_terminology", self.claim_schema["properties"])

    def payload(self, claim):
        return {"understanding": "u", "no_source_found": False, "answer": "a",
                "claims": [claim], "gaps": []}

    def test_valid_answer_parses(self):
        claim = _claim({"related_question": "Q11", "relation": "same", "note": "Same fact."},
                       [{"document": PAST, "location": "Q11", "quote": "No."}])
        parsed = self.Model.model_validate(self.payload(claim))
        self.assertEqual(parsed.claims[0].past_questionnaire_check.related_question, "Q11")

    def test_null_related_question_allowed(self):
        claim = _claim({"related_question": None, "relation": None, "note": "No related question."})
        self.Model.model_validate(self.payload(claim))

    def test_missing_check_is_rejected(self):
        claim = _claim(None)
        del claim["past_questionnaire_check"]
        with self.assertRaises(ValidationError):
            self.Model.model_validate(self.payload(claim))


class TestPastQuestionnaireConsistency(unittest.TestCase):
    def setUp(self):
        self.docs = {d.name: d for d in load_sources()}

    def cite(self, doc, loc, quote):
        return check_citation(doc, loc, quote, self.docs).to_dict()

    def warn(self, related, relation, supporting=(), contradicting=()):
        check = {"related_question": related, "relation": relation, "note": ""}
        return past_questionnaire_warnings(1, check, list(supporting), list(contradicting), self.docs)

    def policy(self):
        return self.cite("02-access-control-policy.md", "4.2", "Engineers do not have standing access")

    # relation "same"
    def test_same_without_past_citation_warns(self):
        w = self.warn("Q11", "same", [self.policy()])
        self.assertEqual(len(w), 1)
        self.assertIn("Q11", w[0])
        self.assertIn("supporting", w[0])

    def test_same_with_that_past_citation_ok(self):
        sup = [self.policy(), self.cite(PAST, "Q11", "Production access is granted just-in-time")]
        self.assertEqual(self.warn("Q11", "same", sup), [])

    def test_same_with_a_different_past_question_warns(self):
        sup = [self.policy(), self.cite(PAST, "Q8", "Only personnel in the Support Tier 2 and SRE roles")]
        self.assertEqual(len(self.warn("Q11", "same", sup)), 1)

    def test_same_cited_only_as_contradicting_warns(self):
        con = [self.cite(PAST, "Q11", "Production access is granted just-in-time")]
        self.assertEqual(len(self.warn("Q11", "same", [self.policy()], con)), 1)

    # relation "different"
    def test_different_without_contradicting_citation_warns(self):
        sup = [self.cite(BACKUP, "4.1", "retained for 35 days")]
        w = self.warn("Q14", "different", sup)
        self.assertEqual(len(w), 1)
        self.assertIn("contradicting", w[0])

    def test_different_with_that_contradicting_citation_ok(self):
        sup = [self.cite(BACKUP, "4.1", "retained for 35 days")]
        con = [self.cite(PAST, "Q14", "retained for 14 days")]
        self.assertEqual(self.warn("Q14", "different", sup, con), [])

    def test_different_cited_as_supporting_warns(self):
        sup = [self.cite(PAST, "Q14", "retained for 14 days")]
        self.assertEqual(len(self.warn("Q14", "different", sup)), 1)

    # no warning cases
    def test_not_mentioned_ok(self):
        self.assertEqual(self.warn("Q13", "not_mentioned", [self.policy()]), [])

    def test_no_related_question_ok(self):
        self.assertEqual(self.warn(None, None, [self.policy()]), [])

    def test_location_spelling_is_normalised(self):
        sup = [self.policy(), self.cite(PAST, "q11", "Production access is granted just-in-time")]
        self.assertEqual(self.warn("Q11", "same", sup), [])


if __name__ == "__main__":
    unittest.main()
