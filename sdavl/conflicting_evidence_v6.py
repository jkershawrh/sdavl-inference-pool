"""Optional multi-record research adapter; interpretation never grants authority."""
import argparse
from datetime import datetime, timezone
import math
import os
from pathlib import Path
import re
import subprocess
import time

from . import portable_transport
from .ambiguous_evidence import Interpreters, MechanicalFailure, safe_reason
from .support_routing import authenticate, canonical, digest, file_sha, loads, read, write_new

ROOT = Path(__file__).resolve().parents[1]
STATES = {"up", "down", "unknown"}
SOURCE = ["data/conflicting-evidence-v6/overlay.json", "evidence/conflicting-evidence-v5/development-review.json", "evidence/qualifier-preservation-v1/adjudication-decision.json", "sdavl/contextual_evidence_v6.py", "sdavl/qualifier_preservation.py", "sdavl/conflicting_evidence_v4.py", "sdavl/conflicting_evidence_v6.py", "sdavl/conflicting_evidence.py", "sdavl/ambiguous_evidence.py",
          "sdavl/support_routing.py", "sdavl/policy_routing.py", "sdavl/portable_transport.py",
          "contracts/conflicting-evidence-v6.json", "contracts/portable-pilot-issuer-v1.json",
          "evidence/conflicting-evidence-v3/fresh-observations/packet.json",
          "data/conflicting-evidence-v6/development.json", "requirements.txt", "requirements-support-routing.txt"]


def source_pin():
    hashes = {}
    for name in SOURCE:
        raw = (ROOT / name).read_bytes()
        if raw != subprocess.check_output(["git", "show", "HEAD:" + name], cwd=ROOT):
            raise ValueError("Uncommitted consumer source: " + name)
        hashes[name] = file_sha(ROOT / name)
    return {"revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
            "sha256": hashes}


def input_hash(case):
    return digest({k: case[k] for k in ("case_id", "target", "as_of", "records")})


def validate_case(case):
    if (type(case) is not dict or set(case) != {"case_id", "target", "as_of", "records", "input_sha256"}
            or any(type(case[k]) is not str or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", case[k])
                   for k in ("case_id", "target")) or type(case["as_of"]) is not int or case["as_of"] < 0
            or type(case["records"]) is not list or len(case["records"]) != 4):
        raise ValueError("Invalid case contract")
    seen = set()
    for record in case["records"]:
        if (type(record) is not dict or set(record) != {"record_id", "entity", "source", "observed_at", "text"}
                or any(type(record[k]) is not str or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", record[k])
                       for k in ("record_id", "entity"))
                or record["record_id"] in seen or record["source"] not in {"operator", "monitor", "customer"}
                or type(record["observed_at"]) is not int or not 0 <= record["observed_at"] <= case["as_of"]
                or type(record["text"]) is not str or not 0 < len(record["text"]) <= 2048):
            raise ValueError("Invalid record contract")
        seen.add(record["record_id"])
    if input_hash(case) != case["input_sha256"]:
        raise ValueError("Input binding mismatch")


def apply_policy(case, states, policy):
    if type(states) is not list or len(states) != 4 or any(type(s) is not str or s not in STATES for s in states):
        raise ValueError("Invalid state proposal")
    eligible = [(r["observed_at"], s) for r, s in zip(case["records"], states)
                if r["entity"] == case["target"] and r["source"] in policy["sources"]
                and 0 <= case["as_of"] - r["observed_at"] <= policy["max_age_minutes"]]
    if not eligible:
        return "review"
    latest = max(t for t, _ in eligible)
    values = {s for t, s in eligible if t == latest}
    return {"up": "available", "down": "unavailable"}.get(next(iter(values)), "review") if len(values) == 1 else "review"


def routes(case, states, protocol):
    return {name: apply_policy(case, states, policy) for name, policy in protocol["policies"].items()}


# Versioned interpretation; policy below/above remains an independent reducer.
from .contextual_evidence_v6 import prepare_text, guard_state, rule_result, rule_state, hybrid_state, process_model

