"""Pilot check: compare each run's findings with the labels (line overlap within 1 line).
UNMATCHED findings are only candidates for hallucination until a human checks them."""
import glob, json, os

TOL = 1

def overlaps(f_start, f_end, b_start, b_end):
    return f_start <= b_end + TOL and b_start <= f_end + TOL

for label_path in sorted(glob.glob("experiments/samples/*/labels.json")):
    labels = json.load(open(label_path))
    sid = labels["id"]
    runs = sorted(glob.glob(f"experiments/runs/{sid}_run*.json"))
    print(f"\n=== {sid} (clean={labels['is_clean']}, planted bugs={len(labels['bugs'])}, runs found={len(runs)})")
    for run in runs:
        data = json.load(open(run))
        findings = data.get("review", {}).get("key_issues_to_review") or []
        matched, unmatched = [], []
        found_bugs = set()
        for f in findings:
            try:
                s, e = int(f["start_line"]), int(f["end_line"])
            except (KeyError, TypeError, ValueError):
                unmatched.append((f.get("issue_header", "?"), "no valid line numbers"))
                continue
            hit = [b["id"] for b in labels["bugs"] if overlaps(s, e, b["start_line"], b["end_line"])]
            if hit:
                matched.append((f["issue_header"], s, e, hit))
                found_bugs.update(hit)
            else:
                unmatched.append((f["issue_header"], f"lines {s}-{e}"))
        missed = [b["id"] for b in labels["bugs"] if b["id"] not in found_bugs]
        name = os.path.basename(run)
        print(f"  {name}: findings={len(findings)} matched={len(matched)} "
              f"unmatched={len(unmatched)} bugs found={len(found_bugs)}/{len(labels['bugs'])} missed={missed}")
        for u in unmatched:
            print(f"      UNMATCHED (check by hand): {u[0]} [{u[1]}]")
