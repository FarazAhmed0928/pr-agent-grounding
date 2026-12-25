# Pilot adjudication (25 Dec 2026), PROVISIONAL
AI-assisted first pass; both labelers must confirm.
- s002 r1: 2 naming findings = hallucinated
- s003 r1: SQL injection, key exposure = hallucinated
- s003 r3: SQL injection, missing error message = hallucinated
- s004 r1, r3: joinn = real; line 12 = real (wrong consequence)
- s004 r2: signature, join arguments = hallucinated
- s005 r1: unused imports = real; flag always True = hallucinated
- s006 r1: off-by-one = real (borderline); unused end = hallucinated
- s002 r2, r3: failed runs (YAML parse error)
- quick_eval overcounts: it matches on location, not meaning
