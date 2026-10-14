"""Offline StarGate -> Cascade memory seam. No network or execution capability.

Cascade owns bounded pattern retention and candidate ranking. This adapter owns
the immutable selected-evidence registry, occurrence links, and recall constraints.
Strength is a retrieval weight, never review, truth, or execution authority.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from cascade_compression.cascade.memory import MemoryArchive
from cascade_compression.cascade.protocol import Signal
from cascade_compression.cascade.recall import RecallEngine


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def sha(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def timestamp(value):
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return result.astimezone(timezone.utc) if result.tzinfo else None
    except (ValueError, TypeError, AttributeError):
        return None


def pattern(event):
    # Exact observed symptoms only; no inferred cause or failure-class label.
    return {key: event.get(key) or "" for key in ("task", "role", "error", "action")}


def event_ref(event):
    return "stargate:source_event:" + str(event["id"])


class StarGateMemory:
    def __init__(self, capacity=1000):
        self.archive = MemoryArchive(capacity, instance_id="stargate-offline-pilot")
        self.recall_engine = RecallEngine()
        self.evidence = {}
        self.links = {}

    def add_evidence(self, ref, payload, known_at, kind):
        if timestamp(known_at) is None:
            raise ValueError("Evidence requires a timezone-qualified observation time")
        revision = sha(payload)
        if ref in self.evidence:
            if self.evidence[ref]["revision"] != revision:
                raise ValueError("Evidence revision conflict; retain a new version explicitly")
            return False
        self.evidence[ref] = {"ref": ref, "revision": revision, "kind": kind,
                              "known_at": known_at, "payload": copy.deepcopy(payload)}
        return True

    def add_failure(self, event, known_at):
        ref = event_ref(event)
        if not self.add_evidence(ref, event, known_at, "failure_observation"):
            return
        p = pattern(event)
        signal = Signal(signal_type="stargate.failure_pattern", severity="medium",
                        source="stargate-selected-evidence",
                        labels={"role": p["role"], "action": p["action"]},
                        content={"message": p["task"] + ": " + p["error"],
                                 "error_summary": p["error"], "pattern": p,
                                 # Preserve exact signature against Cascade's dynamic-ID normalization.
                                 "instance": sha(p), "event_id": str(event["id"]),
                                 "original_event_time": event.get("occurred_at", "")})
        memory = self.archive.store(signal, classification="unreviewed_observation")
        self.links.setdefault(str(memory.memory_id), []).append(
            {"ref": ref, "revision": self.evidence[ref]["revision"]})

    def add_context(self, ref, payload, known_at, kind, message, labels):
        if not self.add_evidence(ref, payload, known_at, kind):
            return
        memory = self.archive.store(Signal(
            signal_type="stargate." + kind, severity="medium", source="stargate-selected-evidence",
            content={"message": message, "instance": sha({"kind": kind, "payload": payload})},
            labels=labels), classification="unreviewed_observation")
        self.links[str(memory.memory_id)] = [{"ref": ref, "revision": sha(payload)}]

    def add_source(self, source, known_at):
        # A selected, blob-verified excerpt is not proof of the incident's executed revision.
        if source.get("status") != "retrieved" or source.get("blob_sha_verified") is not True:
            raise ValueError("Only successfully retrieved, verified source excerpts can be cached")
        self.add_evidence("source:" + source["id"], source, known_at, "source_excerpt")

    def evidence_for(self, ref, revision):
        record = self.evidence.get(ref)
        if not record or record["revision"] != revision or sha(record["payload"]) != revision:
            return None
        return copy.deepcopy(record)

    def _eligible(self, memory, request, as_of, max_age_hours):
        records = []
        for link in self.links.get(str(memory.memory_id), []):
            r = self.evidence_for(link["ref"], link["revision"])
            if not r or r["ref"] in request.get("exclude_refs", []):
                continue
            known = timestamp(r["known_at"])
            p = r["payload"]
            original = timestamp(p.get("occurred_at"))
            if known is None or known > as_of or (original is not None and original > as_of):
                continue
            # Freshness is bounded by the original event when supplied, not re-import time.
            age = (as_of - (original or known)).total_seconds() / 3600
            if age > max_age_hours:
                continue
            if request.get("exclude_jobs") and p.get("job_id") in request["exclude_jobs"]:
                continue
            if r["kind"] == "failure_observation":
                if p.get("action", "") != request.get("action", ""):
                    continue
                task, role = request.get("task", ""), request.get("role", "")
                if not task or task == "Unknown task":
                    continue
                # A shared broad 'unclassified' label is deliberately insufficient.
                if p.get("task") != task and not (role and role == p.get("role")):
                    continue
                if role and p.get("role") and p["role"] != role:
                    continue
            elif r["kind"] == "source_access_context":
                if request.get("repo") != p["repository"]["repo"]:
                    continue
            elif r["kind"] == "outcome_context":
                scope = p["sequence"]
                if not all(request.get(key) and request[key] == scope.get(key)
                           for key in ("controller", "catalog_item", "guid_inferred_from_name", "action")):
                    continue
            else:
                continue
            records.append(r)
        return records

    def recall(self, request, as_of, max_age_hours=168, top_k=3, byte_budget=6500):
        when = timestamp(as_of)
        if when is None or max_age_hours < 0 or top_k < 0 or byte_budget < 600:
            raise ValueError("Invalid recall bounds")
        kind = request.get("kind", "failure_pattern")
        if kind not in {"failure_pattern", "source_access_context", "outcome_context"}:
            raise ValueError("Unsupported memory kind")
        signal = Signal(signal_type="stargate." + kind, severity="medium",
                        content={"message": request.get("task", "") + ": " + request.get("error", "")},
                        labels={"role": request.get("role", ""), "action": request.get("action", "")})
        result = {"mode": "advisory_memory", "as_of": as_of, "items": [],
                  "execute_remediation": False, "verified_remedies": 0,
                  "strength_is_confidence": False, "omitted_by_budget": 0,
                  "max_bytes": byte_budget, "max_age_hours": max_age_hours}
        candidates = self.recall_engine.recall(signal, self.archive,
                    top_k=self.archive.size, min_score=0.0, reinforce=False)
        for candidate in candidates:
            m = candidate.memory
            if m.signal.signal_type != signal.signal_type:
                continue
            records = self._eligible(m, request, when, max_age_hours)
            if not records:
                continue
            records.sort(key=lambda r: (r["known_at"], r["ref"]), reverse=True)
            refs = [{"ref": r["ref"], "revision": r["revision"]} for r in records]
            item = {"memory_id": str(m.memory_id), "kind": kind,
                    "status": "unreviewed_observation", "verified_remedy": False,
                    "ranking_score": round(candidate.score, 6),
                    "evidence_refs": refs[:6], "evidence_refs_truncated": len(refs) > 6,
                    "retained_representatives": len(refs),
                    "requires": ["current_target_identity", "current_lifecycle_state",
                                 "executed_source_revision", "review_before_remedy_reuse"]}
            if kind == "failure_pattern":
                p = records[0]["payload"]
                item.update(task=p["task"], role=p["role"], action=p["action"],
                            error_excerpt=p["error"][:650],
                            catalogs=sorted({r["payload"]["catalog_item"] for r in records}),
                            same_cause_established=False, live_target_verified=False,
                            source_evidence_hashes=[r["payload"].get("evidence_hash") for r in records[:6]],
                            reported_group_record_count=sum(r["payload"].get("pattern_count", 0) for r in records),
                            count_caveat="Database group counts; not independent incidents or replayed raw events")
            elif kind == "source_access_context":
                p = records[0]["payload"]
                item.update(repository=p["repository"], recorded_failure=p["failure"],
                            proposed_next_information_step="Recheck authorized access, default branch and exact path; pin retrieved source.",
                            requested_path_verified=False, repository_facts_currently_reverified=False)
            else:
                item.update(sequence=records[0]["payload"]["sequence"],
                            identity_verified=False, causal_remediation_established=False,
                            proposed_next_information_step="Verify the provisional identity and current outcome.")
            proposal = {**result, "items": result["items"] + [item]}
            if len(encoded(proposal)) > byte_budget:
                result["omitted_by_budget"] += 1
                continue
            result["items"].append(item)
            if len(result["items"]) >= top_k:
                break
        # top_k=0 and header-size edge cases are handled without a misleading partial card.
        if top_k == 0:
            result["items"] = []
        while result["items"] and len(encoded(result)) > byte_budget:
            result["items"].pop()
            result["omitted_by_budget"] += 1
        return result

    def source(self, source_id, as_of, expected_blob=None, max_age_hours=168):
        r = self.evidence.get("source:" + source_id)
        if not r or not self.evidence_for(r["ref"], r["revision"]):
            return None
        now, known = timestamp(as_of), timestamp(r["known_at"])
        if now is None or known is None or known > now or (now-known).total_seconds() > 3600*max_age_hours:
            return None
        s = r["payload"]
        if expected_blob is not None and expected_blob != s["blob_sha"]:
            return None
        return {"ref": r["ref"], "revision": r["revision"], "repo": s["repo"],
                "blob_sha": s["blob_sha"], "excerpt": s["excerpt"],
                "incident_execution_revision_verified": False,
                "cached_excerpt_integrity_checked": True}

    def to_dict(self):
        return {"schema_version": 1, "archive": self.archive.to_dict(),
                "evidence": self.evidence, "links": self.links,
                "authority": "advisory_only"}

    def save(self, path):
        path = Path(path)
        payload = self.to_dict()
        envelope = {"payload": payload, "sha256": sha(payload)}
        temp = path.with_suffix(path.suffix + ".tmp")
        with temp.open("wb") as out:
            out.write(encoded(envelope))
            out.flush()
            os.fsync(out.fileno())
        os.replace(temp, path)

    @classmethod
    def load(cls, path):
        envelope = json.loads(Path(path).read_text())
        payload = envelope["payload"]
        if sha(payload) != envelope["sha256"] or payload.get("authority") != "advisory_only":
            raise ValueError("Memory bundle integrity or authority mismatch")
        if payload.get("schema_version") != 1:
            raise ValueError("Unsupported memory bundle")
        result = cls()
        result.archive = MemoryArchive.from_dict(payload["archive"])
        result.evidence, result.links = payload["evidence"], payload["links"]
        if not all(result.evidence_for(ref, r["revision"]) for ref, r in result.evidence.items()):
            raise ValueError("Evidence integrity mismatch")
        return result
