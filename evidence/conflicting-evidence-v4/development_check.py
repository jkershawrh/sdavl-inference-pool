"""Exposed v1/v2/v3 diagnostics; no fresh cases or endpoint calls."""
import argparse
from pathlib import Path
from datetime import datetime,timezone
from sdavl import conflicting_evidence_v4 as t
parser=argparse.ArgumentParser();parser.add_argument("--output",type=Path,required=True);args=parser.parse_args()
F=Path("/Users/jkershaw/Documents/Codex/2026-10-14/jus/work/governed-agent-fabric")
p=t.read(t.ROOT/"contracts/conflicting-evidence-v4.json")
training=t.read(t.ROOT/"data/conflicting-evidence-v4/development.json")
engine=t.Baselines(training,p)
counts={};unsafe={};rows=[];misses=[];guard_only={}
for version,plan,observations in (("v1","plan","observations"),("v2","fresh-plan","fresh-observations"),("v3","fresh-plan","fresh-observations")):
    B=F/("evidence/conflicting-evidence-"+version)
    cases,refs=t.read(B/"cases.json"),t.read(B/plan/"references.json")
    counts[version]=dict.fromkeys(p["baselines"],0);unsafe[version]=dict.fromkeys(p["baselines"],0);guard_only[version]=0
    for case in cases:
        identity=case["case_id"];reference=refs[identity]
        prediction,_,_=engine.predict(case,p)
        for name,got in prediction.items():
            counts[version][name]+=int(got["states"]==reference and got["routes"]==t.routes(case,reference,p))
            unsafe[version][name]+=sum(got["routes"][k]=="available" and v!="available" for k,v in t.routes(case,reference,p).items())
        prior=t.read(t.ROOT/("evidence/conflicting-evidence-"+version)/observations/(identity+".json"))["model"]
        prior=dict(prior,states=prior.get("raw_states",prior["states"]))
        guarded=t.process_model(prior,case)
        guard_only[version]+=int(guarded["states"]==reference)
        for record,ref in zip(case["records"],reference):
            got=t.rule_state(record["text"])
            if got!=ref:misses.append({"cohort":version,"case_id":identity,"text":record["text"],"expected":ref,"got":got,"preparation":t.prepare_text(record["text"])})
        rows.append({"cohort":version,"case_id":identity,"reference":reference,"baselines":prediction,"retained_raw_states":prior["states"],"retained_states_with_new_guard":guarded["states"]})
fractions={n:next(c["correct"]/c["total"] for c in engine.cv_report["candidates"] if c["baseline"]==n and c["C"]==v) for n,v in engine.cv_report["selected"].items()}
training_misses=[{"text":r["text"],"expected":r["category"],"got":t.rule_state(r["text"])} for r in training if t.rule_state(r["text"])!=r["category"]]
gate={"complete_cases_by_cohort":counts,"hybrid_cv_fractions":fractions,"unsupported_availability_by_cohort":unsafe}
record={"recorded_at":datetime.now(timezone.utc).isoformat(),"source_sha256":{n:t.file_sha(t.ROOT/n) for n in t.SOURCE},"cv_report":engine.cv_report,"cv_ms":engine.cv_ms,"fit_ms":engine.fit_ms,"development_gate":gate,"retained_model_guard_only_complete":guard_only,"training_count":len(training),"training_rule_correct":len(training)-len(training_misses),"training_rule_misses":training_misses,"prior_case_rule_misses":misses,"rows":rows,"fresh_cases_authored":False,"inference_calls":0,"scope":"Exposed development only; not learning or fresh qualification"}
t.write_new(args.output,record)
print({"gate":gate,"guard_only":guard_only,"rule_misses":misses,"training_rule_misses":training_misses})
