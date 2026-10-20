"""Replay training-only selection, all uncertainty rankings and observed baselines."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from sdavl import ambiguous_evidence as task

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--pool", type=Path, required=True)
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args()
here = Path(__file__).resolve().parent
pool = task.read(args.pool)
ranking = task.read(here / "ranking.json")
packet = task.read(here / "observations/packet.json")
p = packet["payload"]
assert task.digest(pool) == p["pool_sha256"] == ranking["pool_sha256"]
assert task.source_pin()["sha256"] == p["consumer_source"]["sha256"]
engine = task.Interpreters(pool["training"], p["protocol"])
assert engine.cv_report == ranking["cv_report"]
assert task.digest(engine.cv_report) == p["training_cv_sha256"]
rank_by_id = {r["case_id"]: r for r in ranking["rows"]}
ranking_matches, prediction_matches, retrieval_matches = 0, 0, 0
cached = {}
for case in pool["candidates"]:
    predictions, examples, margin = engine.predict(case["text"])
    retained = rank_by_id[case["case_id"]]
    assert margin == retained["margin"]
    assert {n: r["intent"] for n, r in predictions.items()} == retained["predictions"]
    ranking_matches += 1
    cached[case["case_id"]] = (predictions, examples, margin)
for case in p["inputs"]:
    row = task.read(here / "observations" / (case["case_id"] + ".json"))
    predictions, examples, margin = cached[case["case_id"]]
    assert examples == row["retrieved_training_examples"]
    assert margin == row["original_svc_margin"]
    retrieval_matches += 1
    for name, prediction in predictions.items():
        assert prediction["intent"] == row["baselines"][name]["intent"]
        assert task.routes(prediction["intent"], case["facts"], p["policy_contract"]) == row["baselines"][name]["routes"]
        prediction_matches += 1
assert retrieval_matches == 48 and prediction_matches == 240 and ranking_matches == len(pool["candidates"])
task.write_new(args.output, {"schema_version": "ambiguity-deterministic-replay/v1",
    "recorded_at": datetime.now(timezone.utc).isoformat(), "packet_sha256": task.digest(packet),
    "source_pin": p["consumer_source"], "training_cv_reproduced": True,
    "candidate_ranking_matches": ranking_matches, "candidate_prediction_matches": ranking_matches * 5,
    "outcome_prediction_and_policy_matches": prediction_matches, "retrieval_matches": retrieval_matches,
    "inference_calls": 0, "workload_actions": 0, "script_sha256": task.file_sha(Path(__file__)),
    "scope": "Same frozen deterministic implementation replay; separate producer audit checks source annotations, selection, policy and scoring independently."})
print({"candidate_ranking_matches": ranking_matches, "outcome_prediction_and_policy_matches": prediction_matches,
       "retrieval_matches": retrieval_matches, "inference_calls": 0})
