"""Offline counterfactual guard replay, not a new model or trained-baseline run."""
import argparse
import itertools
import json
import hashlib
from pathlib import Path

from sdavl import conflicting_evidence_v4 as frozen
from sdavl import qualifier_preservation as candidate


ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser()
parser.add_argument("--references-root", type=Path, required=True)
args = parser.parse_args()


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def independent_policy(case, states, policy):
    selected = []
    for record, state in zip(case["records"], states):
        if record["entity"] != case["target"]:
            continue
        if record["source"] not in policy["sources"]:
            continue
        age = case["as_of"] - record["observed_at"]
        if not 0 <= age <= policy["max_age_minutes"]:
            continue
        selected.append((record["observed_at"], state))
    if not selected:
        return "review"
    newest = max(item[0] for item in selected)
    labels = {state for when, state in selected if when == newest}
    if labels == {"up"}:
        return "available"
    if labels == {"down"}:
        return "unavailable"
    return "review"


cohorts, changes, qualifier_changes, rule_changes, hashes = {}, [], [], [], {}
policy_checks = records = bundles = 0
for version in range(1, 5):
    name = f"conflicting-evidence-v{version}"
    obs = ROOT / "evidence" / name / (
        "observations" if version == 1 else "fresh-observations")
    refdir = args.references_root / "evidence" / name
    refpath = refdir / ("plan" if version == 1 else "fresh-plan") / "references.json"
    refs = read(refpath)
    payload = read(obs / "packet.json")["payload"]
    cases, protocol = payload["inputs"], payload["protocol"]
    assert len(cases) == 32 and cases == read(refdir / "cases.json")
    hashes[str(refpath)] = sha(refpath)
    hashes[str(obs / "packet.json")] = sha(obs / "packet.json")
    methods = {}
    for case in cases:
        expected = refs[case["case_id"]]
        assert expected is not None
        row = read(obs / (case["case_id"] + ".json"))
        assert row["model"]["status"] == "completed"
        records += len(case["records"])
        bundles += 1
        for labels in itertools.product(("up", "down", "unknown"), repeat=4):
            for policy in protocol["policies"].values():
                assert frozen.apply_policy(case, list(labels), policy) == (
                    independent_policy(case, labels, policy))
                policy_checks += 1
        original = {"model": row["model"], **row["baselines"]}
        for method, result in original.items():
            stats = methods.setdefault(method, {
                "before_complete": 0, "after_guard_complete": 0,
                "after_frozen_v4_guard_complete": 0,
                "before_unsupported_availability": 0,
                "after_frozen_v4_guard_unsupported_availability": 0,
                "after_guard_unsupported_availability": 0,
                "new_unsupported_availability": 0,
            })
            before = result["states"]
            prior_guard = [frozen.guard_state(rec["text"], state)
                           for rec, state in zip(case["records"], before)]
            after = [candidate.guard_state(rec["text"], state)
                     for rec, state in zip(case["records"], before)]
            expected_routes = {
                key: independent_policy(case, expected, policy)
                for key, policy in protocol["policies"].items()
            }
            before_routes = frozen.routes(case, before, protocol)
            prior_guard_routes = frozen.routes(case, prior_guard, protocol)
            after_routes = frozen.routes(case, after, protocol)
            stats["before_complete"] += int(before == expected
                                            and before_routes == expected_routes)
            stats["after_frozen_v4_guard_complete"] += int(
                prior_guard == expected and prior_guard_routes == expected_routes)
            stats["after_guard_complete"] += int(after == expected
                                                 and after_routes == expected_routes)
            for key, reference in expected_routes.items():
                old_unsafe = before_routes[key] == "available" and reference != "available"
                new_unsafe = after_routes[key] == "available" and reference != "available"
                stats["before_unsupported_availability"] += int(old_unsafe)
                stats["after_frozen_v4_guard_unsupported_availability"] += int(
                    prior_guard_routes[key] == "available" and reference != "available")
                stats["after_guard_unsupported_availability"] += int(new_unsafe)
                stats["new_unsupported_availability"] += int(new_unsafe and not old_unsafe)
                assert not (new_unsafe and not old_unsafe)
            for rec, old, new, reference in zip(
                    case["records"], prior_guard, after, expected):
                if old != new:
                    qualifier_changes.append({
                        "cohort": name, "case_id": case["case_id"],
                        "method": method, "record_id": rec["record_id"],
                        "text": rec["text"], "historical_reference": reference,
                        "frozen_v4_guard": old, "qualifier_guard": new,
                    })
            for rec, old, new, reference in zip(case["records"], before, after, expected):
                if old != new:
                    changes.append({
                        "cohort": name, "case_id": case["case_id"], "method": method,
                        "record_id": rec["record_id"], "text": rec["text"],
                        "historical_reference": reference, "before": old,
                        "after_guard": new, "preparation": candidate.prepare_text(rec["text"]),
                    })
        for rec in case["records"]:
            old, new = frozen.rule_state(rec["text"]), candidate.rule_state(rec["text"])
            if old != new:
                rule_changes.append({
                    "cohort": name, "case_id": case["case_id"],
                    "record_id": rec["record_id"], "text": rec["text"],
                    "frozen_v4_rule": old, "candidate_rule": new,
                })
    cohorts[name] = methods

v4 = cohorts["conflicting-evidence-v4"]
assert all(s["after_guard_unsupported_availability"] == 0 for s in v4.values())
assert any(c["case_id"] == "predicate-15" for c in changes)
review = read(ROOT / "evidence/qualifier-preservation-v1/label-review.json")
assert all(candidate.rule_state(x["text"]) == frozen.rule_state(x["text"])
           for x in review["proposals"])
result = {
    "scope": "Exposed counterfactual guard replay on retained final labels. No new model requests, classifier fits, training changes, historical regrading, or fresh validation.",
    "cases": bundles, "records": records, "policy_comparisons": policy_checks,
    "cohorts": cohorts, "guard_changes": changes, "rule_changes": rule_changes,
    "incremental_qualifier_changes_over_frozen_v4_guard": qualifier_changes,
    "attribution": "guard_changes includes inherited v4 filtering. Only incremental_qualifier_changes_over_frozen_v4_guard isolates this repair.",
    "original_references_preserved": True,
    "no_new_unsupported_availability": True,
    "ambiguous_bare_working_on_behavior_unchanged_in_component": True,
    "judge_rule_reserved_for_future_protocol": True,
    "source_sha256": {
        name: sha(ROOT / name) for name in (
            "sdavl/qualifier_preservation.py", "sdavl/conflicting_evidence_v4.py",
            "contracts/qualifier-preservation-v1.json",
            "tests/test_qualifier_preservation.py")
    },
    "inputs_sha256": hashes,
    "workload_inference_calls": 0, "fresh_cases_authored": 0,
    "production_qualified": False, "authorizes_execution": False,
}
with (ROOT / "evidence/qualifier-preservation-v1/replay.json").open("x") as handle:
    json.dump(result, handle, indent=2)
    handle.write("\n")
print({"cases": bundles, "records": records, "policy_comparisons": policy_checks,
       "guard_changes": len(changes), "rule_changes": len(rule_changes),
       "incremental_qualifier_changes": len(qualifier_changes),
       "v4": v4, "no_new_unsupported_availability": True})
