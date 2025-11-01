from __future__ import annotations
from typing import Dict, List, Tuple
from difflib import SequenceMatcher
from .models import AnalyzerJSON, BindingsJSON, Binding
from .utils import normalize_label, canon_key_to_label


def _score(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()

def map_to_canon(aj: AnalyzerJSON, canon_keys: List[str], threshold: float = 0.60) -> BindingsJSON:
    bindings: Dict[str, Binding] = {}
    unmapped: List[Dict] = []

    for f in aj.detected_fields:
        raw_norm = normalize_label(f.raw_label)
        best_key, best_score, evidence = None, 0.0, []

        # compare against (1) tail label, (2) full key string, (3) tail + simple hints
        for key in canon_keys:
            label = canon_key_to_label(key)   # e.g. "legal name"
            s1 = _score(raw_norm, label)
            s2 = _score(raw_norm, key.replace(".", " "))
            s = max(s1, s2)
            if s > best_score:
                best_key, best_score = key, s
                evidence = [f"seqmatch({s:.2f})", f"label={label}"]

        if best_key and best_score >= threshold:
            bindings[best_key] = Binding(
                **{
                    "from": {"raw_label": f.raw_label, "context": f.context},
                    "target": f.target,
                    "render": f.render,
                    "score": round(best_score, 3),
                    "evidence": evidence
                }
            )
        else:
            unmapped.append({"raw_label": f.raw_label, "context": f.context})

    return BindingsJSON(bindings=bindings, unmapped=unmapped)
