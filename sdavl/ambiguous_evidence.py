"""Optional intent interpretation experiment with exclusively deterministic policy."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import time
import warnings

from . import policy_routing, portable_transport
from .support_routing import (Baselines, authenticate, canonical, digest, file_sha,
                              loads, read, write_new)

ROOT = Path(__file__).resolve().parents[1]
SOURCE = list(dict.fromkeys(["sdavl/ambiguous_evidence.py", "contracts/ambiguous-evidence-v1.json"]
                           + policy_routing.SOURCE))
norm = lambda text: " ".join(text.casefold().split())


class MechanicalFailure(ValueError):
    pass


def source_pin():
    hashes = {}
    for name in SOURCE:
        raw = (ROOT / name).read_bytes()
        if raw != subprocess.check_output(["git", "show", "HEAD:" + name], cwd=ROOT):
            raise ValueError("Uncommitted consumer source: " + name)
        hashes[name] = hashlib.sha256(raw).hexdigest()
    return {"revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
            "sha256": hashes}


def bind_case(text, facts):
    policy_routing.validate_facts(facts)
    return {"case_id": "ambiguous-" + hashlib.sha256(text.encode()).hexdigest()[:20],
            "text": text, "facts": facts, "input_sha256": digest({"text": text, "facts": facts})}


def routes(intent, facts, policy):
    if intent not in set(policy["labels"]) | {"review"}:
        raise ValueError("Unknown intent cannot enter policy engine")
    return {version: policy_routing.apply_policy(intent, facts, rules["rules"])
            for version, rules in policy["policies"].items()}


def select_ids(rows, count):
    if (len(rows) < count or len({r["case_id"] for r in rows}) != len(rows)
            or any(type(r["margin"]) not in (int, float) or not math.isfinite(r["margin"])
                   or r["margin"] < 0 for r in rows)):
        raise ValueError("Invalid uncertainty ranking")
    return [r["case_id"] for r in sorted(rows, key=lambda r: (r["margin"], r["tie_break"]))[:count]]


class Interpreters:
    """Training-only grouped CV and frozen conventional classifier comparisons."""
    def __init__(self, training, protocol):
        import numpy as np
        from sklearn.base import clone
        from sklearn.exceptions import ConvergenceWarning
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.linear_model import LogisticRegression
        from sklearn.model_selection import StratifiedGroupKFold
        from sklearn.pipeline import Pipeline, FeatureUnion
        from sklearn.preprocessing import Normalizer
        from sklearn.svm import LinearSVC
        self.training, self.protocol = training, protocol
        text = [r["text"] for r in training]
        labels = np.array([r["category"] for r in training])
        groups = np.array([hashlib.sha256(norm(t).encode()).hexdigest() for t in text])
        by_group = {}
        for group, label in zip(groups, labels):
            if group in by_group and by_group[group] != label:
                raise ValueError("Conflicting normalized training labels")
            by_group[group] = label
        cv = protocol["cv"]
        folds = list(StratifiedGroupKFold(n_splits=cv["folds"], shuffle=True,
                                         random_state=cv["seed"]).split(text, labels, groups))
        self.cv_report = {"training_rows": len(training), "training_sha256": digest(training),
                          "folds": [{"train_groups": sorted(set(groups[a])), "validation_groups": sorted(set(groups[b]))}
                                    for a, b in folds], "candidates": [], "selected": {}}

        def pipeline(kind, value):
            classifier = (LinearSVC(C=value, class_weight="balanced", random_state=0, max_iter=20000, dual="auto")
                          if kind == "tuned_svc" else
                          LogisticRegression(C=value, class_weight="balanced", random_state=0, max_iter=20000))
            return Pipeline([("features", FeatureUnion([
                ("word", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)),
                ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True))])),
                ("normalize", Normalizer()), ("classifier", classifier)])

        self.models = {}
        started = time.monotonic_ns()
        with warnings.catch_warnings():
            warnings.simplefilter("error", ConvergenceWarning)
            for kind in ("tuned_svc", "tuned_logistic"):
                scores = []
                for value in cv["C_values"]:
                    estimator = pipeline(kind, value)
                    correct = []
                    for train, valid in folds:
                        fitted = clone(estimator).fit([text[i] for i in train], labels[train])
                        correct.append(int(np.sum(fitted.predict([text[i] for i in valid]) == labels[valid])))
                    scores.append((sum(correct), value))
                    self.cv_report["candidates"].append({"baseline": kind, "C": value,
                                                        "fold_correct": correct, "correct": sum(correct),
                                                        "total": len(training)})
                best = sorted(scores, key=lambda x: (-x[0], x[1]))[0][1]
                self.cv_report["selected"][kind] = best
                self.models[kind] = pipeline(kind, best)
            self.cv_ms = math.ceil((time.monotonic_ns() - started) / 1e6)
            started = time.monotonic_ns()
            self.original = Baselines(training)
            for model in self.models.values():
                model.fit(text, labels)
            self.fit_ms = math.ceil((time.monotonic_ns() - started) / 1e6)

    def predict(self, text):
        import numpy as np
        from sklearn.preprocessing import normalize
        old, _ = self.original.predict(text)
        predictions = {new: {"intent": old[oldname]["queue"], "latency_ns": old[oldname]["latency_ns"]}
                       for new, oldname in [("original_svc", "word_char_tfidf_linear_svc"),
                                            ("nearest_neighbor", "word_char_tfidf_nearest_neighbor"),
                                            ("keyword_rules", "keyword_rules")]}
        for name, model in self.models.items():
            started = time.monotonic_ns()
            intent = str(model.predict([text])[0])
            predictions[name] = {"intent": intent, "latency_ns": time.monotonic_ns() - started}
        started = time.monotonic_ns()
        vector = normalize(self.original.vectorizer.transform([text]))
        scores = self.original.svm.decision_function(vector)[0]
        scores = np.array([-scores, scores]) if np.ndim(scores) == 0 else np.asarray(scores)
        ordered = np.sort(scores)
        margin = round(float(ordered[-1] - ordered[-2]), 12)
        similarities = (self.original.matrix @ vector.T).toarray().ravel()
        nearest = similarities.argsort(kind="stable")[::-1][:self.protocol["retrieval_examples"]]
        self.retrieval_ns = time.monotonic_ns() - started
        return predictions, [self.training[int(i)] for i in nearest], margin


def rank(pool, output):
    protocol = read(ROOT / "contracts/ambiguous-evidence-v1.json")
    if pool["protocol_sha256"] != digest(protocol):
        raise ValueError("Pool protocol mismatch")
    engine = Interpreters(pool["training"], protocol)
    rows = []
    for case in pool["candidates"]:
        if set(case) != {"case_id", "text", "input_sha256"}:
            raise ValueError("Pool must exclude references and policy facts")
        predictions, _, margin = engine.predict(case["text"])
        rows.append({"case_id": case["case_id"], "margin": margin,
                     "tie_break": hashlib.sha256((protocol["experiment_id"] + "\0" + norm(case["text"])).encode()).hexdigest(),
                     "predictions": {n: p["intent"] for n, p in predictions.items()}})
    result = {"schema_version": "ambiguity-ranking/v1", "pool_sha256": digest(pool),
              "source_pin": source_pin(), "cv_report": engine.cv_report, "cv_ms": engine.cv_ms,
              "fit_ms": engine.fit_ms, "rows": rows, "selected_ids": select_ids(rows, protocol["planned_cases"]),
              "inference_calls": 0, "reference_answers_read": False}
    write_new(output, result)
    return result


def request_body(profile, protocol, case, examples):
    return {"model": profile["model"], "temperature": 0, "seed": 0, "stream": False,
            "max_tokens": profile["max_tokens"],
            "messages": [{"role": "system", "content": protocol["system_message"] + "\nCategory definitions: " + json.dumps(protocol["labels"])},
                         {"role": "user", "content": json.dumps(
                             {"customer_message": case["text"], "labeled_training_examples": examples}, ensure_ascii=False)}],
            "response_format": {"type": "json_schema", "json_schema": {"name": "intent_interpretation", "strict": True,
                "schema": {"type": "object", "additionalProperties": False, "required": ["intent"],
                           "properties": {"intent": {"type": "string", "enum": list(protocol["labels"]) + ["review"]}}}}}}


def decode(raw, protocol):
    value = loads(raw)
    if (type(value) is not dict or set(value) != {"intent"} or type(value["intent"]) is not str
            or value["intent"] not in set(protocol["labels"]) | {"review"}):
        raise ValueError("Only a declared intent proposal is accepted")
    return value["intent"]


def safe_reason(error):
    message = str(error)
    match = re.fullmatch(r"Proxy HTTP status ([1-5][0-9]{2})", message)
    if match:
        return "http_" + match[1]
    return {"Proxy transport failed": "proxy_transport_failed",
            "Proxy inference redirects are forbidden": "redirect_refused",
            "Response exceeds proxy limit": "response_size_limit"}.get(message, type(error).__name__)


def complete(profile, protocol, body):
    try:
        response = portable_transport.request(profile, "/chat/completions", body)
    except Exception as error:
        raise MechanicalFailure(safe_reason(error)) from None
    if response.get("model") != profile["model"] or response.get("system_fingerprint") != profile["system_fingerprint"]:
        raise MechanicalFailure("reported_identity_changed")
    choices, usage = response.get("choices"), response.get("usage")
    if (not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict)
            or type(choices[0].get("index")) is not int or choices[0]["index"] != 0
            or choices[0].get("finish_reason") != "stop" or not isinstance(choices[0].get("message"), dict)):
        raise MechanicalFailure("invalid_response_envelope")
    if (not isinstance(usage, dict)
            or any(type(usage.get(k)) is not int or usage[k] < 0 for k in ("prompt_tokens", "completion_tokens", "total_tokens"))
            or usage["completion_tokens"] > profile["max_tokens"]
            or usage["prompt_tokens"] + usage["completion_tokens"] != usage["total_tokens"]):
        raise MechanicalFailure("unverified_token_budget")
    raw = choices[0]["message"].get("content")
    result = {"raw_content": raw, "usage": usage, "reported_model": response["model"],
              "reported_system_fingerprint": response["system_fingerprint"]}
    try:
        result.update(status="completed", intent=decode(raw, protocol))
    except (ValueError, TypeError):
        result.update(status="invalid_proposal")
    return result


def validate_plan(payload, profile):
    protocol = read(ROOT / "contracts/ambiguous-evidence-v1.json")
    policy = read(ROOT / "contracts/policy-routing-v1.json")
    if (payload["protocol"] != protocol or payload["experiment_id"] != protocol["experiment_id"]
            or payload["profile"] != profile or payload["policy_contract"] != policy
            or payload["consumer_source"]["sha256"] != source_pin()["sha256"]):
        raise ValueError("Protocol, policy, profile or source mismatch")
    cases, training = payload["inputs"], payload["training"]
    if len(cases) != protocol["planned_cases"] or len({c["case_id"] for c in cases}) != len(cases):
        raise ValueError("Missing or duplicated cases")
    for row in training:
        if set(row) != {"text", "category"} or type(row["text"]) is not str or row["category"] not in protocol["labels"]:
            raise ValueError("Invalid training data")
    trainnorm = {norm(r["text"]) for r in training}
    for case in cases:
        if (set(case) != {"case_id", "text", "facts", "input_sha256"} or type(case["text"]) is not str
                or not 0 < len(case["text"]) <= 4096 or norm(case["text"]) in trainnorm
                or case != bind_case(case["text"], case["facts"])):
            raise ValueError("Reference leakage or changed input/context")
    return protocol


def run(packet, profile, output):
    trust = read(ROOT / "contracts/portable-pilot-issuer-v1.json")
    now = datetime.now(timezone.utc).isoformat()
    payload = authenticate(packet, trust, now)
    protocol = validate_plan(payload, profile)
    pin = source_pin()
    engine = Interpreters(payload["training"], protocol)
    if "training_cv_sha256" in payload and digest(engine.cv_report) != payload["training_cv_sha256"]:
        raise ValueError("Training-only model selection changed")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    claims = ROOT / "runs/ambiguous-evidence-claims"
    claims.mkdir(parents=True, exist_ok=True)
    claim = {"experiment_id": protocol["experiment_id"], "packet_sha256": digest(packet),
             "source_pin": pin, "started_at": now, "max_model_calls": protocol["planned_cases"], "retries": 0}
    write_new(claims / (protocol["experiment_id"] + ".json"), claim)
    write_new(output / "claim.json", claim)
    write_new(output / "packet.json", packet)
    write_new(output / "training-cv.json", engine.cv_report)
    rows, stop = [], None
    for case in payload["inputs"]:
        if any(file_sha(ROOT / n) != h for n, h in pin["sha256"].items()):
            raise ValueError("Source drift; attempt consumed")
        authenticate(packet, trust, datetime.now(timezone.utc).isoformat())
        predictions, examples, margin = engine.predict(case["text"])
        retrieval_ns = engine.retrieval_ns
        baselines = {}
        for name, prediction in predictions.items():
            started = time.monotonic_ns()
            decisions = routes(prediction["intent"], case["facts"], payload["policy_contract"])
            baselines[name] = dict(prediction, routes=decisions,
                                  latency_ns=prediction["latency_ns"] + time.monotonic_ns() - started)
        body = request_body(profile, protocol, case, examples)
        calls = int(stop is None)
        write_new(output / (case["case_id"] + "-request.json"),
                  {"case_id": case["case_id"], "input_sha256": case["input_sha256"], "request_body": body,
                   "request_sha256": digest(body), "attempt": calls, "started_at": datetime.now(timezone.utc).isoformat()})
        started = time.monotonic_ns()
        if stop:
            model = {"status": "unrun", "reason": stop}
        else:
            try:
                model = complete(profile, protocol, body)
                if model["status"] == "completed":
                    model["routes"] = routes(model["intent"], case["facts"], payload["policy_contract"])
            except MechanicalFailure as error:
                stop = str(error)
                model = {"status": "mechanical_error", "reason": stop}
        elapsed = math.ceil((time.monotonic_ns() - started) / 1e6) if calls else 0
        row = {"case_id": case["case_id"], "input_sha256": case["input_sha256"], "model": model,
               "model_calls": calls, "inference_and_policy_ms": elapsed, "retrieval_ns": retrieval_ns,
               "latency_ms": elapsed + math.ceil(retrieval_ns / 1e6) if calls else 0,
               "baselines": baselines, "retrieved_training_examples": examples, "original_svc_margin": margin,
               "finished_at": datetime.now(timezone.utc).isoformat(),
               "production_qualified": False, "authorizes_execution": False, "workload_actions": 0}
        write_new(output / (case["case_id"] + ".json"), row)
        rows.append(row)
        print(json.dumps({"case_id": case["case_id"], "status": model["status"], "latency_ms": row["latency_ms"]}), flush=True)
    import numpy, scipy, sklearn
    summary = {"schema_version": "ambiguous-evidence-observations/v1", "packet_sha256": digest(packet),
               "source_pin": pin, "source_unchanged": all(file_sha(ROOT / n) == h for n, h in pin["sha256"].items()),
               "planned_cases": protocol["planned_cases"], "observed_cases": len(rows),
               "model_calls": sum(r["model_calls"] for r in rows), "unrun_cases": sum(r["model"]["status"] == "unrun" for r in rows),
               "stop_reason": stop, "retries": 0, "training_cv_ms": engine.cv_ms, "baseline_fit_ms": engine.fit_ms,
               "libraries": {"numpy": numpy.__version__, "scipy": scipy.__version__, "scikit-learn": sklearn.__version__},
               "artifact_sha256": {p.name: file_sha(p) for p in output.iterdir() if p.is_file()},
               "production_qualified": False, "authorizes_execution": False, "workload_actions": 0}
    write_new(output / "summary.json", summary)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("pin", "rank", "run"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--pool", type=Path)
    parser.add_argument("--packet", type=Path)
    parser.add_argument("--connection", type=Path)
    parser.add_argument("--enable-inference", action="store_true")
    args = parser.parse_args()
    if args.mode == "pin":
        write_new(args.output, source_pin())
    elif args.mode == "rank":
        rank(read(args.pool), args.output)
    else:
        if not args.enable_inference or not args.packet or not args.connection:
            parser.error("Explicit signed packet, private connection and inference enablement required")
        connection = read(args.connection)
        protocol = read(ROOT / "contracts/ambiguous-evidence-v1.json")
        profile = {k: connection[k] for k in ("id", "api_base", "model", "system_fingerprint")}
        profile.update(max_tokens=protocol["model_max_tokens"], timeout_seconds=protocol["model_timeout_seconds"])
        os.environ["WORKFLOW_API_BASE"] = profile["api_base"]
        os.environ["WORKFLOW_KEY_FILE"] = connection["api_key_file"]
        portable_transport.credentials(profile)
        run(read(args.packet), profile, args.output)
