"""Reproduce every fixed-method result without another inference call."""
from pathlib import Path
from sdavl import conflicting_evidence as task

B = Path(__file__).resolve().parent
p = task.read(B / "observations/packet.json")["payload"]
engine = task.Baselines(p["training"], p["protocol"])
assert task.digest(engine.cv_report) == p["training_cv_sha256"]
assert task.source_pin()["sha256"] == p["consumer_source"]["sha256"]
count = 0
for case in p["inputs"]:
    observed = task.read(B / "observations" / (case["case_id"] + ".json"))
    predicted, examples, _ = engine.predict(case, p["protocol"])
    assert examples == observed["retrieved_training_examples"]
    for name, prediction in predicted.items():
        assert prediction["states"] == observed["baselines"][name]["states"]
        assert prediction["routes"] == observed["baselines"][name]["routes"]
        count += 1
task.write_new(B / "baseline-replay.json", {
    "baseline_bundle_results": count, "record_predictions": count * 4,
    "retrieval_sets": len(p["inputs"]), "training_cv_exact": True,
    "all_exact": True, "inference_calls": 0})
print({"baseline_bundle_results": count, "all_exact": True, "inference_calls": 0})
