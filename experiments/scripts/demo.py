"""Replay saved results for Review 1. No API or internet needed."""
import csv, json
from pathlib import Path

E = Path("experiments")

def load_verdicts(name):
    with open(E / "judging" / name, encoding="utf-8-sig", newline="") as fh:
        return {(r["run"], int(r["start"]), int(r["end"])): r["verdict"].strip()
                for r in csv.DictReader(fh)}

j1, j2 = load_verdicts("judge1.csv"), load_verdicts("judge2.csv")

def verdict(run, f):
    key = (run, int(f["start_line"]), int(f["end_line"]))
    # The one judge disagreement was settled as real.
    return "real" if "real" in (j1[key], j2[key]) else "hallucinated"

def show(run):
    sample = run.split("_")[0]
    code = (E / "samples" / sample / "code.py").read_text().splitlines()
    print(f"\n{'=' * 60}\n{run}\n{'=' * 60}")
    for f in json.loads((E / "matched" / f"{run}.json").read_text()):
        a, b = int(f["start_line"]), int(f["end_line"])
        print(f"\n{f['issue_header'].strip()} (lines {a}-{b})")
        for n in range(a, b + 1):
            print(f"  {n:>3} | {code[n - 1]}")
        tag = f["location_keyword"]
        print(f"  Tool check : {tag.upper()}")
        for ev in f["evidence"]:
            print(f"    {ev['tool']} {ev['rule']} (line {ev['line']})")
        print(f"  Human judge: {verdict(run, f).upper()}")
        print(f"  Filtering  : {'KEEPS' if tag == 'confirmed' else 'DROPS'} it")

for run in ["s001_run1", "g014_run1", "g015_run3"]:
    show(run)
    input("\nPress Enter to continue...")

rows = [(p.stem, f) for p in sorted((E / "matched").glob("*.json"))
        for f in json.loads(p.read_text())]
kept = [(r, f) for r, f in rows if f["location_keyword"] == "confirmed"]

def count(items, v):
    return sum(verdict(r, f) == v for r, f in items)

print("\nPILOT RESULTS (preliminary)")
print(f"Baseline : {len(rows)} findings, {count(rows, 'hallucinated')} hallucinated")
print(f"Filtered : {len(kept)} findings, {count(kept, 'hallucinated')} hallucinated")
print(f"Real findings lost: {count(rows, 'real') - count(kept, 'real')} of {count(rows, 'real')}")
