"""Reproduce every fixed-method result without another inference call."""
from pathlib import Path
import argparse
from sdavl import conflicting_evidence_v2 as task

B = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument("phase", choices=("development", "fresh"))
args = parser.parse_args()
O = B / (args.phase + "-observations")
p = task.read(O / "packet.json")["payload"]
engine = task.Baselines(p["training"], p["protocol"])
assert task.digest(engine.cv_report) == p["training_cv_sha256"]
assert task.source_pin()["sha256"] == p["consumer_source"]["sha256"]
count = 0
for case in p["inputs"]:
    observed = task.read(O / (case["case_id"] + ".json"))
    predicted, examples, _ = engine.predict(case, p["protocol"])
    assert examples == observed["retrieved_training_examples"]
    request = task.read(O / (case["case_id"] + "-request.json"))
    assert task.request_body(p["profile"], p["protocol"], case, examples) == request["request_body"]
    if observed["model"]["status"] == "completed":
        raw = dict(observed["model"], states=observed["model"]["raw_states"])
        reproduced = task.process_model(raw, case)
        for field in ("raw_states", "preparation", "states", "guard_overrides"):
            assert reproduced[field] == observed["model"][field]
    for name, prediction in predicted.items():
        assert prediction["states"] == observed["baselines"][name]["states"]
        assert prediction["routes"] == observed["baselines"][name]["routes"]
        count += 1
task.write_new(B / (args.phase + "-baseline-replay.json"), {
    "baseline_bundle_results": count, "record_predictions": count * 4,
    "retrieval_sets": len(p["inputs"]), "training_cv_exact": True,
    "all_exact": True, "prepared_prompts_and_guard_exact":True, "inference_calls": 0})
print({"baseline_bundle_results": count, "all_exact": True, "prepared_prompts_and_guard_exact":True, "inference_calls": 0})
