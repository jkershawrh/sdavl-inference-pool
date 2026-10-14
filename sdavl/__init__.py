"""Experimental SDAVL decision and candidate-memory contracts; no workload executor."""
import sys
from pathlib import Path

# The original proof-engine snapshot is deliberately pinned in vendor/.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'vendor'))
