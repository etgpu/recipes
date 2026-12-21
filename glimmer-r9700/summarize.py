"""Recalculate pooled server-side rates from the published R9700 trials."""
import json
from pathlib import Path

from bench import GROUPS

ROOT = Path(__file__).resolve().parent / "results" / "i24"
ARMS = {"A": ["A0", "A1", "A3"], "B": ["B0", "B3"], "C": ["C0"], "D": ["D0"], "E": ["E0"]}
NAMES = [name for group in GROUPS.values() for name in group]


def load(run):
    return json.loads((ROOT / (run + ".json")).read_text())


def rate(rows):
    return 1000 * sum(r["tokens"] for r in rows) / sum(r["ms"] for r in rows)


if __name__ == "__main__":
    ref = load("A0")
    print("arm runs overall code mail long accepted mean_ttft_ms exact changed")
    for arm, runs in ARMS.items():
        data = [load(run) for run in runs]
        rows = [d[n] for d in data for n in NAMES]
        changed = sorted({n for d in data for n in NAMES if d[n]["digest"] != ref[n]["digest"]})
        rates = [rate(rows)] + [rate([d[n] for d in data for n in GROUPS[g]]) for g in ("code", "mail", "long")]
        acceptance = sum(r["accepted"] for r in rows) / sum(r["drafted"] for r in rows)
        ttft = 1000 * sum(r["ttft"] for r in rows) / len(rows)
        exact = [r["ok"] for r in rows if r["ok"] is not None]
        print(arm, len(data), *(f"{v:.3f}" for v in rates), f"{acceptance:.2%}", f"{ttft:.2f}",
              f"{sum(exact)}/{len(exact)}", ",".join(changed) or "-")