class Baselines:
    def __init__(self, training, protocol):
        import numpy as np
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.pipeline import Pipeline, FeatureUnion
        from sklearn.preprocessing import Normalizer
        from sklearn.svm import LinearSVC
        from sklearn.linear_model import LogisticRegression
        from sklearn.model_selection import StratifiedGroupKFold
        from sklearn.exceptions import ConvergenceWarning
        import warnings
        self.training = training
        texts = [prepare_text(r["text"])["current_text"] or "__no_evidence__" for r in training]
        labels = np.array([r["category"] for r in training])
        groups = np.array([r["group"] for r in training])
        forced = [prepare_text(r["text"])["force_unknown"] for r in training]
        ruled = [rule_state(r["text"]) for r in training]
        cv = protocol["cv"]
        folds = list(StratifiedGroupKFold(n_splits=cv["folds"], shuffle=True, random_state=0).split(texts, labels, groups))
        self.cv_report = {"training_rows": len(training), "training_sha256": digest(training),
                          "folds": [{"train_groups": sorted(set(groups[a])), "validation_groups": sorted(set(groups[b]))}
                                    for a, b in folds], "candidates": [], "selected": {},
                          "scope": "Development: rule features developed on exposed data; grouped CV prevents lexical template leakage, not rule-development exposure."}
        def pipeline(kind, value):
            classifier = (LinearSVC(C=value, class_weight="balanced", random_state=0, max_iter=20000, dual="auto")
                          if kind == "svc" else LogisticRegression(C=value, class_weight="balanced", random_state=0, max_iter=20000))
            return Pipeline([("features", FeatureUnion([
                ("word", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)),
                ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True))])),
                ("normalize", Normalizer()), ("classifier", classifier)])
        self.models = {}
        start = time.monotonic_ns()
        with warnings.catch_warnings():
            warnings.simplefilter("error", ConvergenceWarning)
            for kind in ("svc", "logistic"):
                scores = []
                for value in cv["C_values"]:
                    correct, raw_correct = [], []
                    for train, valid in folds:
                        fitted = pipeline(kind, value).fit([texts[i] for i in train], labels[train])
                        prediction = fitted.predict([texts[i] for i in valid])
                        raw_correct.append(int(np.sum(prediction == labels[valid])))
                        hybrid = [hybrid_state(training[i]["text"], str(proposed)) for i, proposed in zip(valid, prediction)]
                        correct.append(int(np.sum(np.array(hybrid) == labels[valid])))
                    scores.append((sum(correct), value))
                    self.cv_report["candidates"].append({"baseline": kind, "C": value, "correct": sum(correct),
                                                        "raw_classifier_correct": sum(raw_correct), "fold_correct": correct,
                                                        "total": len(training)})
                best = sorted(scores, key=lambda x: (-x[0], x[1]))[0][1]
                self.cv_report["selected"][kind] = best
                self.models[kind] = pipeline(kind, best)
            self.cv_ms = math.ceil((time.monotonic_ns() - start) / 1e6)
            start = time.monotonic_ns()
            for model in self.models.values():
                model.fit(texts, labels)
        self.vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
        self.matrix = self.vectorizer.fit_transform(texts)
        self.fit_ms = math.ceil((time.monotonic_ns() - start) / 1e6)

    def predict(self, case, protocol):
        predictions = {}
        raw = [r["text"] for r in case["records"]]
        prepared = [prepare_text(t) for t in raw]
        texts = [r["current_text"] or "__no_evidence__" for r in prepared]
        ruled = [rule_state(t) for t in raw]
        for name in protocol["baselines"]:
            start = time.monotonic_ns()
            if name == "compositional_rules_v6":
                proposed = ruled
            elif name in ("guarded_hybrid_svc", "guarded_hybrid_logistic"):
                key = name.removeprefix("guarded_hybrid_")
                proposed = [str(x) for x in self.models[key].predict(texts)]
            else:
                similarities = (self.matrix @ self.vectorizer.transform(texts).T).toarray()
                proposed = [self.training[int(i)]["category"] for i in similarities.argmax(axis=0)]
            states = [hybrid_state(text, proposed[i]) for i, text in enumerate(raw)]
            if name == "compositional_rules_v6":
                states = ruled
            predictions[name] = {"states": states, "routes": routes(case, states, protocol),
                                 "latency_ns": time.monotonic_ns() - start}
        start = time.monotonic_ns()
        vector = self.vectorizer.transform([" ".join(texts)])
        sims = (self.matrix @ vector.T).toarray().ravel()
        indices = sims.argsort(kind="stable")[::-1][:protocol["retrieval_examples"]]
        examples = [{"current_text": prepare_text(self.training[int(i)]["text"])["current_text"],
                     "category": self.training[int(i)]["category"]} for i in indices]
        return predictions, examples, time.monotonic_ns() - start


