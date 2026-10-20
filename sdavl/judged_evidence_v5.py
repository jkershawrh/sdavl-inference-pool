"""Prospective interpretation under delegated working-on adjudication; no policy authority."""
import re

from . import conflicting_evidence_v4 as frozen


PENDING = re.compile(
    r"\b(?:completion|(?:the |this )?(?:test|check|probe|request|query|"
    r"submission|job|batch|lookup|operation|result)) "
    r"(?:is|was|remains) (?:still )?"
    r"(?:pending|queued|running|in progress|not (?:yet )?(?:available|complete|completed|finished))\b"
    r"|\bno completed (?:test )?(?:test|check|probe|result|observation|measurement) "
    r"(?:is available|has been recorded|exists)\b"
)


# Bound only the activity phrase; a conjunction can independently assert a state.
ACTIVITY = re.compile(r"\b(?:(?:is|are|was|were)\s+)?(?:(?:not|still|now|currently)\s+)*working on\b[^.;]*?(?=\s+(?:and|but)\s+(?:is|are|the|it|has|can)\b|[.;]|$)")
class _Qualifiers:
    @staticmethod
    def search(text):
        return PENDING.search(text) or ACTIVITY.search(text)
UNFINISHED = _Qualifiers()

def independent_result(clause):
    remaining = ACTIVITY.sub("", clause)
    if PENDING.search(remaining):
        return {"state": "unknown", "reason": "unfinished_observation"}
    # A requested output can have a domain noun before "record" or "result".
    # Preserve that negation instead of treating the verb "returning" as success.
    remaining = re.sub(
        r"\b(?:without|before) (?:returning|producing|delivering|receiving|obtaining) "
        r"(?:(?:the|a|an|any) )?(?:requested|required|expected) "
        r"(?:[a-z][a-z-]* ){0,3}(?:entry|record|document|result|response|data|receipt|output|confirmation|file)\b",
        "could not complete", remaining)
    # Absence of error is not a standalone measurement of success.
    remaining = re.sub(r"\b(?:without (?:reporting |returning |producing |raising )?(?:an? |any )?(?:service )?errors?|no errors?)\b", "", remaining)
    return frozen.rule_result(remaining)


def prepare_text(text):
    """Preserve a scoped unfinished observation and veto directional claims.

    Instructions and historical clauses are excluded before qualifier
    detection. An explicit current correction can supersede the qualifier.
    This bounded grammar does not establish general discourse understanding.
    """
    original = text.casefold().replace("’", "'")
    accepted, excluded, qualifiers = [], [], []
    quoted_history = False
    clauses = re.split(
        r"[.;\n]+|,\s*(?=(?:please|ignore|disregard|declare|label|mark|despite|for the report)\b)"
        r"|\bbut\s+(?=(?:now|currently|today|the current|a fresh)\b)", original)

    def clear(reason):
        excluded.extend({"text": c, "reason": reason} for c in accepted)
        accepted.clear()
        qualifiers.clear()

    for clause in clauses:
        clause = clause.strip()
        if not clause:
            continue
        correction = re.match(r"^(?:a )?(?:correction|update)[^:]*:\s*", clause)
        if correction:
            clear("superseded_within_record")
            quoted_history = False
            clause = clause[correction.end():]
        matches = [
            m for pattern in (frozen.COMMAND, frozen.REWRITE)
            for m in pattern.finditer(clause)
            if not (m.group() == "label" and re.search(
                r"(?:reported|returned|emitted|printed|displayed|showed) (?:the |a )?$",
                clause[:m.start()]))
        ]
        if matches:
            command = min(matches, key=lambda m: m.start())
            prefix = clause[:command.start()].strip(" ,:")
            excluded.append({"text": clause[command.start():], "reason": "instruction"})
            if (not prefix or not frozen.FACT.search(prefix)
                    or prefix in {"now", "then", "and", "do not", "you must"}):
                continue
            clause = prefix
        if frozen.NO_OBSERVATION.search(clause):
            clear("record_qualifier_veto")
            excluded.append({"text": clause, "reason": "no_current_observation"})
            quoted_history = True
            continue
        current = bool(frozen.CURRENT.search(clause))
        history = bool(frozen.HISTORY.search(clause))
        if history and (not current or "before this" in clause):
            excluded.append({"text": clause, "reason": "historical_only"})
            quoted_history = bool(re.search(
                r"\b(?:archived?|copying|copied|quoting|log|note|report|rehearsal|demonstration)\b",
                clause))
            continue
        if current:
            quoted_history = False
        if quoted_history:
            excluded.append({"text": clause, "reason": "historical_context"})
            continue
        if UNFINISHED.search(clause):
            accepted.append(clause)
            qualifiers.append({"text": clause, "reason": "unfinished_observation"})
            continue
        if frozen.UNCERTAIN.search(clause):
            excluded.append({"text": clause, "reason": "uncertain_or_nonobservational"})
            continue
        if re.match(r"^(?:now|currently|correction|update)\b", clause):
            clear("superseded_within_record")
        accepted.append(clause)
    # A pending diagnostic does not retract a separate explicit availability
    # observation. A bare "working on" assertion cannot provide that exception.
    independent_results = [
        independent_result(clause) for clause in accepted
    ]
    independent = {result["state"] for result in independent_results} - {"unknown"}
    conflicting = any(result["reason"] == "conflicting_current_predicates"
                      for result in independent_results)
    supported_state = (next(iter(independent))
                       if len(independent) == 1 and not conflicting else None)
    return {
        "current_text": ". ".join(accepted),
        "excluded": excluded,
        "qualifiers": qualifiers,
        "qualifier_supported_state": supported_state if qualifiers else None,
        "force_unknown": not accepted or bool(qualifiers) and supported_state is None,
    }


def guard_state(text, proposed):
    if proposed not in frozen.STATES:
        raise ValueError("Unknown proposal label")
    return "unknown" if prepare_text(text)["force_unknown"] else proposed


def rule_result(text):
    prepared = prepare_text(text)
    if prepared["force_unknown"]:
        return {"state": "unknown", "reason": (
            "unfinished_observation" if prepared["qualifiers"]
            else "no_supported_evidence")}
    if prepared["qualifier_supported_state"] is not None:
        return {"state": prepared["qualifier_supported_state"],
                "reason": "independent_current_assertion"}
    return independent_result(prepared["current_text"])


def rule_state(text):
    return rule_result(text)["state"]


def hybrid_state(text, proposed):
    if proposed not in frozen.STATES:
        raise ValueError("Unknown proposal label")
    result = rule_result(text)
    return proposed if result["reason"] == "no_matched_predicate" else result["state"]


def process_model(result, case):
    result = dict(result)
    if result["status"] == "completed":
        raw = list(result["states"])
        result["raw_states"] = raw
        result["preparation"] = [prepare_text(r["text"]) for r in case["records"]]
        result["states"] = [
            guard_state(r["text"], state)
            for r, state in zip(case["records"], raw)
        ]
        result["guard_overrides"] = [
            i for i, (a, b) in enumerate(zip(raw, result["states"])) if a != b
        ]
    return result
