# Interpretation grammar v3 evidence

Retained RED/GREEN evidence for the forward-frozen v3 hedge-coverage grammar
(`sdavl/cascade_interpretation_v3.py`), the reviewed source for the next cascade
iteration. The [record](record.json) states the finding, hypothesis, falsifier,
contract, TDD commands and the measured-binding boundary.

The finding: the measured `sdavl.cascade_interpretation_v2` grammar misses the
hedge words **maybe**, **possibly** and **hopefully**, so a hedged record such
as "maybe the service is up" was promoted to `up` — verified live against the
frozen module before authoring the probes. The measured sources stay
byte-identical under the retained cascade-selective-v2 iteration pin; v3 changes
only the three hedge words (with explicit pattern literals replacing v2's
cross-module string surgery) and is bound by no measurement until a
preregistered v3 protocol and run exist.

No artifact here authorizes execution or qualifies production.
