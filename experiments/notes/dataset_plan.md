# Dataset plan v1 (guide approved 60 samples and injected bugs)

## Mix (short = 40-80 lines, large = 200-300 lines)
- Injected: 30 (20 short with 2 bugs, 10 large with 3 bugs) = 70 bugs
- Clean: 15 (short)
- Natural, unedited: 15 (5 short, 10 large)
- g001-g018 and s001-s006: development only

## Injected bug types (about equal per category)
- security: SQL/command injection, path traversal, hardcoded secret,
  unsafe deserialization, weak password hashing, missing authorization
- type_api: wrong argument, nonexistent method, wrong type,
  wrong return value, misused library call
- style: unused import or variable, naming, comparison to True/None
- logic: off-by-one, mutable default, wrong condition,
  unhandled empty input, state not updated

## Rules
- No giveaway names or comments. Each bug has a test showing it.
- Natural and injected results are reported separately.

## AI-assisted judging (approved only if it matches humans first)
- Two humans judge a random 100 findings; AI judges them blind.
- Use AI for the rest only if kappa with the agreed human
  verdicts is at least 0.80.
