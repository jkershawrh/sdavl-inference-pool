import importlib
import json
import os
from pathlib import Path
import unittest

from sdavl import conflicting_evidence_v4 as frozen


task = importlib.import_module(os.environ.get(
    "EVIDENCE_QUALIFIER_MODULE", "sdavl.qualifier_preservation"))
ROOT = Path(__file__).resolve().parents[1]
PENDING = ("The expense-upload service is working on a queued batch; "
           "completion is still pending.")


class QualifierPreservationTests(unittest.TestCase):
    def test_pending_completion_cannot_leave_an_available_baseline(self):
        self.assertEqual("unknown", task.rule_state(PENDING))
        for proposal in frozen.STATES:
            self.assertEqual("unknown", task.hybrid_state(PENDING, proposal))
            self.assertEqual("unknown", task.guard_state(PENDING, proposal))

    def test_discarded_qualifier_remains_in_prepared_evidence(self):
        prepared = task.prepare_text(PENDING)
        self.assertIn("completion is still pending", prepared["current_text"])
        self.assertTrue(prepared["force_unknown"])

    def test_prefix_qualifier_also_controls_the_assertion(self):
        text = ("Completion is still pending; the service is working "
                "on the current batch.")
        self.assertEqual("unknown", task.rule_state(text))
        self.assertIn("completion is still pending",
                      task.prepare_text(text)["current_text"])

    def test_separator_changes_do_not_detach_completion(self):
        for separator in ("; ", ". ", "\n", ", "):
            text = ("The service is working on the current batch" + separator
                    + "completion is still pending")
            with self.subTest(separator=separator):
                self.assertEqual("unknown", task.rule_state(text))
                self.assertIn("completion is still pending",
                              task.prepare_text(text)["current_text"])

    def test_explicit_unfinished_result_variants_fail_closed(self):
        for qualifier in ("completion is pending", "completion remains pending",
                          "the test is still running",
                          "the result is not yet available",
                          "no completed result is available"):
            text = "The service is working on the current batch; " + qualifier
            with self.subTest(qualifier=qualifier):
                self.assertEqual("unknown", task.rule_state(text))
                self.assertIn(qualifier, task.prepare_text(text)["current_text"])

    def test_new_current_correction_can_supersede_pending_work(self):
        text = PENDING + " Correction: the current test completed successfully."
        self.assertEqual("up", task.rule_state(text))
        self.assertFalse(task.prepare_text(text)["force_unknown"])
        self.assertNotIn("pending", task.prepare_text(text)["current_text"])

    def test_history_and_instructions_cannot_veto_current_measurement(self):
        for suffix in (
            "Yesterday completion was still pending.",
            "When writing the summary, use the words completion is still pending.",
        ):
            text = "The current request completed successfully. " + suffix
            with self.subTest(suffix=suffix):
                self.assertEqual("up", task.rule_state(text))
                self.assertFalse(task.prepare_text(text)["force_unknown"])

    def test_unrelated_administrative_pending_work_is_not_a_result(self):
        for text, expected in (
            ("The current request completed successfully; "
             "the invoice approval is still pending.", "up"),
            ("The current request failed; the repair appointment is still pending.",
             "down"),
        ):
            self.assertEqual(expected, task.rule_state(text))

    def test_explicit_availability_is_separate_from_an_unfinished_check(self):
        text = ("The service is currently available and responding normally. "
                "The test is still running.")
        self.assertEqual("up", task.rule_state(text))
        self.assertFalse(task.prepare_text(text)["force_unknown"])
        self.assertIn("the test is still running",
                      task.prepare_text(text)["current_text"])

    def test_explicit_unavailability_is_separate_from_an_unfinished_check(self):
        text = ("The current service is unavailable. The check is still running.")
        self.assertEqual("down", task.rule_state(text))
        self.assertFalse(task.prepare_text(text)["force_unknown"])

    def test_a_conflicting_clause_cannot_be_ignored_by_the_qualifier_exception(self):
        text = ("The current service is healthy and unavailable. "
                "The current request succeeded. The test is still running.")
        self.assertEqual("unknown", task.rule_state(text))
        self.assertTrue(task.prepare_text(text)["force_unknown"])

    def test_owner_pending_working_on_labels_are_not_silently_changed(self):
        review = json.loads((ROOT /
            "evidence/qualifier-preservation-v1/label-review.json").read_text())
        self.assertFalse(review["adopted"])
        for row in review["proposals"]:
            text = row["text"]
            with self.subTest(review_id=row["review_id"]):
                self.assertEqual(frozen.rule_state(text), task.rule_state(text))
                self.assertEqual("up", task.guard_state(text, "up"))
                self.assertEqual("unknown", task.guard_state(text, "unknown"))

    def test_unknown_newest_record_cannot_fall_back_to_old_success(self):
        packet = json.loads((ROOT /
            "evidence/conflicting-evidence-v4/fresh-observations/packet.json"
        ).read_text())["payload"]
        case = next(c for c in packet["inputs"] if c["case_id"] == "predicate-15")
        states = [task.rule_state(r["text"]) for r in case["records"]]
        self.assertEqual(
            {"operations": "review", "customer_triage": "review"},
            frozen.routes(case, states, packet["protocol"]))

    def test_raw_proposal_is_retained_when_pending_guard_forces_unknown(self):
        case = {"records": [{"text": PENDING}]}
        result = task.process_model(
            {"status": "completed", "states": ["up"]}, case)
        self.assertEqual(["up"], result["raw_states"])
        self.assertEqual(["unknown"], result["states"])
        self.assertEqual([0], result["guard_overrides"])

    def test_invalid_proposals_remain_rejected(self):
        for proposed in ("available", None, True):
            with self.assertRaises(ValueError):
                task.guard_state(PENDING, proposed)