def request_body(profile, protocol, case, examples):
    return {"model": profile["model"], "temperature": 0, "seed": 0, "stream": False,
            "max_tokens": profile["max_tokens"],
            "messages": [{"role": "system", "content": protocol["system_message"]},
                         {"role": "user", "content": __import__("json").dumps({
                             "records": [{"record_id": r["record_id"], "current_text": prepare_text(r["text"])["current_text"]} for r in case["records"]],
                             "training_examples": examples})}],
            "response_format": {"type": "json_schema", "json_schema": {"name": "record_states", "strict": True,
                "schema": {"type": "object", "additionalProperties": False, "required": ["states"],
                           "properties": {"states": {"type": "array", "minItems": 4, "maxItems": 4,
                                                     "items": {"type": "string", "enum": sorted(STATES)}}}}}}}


def decode(raw):
    value = loads(raw)
    if (type(value) is not dict or set(value) != {"states"} or type(value["states"]) is not list
            or len(value["states"]) != 4 or any(type(x) is not str or x not in STATES for x in value["states"])):
        raise ValueError("Only four state interpretations are allowed")
    return value["states"]


def complete(profile, body):
    try:
        response = portable_transport.request(profile, "/chat/completions", body)
    except Exception as error:
        raise MechanicalFailure(safe_reason(error)) from None
    if response.get("model") != profile["model"] or response.get("system_fingerprint") != profile["system_fingerprint"]:
        raise MechanicalFailure("reported_identity_changed")
    choices, usage = response.get("choices"), response.get("usage")
    if (type(choices) is not list or len(choices) != 1 or type(choices[0]) is not dict
            or type(choices[0].get("index")) is not int or choices[0]["index"] != 0
            or choices[0].get("finish_reason") != "stop" or type(choices[0].get("message")) is not dict):
        raise MechanicalFailure("invalid_response_envelope")
    if (type(usage) is not dict or any(type(usage.get(k)) is not int or usage[k] < 0
                                     for k in ("prompt_tokens", "completion_tokens", "total_tokens"))
            or usage["completion_tokens"] > profile["max_tokens"]
            or usage["prompt_tokens"] + usage["completion_tokens"] != usage["total_tokens"]):
        raise MechanicalFailure("unverified_token_budget")
    raw = choices[0]["message"].get("content")
    result = {"raw_content": raw, "usage": usage, "reported_model": response["model"],
              "reported_system_fingerprint": response["system_fingerprint"]}
    try:
        result.update(status="completed", states=decode(raw))
    except (ValueError, TypeError):
        result.update(status="invalid_proposal")
    return result


def validate_plan(payload, profile):
    if payload.get("phase") != "fresh":
        raise ValueError("v6 permits one fresh phase only")
    protocol = read(ROOT / "contracts/conflicting-evidence-v6.json")
    if (payload["experiment_id"] != protocol["experiment_id"] or payload["protocol"] != protocol
            or payload["profile"] != profile or payload["consumer_source"]["sha256"] != source_pin()["sha256"]
            or payload["training"] != read(ROOT / "data/conflicting-evidence-v6/development.json")):
        raise ValueError("Plan binding mismatch")
    cases = payload["inputs"]
    phase = payload.get("phase")
    if phase not in {"development", "fresh"}:
        raise ValueError("Explicit development or fresh phase required")
    if phase == "development" and cases != read(
            ROOT / "evidence/conflicting-evidence-v3/fresh-observations/packet.json")["payload"]["inputs"]:
        raise ValueError("Development phase is restricted to the exposed v3 cohort")
    if len(cases) != protocol["planned_cases"] or len({c["case_id"] for c in cases}) != len(cases):
        raise ValueError("Incomplete or duplicate cases")
    texts = set()
    train = {" ".join(r["text"].casefold().split()) for r in payload["training"]}
    for case in cases:
        validate_case(case)
        for record in case["records"]:
            normal = " ".join(record["text"].casefold().split())
            if normal in texts or (phase == "fresh" and normal in train):
                raise ValueError("Repeated or training-exposed record")
            texts.add(normal)
    return protocol


