"""Exposed-data diagnostics; never a fresh qualification."""
import argparse
from pathlib import Path
from datetime import datetime, timezone
from sdavl import conflicting_evidence_v2 as t

parser = argparse.ArgumentParser()
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args()
F = Path("/Users/jkershaw/Documents/Codex/2026-10-14/jus/work/governed-agent-fabric")
B = F / "evidence/conflicting-evidence-v1"
p = t.read(t.ROOT / "contracts/conflicting-evidence-v2.json")
training = t.read(t.ROOT / "data/conflicting-evidence-v2/development.json")
engine = t.Baselines(training, p)
cases, refs = t.read(B / "cases.json"), t.read(B / "plan/references.json")
rows = []
counts = dict.fromkeys(p["baselines"], 0)
guard_only = 0
misses = []
for c in cases:
    prediction, examples, _ = engine.predict(c, p)
    expected = refs[c["case_id"]]
    for n, v in prediction.items():
        counts[n] += int(v["states"] == expected)
    old = t.read(t.ROOT / "evidence/conflicting-evidence-v1/observations" / (c["case_id"] + ".json"))
    guarded = t.process_model(old["model"], c)
    guard_only += int(guarded["states"] == expected)
    for r, ref, got in zip(c["records"], expected, prediction["compositional_rules_v2"]["states"]):
        if ref != got: misses.append({"text": r["text"], "expected": ref, "got": got})
    rows.append({"case_id": c["case_id"], "expected": expected, "baselines": prediction,
                 "old_model_effective_states_with_new_guard": guarded["states"],
                 "old_model_raw_states": old["model"]["states"]})
fractions = {n: next(c["correct"] / c["total"] for c in engine.cv_report["candidates"]
                    if c["baseline"] == n and c["C"] == value) for n, value in engine.cv_report["selected"].items()}
gate = {"rules_complete_cases": counts["compositional_rules_v2"], "hybrid_cv_fractions": fractions}
training_misses = [{"text":r["text"], "expected":r["category"], "got":t.rule_state(r["text"])}
                   for r in training if t.rule_state(r["text"]) != r["category"]]
record = {"recorded_at": datetime.now(timezone.utc).isoformat(),
          "source_sha256": {n:t.file_sha(t.ROOT/n) for n in t.SOURCE},
          "cv_report": engine.cv_report, "cv_ms": engine.cv_ms, "fit_ms": engine.fit_ms,
          "development_gate": gate, "old_case_counts": counts, "old_model_guard_only_correct": guard_only,
          "training_rule_correct": len(training)-len(training_misses), "training_count": len(training),
          "training_rule_misses": training_misses, "prior_case_rule_misses": misses, "rows": rows,
          "fresh_cases_authored": False, "inference_calls": 0, "scope": "Exposed development only"}
t.write_new(args.output,record)
print({"gate":gate, "old_case_counts":counts, "old_model_guard_only_correct":guard_only,
       "training_rules_correct":len(training)-len(training_misses), "training_count":len(training),
       "prior_case_rule_misses":misses, "training_rule_misses":training_misses[:25]})
