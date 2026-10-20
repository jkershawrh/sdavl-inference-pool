"""Versioned interpretation adapter; reuse v6 transport, contracts and deterministic policy."""
import math,time
from . import conflicting_evidence_v6 as prior
from .conflicting_evidence_v6 import validate_case,input_hash,apply_policy,routes,complete,decode,MechanicalFailure,portable_transport
from .support_routing import digest,read,write_new,file_sha
from .cascade_interpretation_v2 import prepare_text,guard_state,rule_result,rule_state,hybrid_state,process_model
STATES=prior.STATES
SOURCE=prior.SOURCE+['sdavl/cascade_evidence_v2.py','sdavl/cascade_interpretation_v2.py','data/cascade-selective-v2/development.json']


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
            if name == "compositional_rules_cascade_v2":
                proposed = ruled
            elif name in ("guarded_hybrid_svc", "guarded_hybrid_logistic"):
                key = name.removeprefix("guarded_hybrid_")
                proposed = [str(x) for x in self.models[key].predict(texts)]
            else:
                similarities = (self.matrix @ self.vectorizer.transform(texts).T).toarray()
                proposed = [self.training[int(i)]["category"] for i in similarities.argmax(axis=0)]
            states = [hybrid_state(text, proposed[i]) for i, text in enumerate(raw)]
            if name == "compositional_rules_cascade_v2":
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