def run(packet, profile, output):
    trust = read(ROOT / "contracts/portable-pilot-issuer-v1.json")
    now = datetime.now(timezone.utc).isoformat()
    payload = authenticate(packet, trust, now)
    protocol = validate_plan(payload, profile)
    pin = source_pin()
    engine = Baselines(payload["training"], protocol)
    if digest(engine.cv_report) != payload["training_cv_sha256"]:
        raise ValueError("Training baseline selection changed")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    claims = ROOT / "runs/conflicting-evidence-v6-claims"
    claims.mkdir(parents=True, exist_ok=True)
    claim = {"experiment_id": protocol["experiment_id"], "packet_sha256": digest(packet),
             "phase": payload["phase"],
             "started_at": now, "source_pin": pin, "max_model_calls": protocol["planned_cases"], "retries": 0}
    write_new(claims / (protocol["experiment_id"] + "-" + payload["phase"] + ".json"), claim)
    write_new(output / "claim.json", claim)
    write_new(output / "packet.json", packet)
    write_new(output / "training-cv.json", engine.cv_report)
    rows, stop = [], None
    for case in payload["inputs"]:
        if any(file_sha(ROOT / n) != h for n, h in pin["sha256"].items()):
            raise ValueError("Source drift; attempt consumed")
        authenticate(packet, trust, datetime.now(timezone.utc).isoformat())
        predictions, examples, retrieval_ns = engine.predict(case, protocol)
        body = request_body(profile, protocol, case, examples)
        calls = int(stop is None)
        write_new(output / (case["case_id"] + "-request.json"), {
            "case_id": case["case_id"], "request_body": body, "request_sha256": digest(body),
            "attempt": calls, "started_at": datetime.now(timezone.utc).isoformat()})
        started = time.monotonic_ns()
        if stop:
            model = {"status": "unrun", "reason": stop}
        else:
            try:
                model = process_model(complete(profile, body), case)
                if model["status"] == "completed":
                    model["routes"] = routes(case, model["states"], protocol)
            except MechanicalFailure as error:
                stop = str(error)
                model = {"status": "mechanical_error", "reason": stop}
        elapsed = math.ceil((time.monotonic_ns() - started) / 1e6) if calls else 0
        row = {"case_id": case["case_id"], "input_sha256": case["input_sha256"], "model": model,
               "model_calls": calls, "latency_ms": elapsed + math.ceil(retrieval_ns / 1e6) if calls else 0,
               "retrieval_ns": retrieval_ns, "baselines": predictions, "retrieved_training_examples": examples,
               "finished_at": datetime.now(timezone.utc).isoformat(),
               "production_qualified": False, "authorizes_execution": False, "workload_actions": 0}
        write_new(output / (case["case_id"] + ".json"), row)
        rows.append(row)
        print(__import__("json").dumps({"case_id": case["case_id"], "status": model["status"]}), flush=True)
    summary = {"packet_sha256": digest(packet), "source_pin": pin,
               "phase": payload["phase"],
               "source_unchanged": all(file_sha(ROOT / n) == h for n, h in pin["sha256"].items()),
               "observed_cases": len(rows), "model_calls": sum(r["model_calls"] for r in rows),
               "unrun_cases": sum(r["model"]["status"] == "unrun" for r in rows),
               "stop_reason": stop, "retries": 0, "training_cv_ms": engine.cv_ms, "baseline_fit_ms": engine.fit_ms,
               "artifact_sha256": {p.name: file_sha(p) for p in output.iterdir() if p.is_file()},
               "production_qualified": False, "authorizes_execution": False, "workload_actions": 0}
    write_new(output / "summary.json", summary)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("freeze-baselines", "run"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--packet", type=Path)
    parser.add_argument("--connection", type=Path)
    parser.add_argument("--development", type=Path)
    parser.add_argument("--enable-inference", action="store_true")
    args = parser.parse_args()
    protocol = read(ROOT / "contracts/conflicting-evidence-v6.json")
    if args.mode == "freeze-baselines":
        if not args.development:
            parser.error("A retained development-gate record is required")
        engine = Baselines(read(ROOT / "data/conflicting-evidence-v6/development.json"), protocol)
        development = read(args.development)
        pin = source_pin()
        if (development["source_sha256"] != pin["sha256"] or development["cv_report"] != engine.cv_report
                or development["inference_calls"] != 0):
            raise ValueError("Development evidence does not match source and training")
        write_new(args.output, {"source_pin": source_pin(), "cv_report": engine.cv_report,
                               "cv_ms": engine.cv_ms, "fit_ms": engine.fit_ms, "inference_calls": 0,
                               "development_gate": development["development_gate"],
                               "development_sha256": file_sha(args.development)})
    else:
        if not args.enable_inference or not args.packet or not args.connection:
            parser.error("Explicit packet, private connection and inference enablement required")
        connection = read(args.connection)
        profile = {k: connection[k] for k in ("id", "api_base", "model", "system_fingerprint")}
        profile.update(max_tokens=protocol["model_max_tokens"], timeout_seconds=protocol["model_timeout_seconds"])
        os.environ["WORKFLOW_API_BASE"] = profile["api_base"]
        os.environ["WORKFLOW_KEY_FILE"] = connection["api_key_file"]
        portable_transport.credentials(profile)
        run(read(args.packet), profile, args.output)
