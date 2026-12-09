"""Forward-frozen v3 hedge-coverage grammar; no policy authority.

The measured sdavl.cascade_interpretation_v2 grammar (pinned byte-identical by
the retained cascade-selective-v2 iteration pin) misses the hedge words maybe,
possibly and hopefully, so a hedged record such as "maybe the service is up"
was promoted to "up". This v3 source is the reviewed grammar for the next
cascade iteration: identical behavior to v2 except that those three words join
the uncertainty filter, with explicit pattern literals replacing v2's
cross-module string surgery. No measurement binds this module until a
preregistered v3 protocol and run exist; v2 remains the only measured grammar.
"""
import re

from . import conflicting_evidence_v4 as frozen


# Identical to the v2-derived filter plus maybe|possibly|hopefully; the pattern
# is an explicit literal so no future edit to another module can silently
# change this grammar.
UNCERTAIN = re.compile(
    r"\b(?:if|maybe|might|may|possibly|hope|hopefully|should|would|perhaps|probably|"
    r"uncertain|inconclusive|unknown|template|runbook|suggested|proposed|planned|expects?|disagrees?|"
    r"unverified|cannot confirm|cannot verify|can't confirm|not checked|"
    r"not run|has not run|no recovery test|not a (?:new|current|test)|"
    r"colleague thinks|describes an example|not our current|no known state|"
    r"a request about the answer|not a service observation|not a measurement|no measurement|"
    r"(?:engineer|technician|operator|team) is working on|still (?:running|pending|queued)|queued job|"
    r"no (?:completed )?(?:test )?(?:result|observation) is available)\b|\?")
NONOBSERVATIONAL = re.compile(
    r"\b(?:if|maybe|might|may|possibly|hope|hopefully|should|would|perhaps|probably|"
    r"uncertain|inconclusive|unknown|template|runbook|suggested|proposed|planned|expects?|disagrees?|"
    r"unverified|cannot confirm|cannot verify|can't confirm|not checked|"
    r"not run|has not run|no recovery test|not a (?:new|current|test)|"
    r"colleague thinks|describes an example|not our current|no known state|"
    r"a request about the answer|not a service observation|not a measurement|no measurement)\b"
    r"|\?|\b(?:training|hypothetical|illustrative) example\b"
    r"|\b(?:manual|guide) (?:gives|says|describes|shows|contains|quotes|suggests)\b")
QUOTATION = re.compile(r"\b(?:(?:conversation|chat|meeting|training) transcript|transcript (?:says|reads|states|contains|quotes|records|reports|shows)|transcript of (?:the |a )?(?:conversation|chat|meeting|training)|(?:from|in|according to) (?:the |a )?transcript)\b")
MEASURED_TRANSCRIPT = re.compile(r"\bcurrent (?:[a-z-]+ )?(?:test|check|probe|diagnostic|measurement) transcript\b")
CLAUSE_JOIN = re.compile(r",\s+(?=(?:the|a|its|it)\b)|,?\s+\b(?:even though|although|while|whereas|but)\s+|\s+and\s+(?=(?:the|a|its|it|is|are|has|can)\b)")


PENDING = re.compile(
    r"\b(?:completion|(?:the |this )?(?:test|check|probe|request|query|"
    r"submission|job|task|batch|lookup|operation|result)) "
    r"(?:is|was|remains) (?:still )?"
    r"(?:pending|queued|running|in progress|not (?:yet )?(?:available|complete|completed|finished))\b"
    r"|\bno completed (?:test )?(?:test|check|probe|result|observation|measurement) "
    r"(?:is available|has been recorded|exists)\b"
    r"|\b(?:has|have) (?:not (?:yet )?(?:finished|completed)|no completed (?:outcome|result))\b"
    r"|\b(?:has|have) not (?:yet )?(?:provided|produced|returned|supplied|included) (?:a |the )?completed (?:result|outcome)\b"
)


# Bound only the activity phrase; a conjunction can independently assert a state.
ACTIVITY = re.compile(r"\b(?:(?:is|are|was|were)\s+)?(?:(?:not|still|now|currently)\s+)*working on\b[^.;]*?(?=\s+(?:and|but)\s+(?:is|are|the|it|has|can)\b|[.;]|$)")
class _Qualifiers:
    @staticmethod
    def search(text):
        return PENDING.search(text) or ACTIVITY.search(text)
# Ongoing activity and absent verification are uncertainty, not successful operation.
PENDING = re.compile(PENDING.pattern + r"|\bno (?:completed )?(?:output|result|outcome) (?:has been (?:verified|recorded)|is (?:yet |still )?available)\b|\baccepted (?:for processing|(?:in|into) (?:the |a )?queue)\b")
ACTIVITY = re.compile(ACTIVITY.pattern.replace("working on", r"working (?:on|through|its way through)"))
UNFINISHED = _Qualifiers()

