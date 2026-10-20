"""Controls against the real signed plan; zero inference calls."""
import argparse
import copy
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from sdavl import ambiguous_evidence as task

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--packet", type=Path, required=True)
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args()
packet = task.read(args.packet)
p = packet["payload"]
trust = task.read(ROOT / "contracts/portable-pilot-issuer-v1.json")
now = datetime.now(timezone.utc).isoformat()
checks = {}
assert task.authenticate(packet, trust, now) == p
assert task.validate_plan(p, p["profile"]) == p["protocol"]
checks["valid_signed_packet_and_bound_source"] = True

def rejects(name, action):
    try:
        action()
    except (ValueError, KeyError, TypeError):
        checks[name] = True
    else:
        raise AssertionError(name)

bad = copy.deepcopy(packet)
bad["signature"] = "00" * 64
rejects("bad_signature", lambda: task.authenticate(bad, trust, now))
rejects("unknown_issuer", lambda: task.authenticate(packet, {}, now))
rejects("expired_plan", lambda: task.authenticate(packet, trust, (datetime.fromisoformat(p["expires_at"]) + timedelta(seconds=1)).isoformat()))
rejects("future_plan", lambda: task.authenticate(packet, trust, (datetime.fromisoformat(p["created_at"]) - timedelta(seconds=1)).isoformat()))
for flag in ("authorizes_execution", "production_qualified"):
    bad = copy.deepcopy(packet)
    bad["payload"][flag] = True
    rejects("refuse_" + flag, lambda: task.authenticate(bad, trust, now))
for name, mutate in [
    ("extra_reference", lambda v: v["inputs"][0].update(expected="leaked")),
    ("extra_policy_output", lambda v: v["inputs"][0].update(queue="risk-review")),
    ("changed_text", lambda v: v["inputs"][0].update(text="changed")),
    ("changed_case_facts", lambda v: v["inputs"][0]["facts"].update(case_age_days=30)),
    ("missing_case", lambda v: v["inputs"].pop()),
    ("duplicate_case", lambda v: v["inputs"].__setitem__(1, copy.deepcopy(v["inputs"][0]))),
    ("changed_policy", lambda v: v["policy_contract"]["policies"]["standard-v1"]["rules"][0].update(queue="changed")),
    ("changed_profile", lambda v: v["profile"].update(model="changed")),
    ("changed_source", lambda v: v["consumer_source"]["sha256"].update({"sdavl/ambiguous_evidence.py": "0" * 64})),
    ("training_overlap", lambda v: v["inputs"].__setitem__(0, task.bind_case(v["training"][0]["text"], v["inputs"][0]["facts"]))),
]:
    value = copy.deepcopy(p)
    mutate(value)
    rejects(name, lambda: task.validate_plan(value, p["profile"]))
checks["all_prompts_exclude_policy_context_and_references"] = all(
    set(task.loads(task.request_body(p["profile"], p["protocol"], case, [])["messages"][1]["content"]))
    == {"customer_message", "labeled_training_examples"} for case in p["inputs"])
assert all(checks.values())
task.write_new(args.output, {"schema_version": "ambiguity-real-plan-controls/v1", "checked_at": now,
    "packet_sha256": task.digest(packet), "source_pin": task.source_pin(), "checks": checks,
    "all_passed": True, "inference_calls": 0, "workload_actions": 0,
    "script_sha256": task.file_sha(Path(__file__))})
print({"controls_passed": len(checks), "inference_calls": 0})
