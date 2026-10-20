"""Recompute deterministic baselines and retrieval; never calls inference."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from sdavl.policy_routing import Baselines, apply_policy, digest, read, source_pin

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args()
observations = ROOT / "evidence/policy-routing-v1/observations"
packet = read(observations / "packet.json")
payload = packet["payload"]
summary = read(observations / "summary.json")
assert source_pin()["sha256"] == payload["consumer_source"]["sha256"]
assert summary["observed_cases"] == len(payload["inputs"]) == 120
engine = Baselines(payload["training"])
matches = retrieval = 0
for case in payload["inputs"]:
    row = read(observations / (case["case_id"] + ".json"))
    predictions, examples = engine.predict(case["text"])
    assert examples == row["retrieved_training_examples"], case["case_id"]
    retrieval += 1
    for name, prediction in predictions.items():
        rules = payload["protocol"]["policies"][case["policy_version"]]["rules"]
        decision = apply_policy(prediction["queue"], case["facts"], rules)
        assert prediction["queue"] == row["baselines"][name]["intent"], (case["case_id"], name)
        assert decision == row["baselines"][name]["answer"], (case["case_id"], name)
        matches += 1
assert matches == 360 and retrieval == 120
result = {
    "schema_version": "policy-routing-baseline-replay/v1",
    "recorded_at": datetime.now(timezone.utc).isoformat(),
    "source_pin": payload["consumer_source"],
    "packet_sha256": digest(packet),
    "observations_summary_sha256": hashlib.sha256((observations / "summary.json").read_bytes()).hexdigest(),
    "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    "cases": 120,
    "prediction_and_decision_matches": matches,
    "retrieval_matches": retrieval,
    "inference_calls": 0,
    "workload_actions": 0,
    "production_qualified": False,
    "scope": "Replay of the same frozen local deterministic implementation; the producer audit independently checks source labels, policy references and scoring.",
}
with args.output.open("x") as output:
    json.dump(result, output, indent=2)
    output.write("\n")
print(json.dumps({"cases": 120, "prediction_and_decision_matches": matches, "retrieval_matches": retrieval}))