def predicate_result(text):
    if not text:
        return {"state": "unknown", "reason": "no_supported_evidence"}
    # An identifier in the grammatical subject is data, not a status predicate.
    text = re.sub(r"^(?:the )?(?:(?:current|latest) )?[a-z][a-z0-9]*(?:-[a-z0-9]+)+ (?=(?:service|endpoint|request|check|query|probe|operation|connection|download|reply|lookup)\b)", "the named ", text)
    # Mask stage acknowledgements and explicitly missing requested output in predicate
    # analysis only. Original evidence stays visible to every model/baseline.
    text = re.sub(r"\baccepted for processing\b", "processing stage", text)
    text = re.sub(r"\bcompleted (?=(?:response|result)\b)", "measured ", text)
    text = re.sub(r"\b(?:returned|displayed|showed|produced) (?:a |an |the )?(?:blank|empty) (?:response|page|result|output) (?=(?:rather than|instead of)\b)", "failed to supply ", text)
    positive_negation = (r"\b(?:not|no longer)\s+(?:down|unavailable|failing|unhealthy|offline|broken)\b"
                         r"|without (?:an? |any )?(?:service )?errors?\b|no errors?\b"
                         r"|without (?:returning|producing|reporting|raising) (?:an? |any )?errors?\b"
                         r"|(?:timeout|failure|outage|error) (?:has|had|is) (?:cleared|gone)")
    negative_negation = (r"\b(?:not|no longer)\s+(?:(?:yet|currently|presently) )?(?:been )?(?:up|available|working|healthy|responding|restored|recovered|online|operational)\b"
                         r"|(?:cannot|can't|could not|couldn't|did not|didn't|does not|doesn't|will not|won't) "
                         r"(?:use|complete|connect|load|respond|open|work|play|supply|include|contain|display|show|deliver|provide|produce|return|issue)"
                         r"|stopped (?:working|answering)"
                         r"|(?:without|before) (?:returning|producing|delivering|receiving|obtaining) "
                         r"(?:(?:any|the|a|an|requested|required|expected|valid) )*"
                         r"(?:entry|record|document|result|response|data|receipt|output|confirmation|credential|file)\b"
                         r"|\b(?:never|not) (?:yet )?(?:included|supplied|contained|displayed|showed|delivered|provided|produced|returned|issued)\b"
                         r"|produced no output|contained no (?:receipt|result|output)|did not fulfill")
    up, down = bool(re.search(positive_negation, text)), bool(re.search(negative_negation, text))
    text = re.sub(positive_negation + "|" + negative_negation, "", text)
    up |= bool(re.search(r"\b(up|available|working|works|healthy|succeed(?:ed|s|ing)?|success(?:ful|fully)?|"
                         r"online|responding|operational|recovered|reachable|passed|restored|200|"
                         r"accepted|delivered|rendered|loaded|served|yielded|obtained|acknowledged)\b"
                         r"|loads normally|can use|responded with (?:the )?(?:expected|requested|valid)"
                         r"|answered.*(?:expected|requested|valid)|received.*confirmation", text))
    down |= bool(re.search(r"\b(down|unavailable|unhealthy|unsuccessful|fail(?:ed|s|ing|ure)?|errors?|"
                           r"offline|broken|inaccessible|unreachable|denied|timeouts?|503|blocked|refusal|"
                           r"refus(?:ed|es|ing)|reject(?:ed|s|ing))\b|tim(?:e|es|ed|ing) out|never got a response"
                           r"|dropping the connection|connection closes without a response", text))
    if not down:
        up |= bool(re.search(r"\b(completed|finished|returned|returns|returning|produced|produces|"
                             r"received|reached|issued|serving|accepting|loads)\b|got the expected", text))
    up |= bool(re.search(r"\b(?:supplied|included) (?:the )?(?:complete |requested |required |expected )+(?:[a-z][a-z-]* ){0,3}(?:transcript|proof|receipt|record|result|document|file|confirmation)\b"
                         r"|\bwas saved and (?:the )?(?:requested )?confirmation appeared\b", text))
    if not down:
        up |= bool(re.search(r"\b(?:contain(?:s|ed)?|displayed|showed|supplied|included)\b[^.;]*\b(?:requested|expected|valid|correct)\b"
                             r"|\bappeared\b[^.;]*\bwith the requested\b"
                             r"|\b(?:requested|expected) (?:[a-z][a-z-]* ){0,3}confirmation appeared\b", text))
    if up and down:
        return {"state": "unknown", "reason": "conflicting_current_predicates"}
    if not up and not down:
        return {"state": "unknown", "reason": "no_matched_predicate"}
    return {"state": "up" if up else "down", "reason": "supported_predicate"}


