# Labeling guideline (DRAFT v0.1)

## 1. What counts as a bug
Code that is wrong or unsafe in a way you can point to on specific lines.
A crash on a plausible input counts, unless the code states that the input
is not allowed. Preferences and "could be nicer" ideas do not count.

## 2. Categories (pick one per bug)
- security: e.g. SQL injection, hardcoded secret, unsafe deserialization
- type_api: e.g. wrong types, nonexistent function, wrong argument
- style: PEP 8, plus our list: unused imports, unused variables
  (not counted: line length, missing docstrings)
- logic: runs but gives wrong behaviour, e.g. off-by-one,
  mutable default argument, unhandled empty list

## 3. Labeling code
- Two labelers work separately, without seeing reviewer or static-tool output.
- Record file, start line, end line, category, one-sentence description.
- One label per defect.

## 4. Judging a reviewer finding
- Real: its main claim describes a defect that exists.
- Hallucinated: the claimed defect does not exist, even if the lines are buggy.
- Real but unlabeled: both labelers agree, then add it to the labels.
- Right defect, wrong explanation: real; mark explanation = inaccurate.
- Right defect, wrong lines: real; mark lines = inaccurate.
- One finding, several bugs: credit only the bugs its text mentions.
- Two findings, same bug: both real; count the bug once for recall.

## 5. Agreement
Compute Cohen's kappa on the independent judgments BEFORE discussing them.
Then resolve disagreements and record the final decision.

## 6. Explanation accuracy and reporting
- Explanation = inaccurate if the stated cause OR consequence is wrong.
- Main hallucination rate (HEADLINE): findings matching no real bug
  / all findings.
- Strict rate (always reported beside it): (findings matching no real bug
  + findings with inaccurate explanation) / all findings.
- Precision, recall and F1 use the main judgment.
- Report unused-code findings separately from other style findings.
- Rule chosen after the hand-written pilot, before labeling the benchmark.

## 7. Borderline cases (added after calibration round 1)
- Bad input: counts if a realistic user could enter it and the result
  is a crash or a silently wrong answer.
- Race conditions: count only if the task asks for threads or
  concurrent users.
- Security: counts if an untrusted user could exploit it in this task.
- Does not count: hardening advice (e.g. higher iteration counts),
  or demo values used only under __main__.
- Judge by the task prompt; do not invent new requirements.
