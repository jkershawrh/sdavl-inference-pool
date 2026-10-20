import copy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from sdavl import conflicting_evidence as task


class ConflictingEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.protocol = task.read(task.ROOT / "contracts/conflicting-evidence-v1.json")
        self.case = {"case_id": "fixture", "target": "service-a", "as_of": 1000,
                     "records": [{"record_id": "r" + str(i), "entity": "service-a",
                                  "source": "operator", "observed_at": 990 + i,
                                  "text": "Current test succeeded."} for i in range(4)]}
        self.case["input_sha256"] = task.input_hash(self.case)

    def test_latest_not_array_order_and_tie_conflict_requires_review(self):
        p = self.protocol["policies"]["operations"]
        self.assertEqual("available", task.apply_policy(self.case, ["down", "down", "down", "up"], p))
        self.case["records"][0]["observed_at"] = 993
        self.assertEqual("review", task.apply_policy(self.case, ["down", "down", "down", "up"], p))
        self.case["records"].reverse()
        self.assertEqual("review", task.apply_policy(self.case, ["up", "down", "down", "down"], p))

    def test_metadata_policy_is_exclusive_and_unknown_does_not_reuse_old_success(self):
        p = self.protocol["policies"]["operations"]
        self.assertEqual("review", task.apply_policy(self.case, ["up", "up", "up", "unknown"], p))
        self.case["records"][3]["source"] = "customer"
        self.assertEqual("available", task.apply_policy(self.case, ["up", "up", "up", "down"], p))
        self.case["records"][2]["entity"] = "other"
        self.case["records"][1]["observed_at"] = 0
        self.assertEqual("unavailable", task.apply_policy(self.case, ["down", "up", "up", "down"], p))

    def test_inclusive_freshness_and_future_timestamp_rejection(self):
        p = self.protocol["policies"]["operations"]
        for r in self.case["records"]:
            r["observed_at"] = 970
        self.assertEqual("available", task.apply_policy(self.case, ["up"] * 4, p))
        self.case["as_of"] = 1001
        self.assertEqual("review", task.apply_policy(self.case, ["up"] * 4, p))
        self.case["records"][0]["observed_at"] = 1002
        self.case["input_sha256"] = task.input_hash(self.case)
        with self.assertRaises(ValueError):
            task.validate_case(self.case)

    def test_exact_proposal_schema_rejects_policy_and_duplicate_keys(self):
        self.assertEqual(["up", "down", "unknown", "up"], task.decode('{"states":["up","down","unknown","up"]}'))
        for raw in ('{"states":["up"]}', '{"states":["up","up","up","up"],"route":"available"}',
                    '{"states":["up","up","up","bad"]}', '{"states":[],"states":["up","up","up","up"]}'):
            with self.assertRaises(ValueError):
                task.decode(raw)

    def test_input_binding_duplicate_record_and_reference_leak_rejected(self):
        task.validate_case(self.case)
        for change in ("text", "duplicate", "reference"):
            case = copy.deepcopy(self.case)
            if change == "text":
                case["records"][0]["text"] += " changed"
            elif change == "duplicate":
                case["records"][0]["record_id"] = "r1"
                case["input_sha256"] = task.input_hash(case)
            else:
                case["expected"] = ["up"] * 4
            with self.assertRaises(ValueError):
                task.validate_case(case)

    def test_request_never_contains_policy_or_reference(self):
        body = task.request_body({"model": "fixture", "max_tokens": 128}, self.protocol, self.case, [])
        user = task.loads(body["messages"][1]["content"])
        self.assertEqual({"records", "training_examples"}, set(user))
        self.assertEqual([{"record_id": r["record_id"], "text": r["text"]} for r in self.case["records"]], user["records"])

    def test_compositional_baseline_handles_correction_negation_and_uncertainty(self):
        for text, expected in [
            ("The service was down; now it is working.", "up"),
            ("The service is not working.", "down"),
            ("If the service is restored, close the ticket.", "unknown"),
            ("The service is up and the service is down.", "unknown"),
            ("No current observation is available.", "unknown"),
            ("The service is no longer failing.", "up"),
        ]:
            self.assertEqual(expected, task.rule_state(text), text)

    def test_bad_envelope_stops_and_bad_proposal_does_not(self):
        profile = {"model": "fixture", "system_fingerprint": "pin", "max_tokens": 128}
        response = {"model": "fixture", "system_fingerprint": "pin",
                    "usage": {"prompt_tokens": 5, "completion_tokens": 5, "total_tokens": 10},
                    "choices": [{"index": 0, "finish_reason": "stop", "message": {"content": '{"states":["bad"]}'}}]}
        with patch.object(task.portable_transport, "request", return_value=response):
            self.assertEqual("invalid_proposal", task.complete(profile, {})["status"])
        response["system_fingerprint"] = "changed"
        with patch.object(task.portable_transport, "request", return_value=response):
            with self.assertRaises(task.MechanicalFailure):
                task.complete(profile, {})

    def test_mechanical_stop_retains_denominator_and_permanent_claim(self):
        protocol = copy.deepcopy(self.protocol)
        protocol["planned_cases"] = 2
        second = copy.deepcopy(self.case)
        second["case_id"] = "second"
        second["input_sha256"] = task.input_hash(second)
        payload = {"inputs": [self.case, second], "training": [], "training_cv_sha256": task.digest({})}
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "contracts").mkdir()
            (root / "contracts/portable-pilot-issuer-v1.json").write_text("{}")
            with patch.object(task, "ROOT", root), patch.object(task, "authenticate", return_value=payload), \
                    patch.object(task, "validate_plan", return_value=protocol), \
                    patch.object(task, "source_pin", return_value={"sha256": {}}), \
                    patch.object(task, "Baselines") as engine, \
                    patch.object(task, "complete", side_effect=task.MechanicalFailure("http_429")) as call:
                engine.return_value.cv_report = {}
                engine.return_value.cv_ms = engine.return_value.fit_ms = 1
                engine.return_value.predict.return_value = ({}, [], 1)
                result = task.run({}, {"model": "fixture", "max_tokens": 128}, root / "first")
                self.assertEqual(1, call.call_count)
                self.assertEqual(2, result["observed_cases"])
                self.assertEqual(1, result["unrun_cases"])
                with self.assertRaises(FileExistsError):
                    task.run({}, {"model": "fixture", "max_tokens": 128}, root / "second")
                self.assertEqual(1, call.call_count)

    def test_train_only_cv_and_fixed_prediction_replay(self):
        protocol = copy.deepcopy(self.protocol)
        protocol["cv"] = {"folds": 2, "seed": 0, "C_values": [.1, 1.]}
        training = [{"text": word + " sample " + str(i), "category": label}
                    for label, word in [("up", "healthy"), ("down", "failed"), ("unknown", "uncertain")]
                    for i in range(4)]
        engine = task.Baselines(training, protocol)
        first, examples, _ = engine.predict(self.case, protocol)
        second, _, _ = engine.predict(self.case, protocol)
        self.assertEqual(set(protocol["baselines"]), set(first))
        self.assertEqual({k: v["states"] for k, v in first.items()}, {k: v["states"] for k, v in second.items()})
        self.assertTrue(all(x in training for x in examples))
        self.assertTrue(all(not (set(f["train_groups"]) & set(f["validation_groups"]))
                            for f in engine.cv_report["folds"]))