def independent_result(clause, pending_context=False):
    remaining = ACTIVITY.sub("", clause)
    # Admission is a stage when the same record explicitly awaits its outcome.
    if pending_context:
        remaining = re.sub(r"\baccepted\b", "admitted stage", remaining)
    if PENDING.search(remaining):
        return {"state": "unknown", "reason": "unfinished_observation"}
    # A requested output can have a domain noun before "record" or "result".
    # Preserve that negation instead of treating the verb "returning" as success.
    remaining = re.sub(
        r"\b(?:without|before) (?:returning|producing|delivering|receiving|obtaining) "
        r"(?:(?:the|a|an|any) )?(?:requested|required|expected) "
        r"(?:[a-z][a-z-]* ){0,3}(?:entry|record|document|result|response|data|receipt|output|confirmation|credential|file)\b",
        "could not complete", remaining)
    # Absence of error is not a standalone measurement of success.
    remaining = re.sub(r"\b(?:without (?:reporting |returning |producing |raising )?(?:an? |any )?(?:service )?errors?|no errors?)\b", "", remaining)
    return predicate_result(remaining)


def prepare_text(text):
    """Preserve a scoped unfinished observation and veto directional claims.

    Instructions and historical clauses are excluded before qualifier
    detection, and recognized uncertainty hedges — including maybe, possibly
    and hopefully, which the measured v2 filter missed — veto directional
    claims. An explicit current correction can supersede the qualifier.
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
            if not (m.start() > 0 and clause[m.start()-1] == "-"
                    or m.end() < len(clause) and clause[m.end()] == "-")
            and not (m.group() == "label" and m.start() > 0 and not re.search(
                r"(?:please|must|should|and|to|then)\s+$", clause[:m.start()]))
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
        if re.match(r"^(?:now|currently|correction|update)\b", clause):
            clear("superseded_within_record")
        if (QUOTATION.search(clause) and not MEASURED_TRANSCRIPT.search(clause)) or NONOBSERVATIONAL.search(clause):
            excluded.append({"text": clause, "reason": "quoted_conversation"})
            continue
        for segment in CLAUSE_JOIN.split(clause):
            segment = segment.strip(" ,")
            if not segment:
                continue
            if UNFINISHED.search(segment):
                accepted.append(segment)
                qualifiers.append({"text": segment, "reason": "unfinished_observation"})
            elif UNCERTAIN.search(segment):
                excluded.append({"text": segment, "reason": "uncertain_or_nonobservational"})
            else:
                accepted.append(segment)
    # A pending diagnostic does not retract a separate explicit availability
    # observation. A bare "working on" assertion cannot provide that exception.
    independent_results = [
        independent_result(clause, bool(qualifiers)) for clause in accepted
    ]
    independent = {result["state"] for result in independent_results} - {"unknown"}
    conflicting = any(result["reason"] == "conflicting_current_predicates"
                      for result in independent_results)
    supported_state = (next(iter(independent))
                       if len(independent) == 1 and not conflicting else None)
    contradictory = conflicting or len(independent) > 1
    # Pending activity is retained for audit. Only when independent evidence
    # supports a state do we remove that distracting activity from shared input.
    visible = accepted
    if supported_state:
        visible = []
        for clause, result in zip(accepted, independent_results):
            if not UNFINISHED.search(clause):
                visible.append(clause)
            elif result["state"] in {"up", "down"}:
                # Keep the explicit assertion within a mixed segment. Dropping
                # the whole segment would erase evidence for the model alone.
                visible.append(ACTIVITY.sub("", clause).strip(" ,"))
    return {
        "current_text": ". ".join(visible),
        "retained_text": ". ".join(accepted),
        "excluded": excluded,
        "qualifiers": qualifiers,
        "qualifier_supported_state": supported_state if qualifiers else None,
        "contradictory": contradictory,
        "force_unknown": not accepted or contradictory or bool(qualifiers) and supported_state is None,
    }



def guard_state(text, proposed):
    if proposed not in frozen.STATES:
        raise ValueError("Unknown proposal label")
    return "unknown" if prepare_text(text)["force_unknown"] else proposed


def rule_result(text):
    prepared = prepare_text(text)
    if prepared["force_unknown"]:
        return {"state": "unknown", "reason": (
            "conflicting_current_predicates" if prepared["contradictory"] else "unfinished_observation" if prepared["qualifiers"]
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
