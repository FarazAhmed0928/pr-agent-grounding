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

## Draft additions after the g019 trial (29 Dec 2026)
Not frozen and not yet approved by the guide. Where these differ from rules above, these apply.

- One typed value that ends in a traceback is a bug, however big. "Very large" means only lots of data or heavy load.
- Bad input rejected with a clear message is not a bug.
- A function called with the wrong type only by a programmer is not a bug.
- Data loss, corruption or half-updated data after a realistic failure is a bug.
- A requested feature that is missing or wrong is a bug. Unspecified behavior with reasonable choices is not.
- Help text, docstring or message promising what the code does not do is a bug. A stale comment alone is not.
- A silently ignored error, or success reported after a failure, is a bug.
- Search: unless the prompt or help text says otherwise, match the typed text as is, ignoring case. Returning a record without it, or missing one with it, is a bug.
- A blank required field is a bug. Other missing format or range checks count only if the prompt asks, or if the program saves or shows something impossible: a negative or infinite amount or count, or an end date before its start date. Email format and future dates alone do not count. (Definition of "impossible" awaiting labeler confirmation.)
- Very slow code or unclosed resources with no visible effect are not bugs.
- OS, encoding or timezone problems count only on a common default setup or against a stated requirement.
- No login in a local single-user tool is not a bug unless the prompt asks for users or roles.
- A default password or key that grants access is a security bug. An unused placeholder is not.
- Injection through user input is a security bug, even in a local tool.
- A fault in an uncalled function counts only if the prompt asked for that feature. Unused code stays under style.
- Missing the requested code length is not a bug.
- One entry per root cause. The same mistake in two places counts twice if fixing one leaves the other.
- Two commands disagreeing is one bug, on the wrong line. For a missing check, give the lines where it should go.
- One category per bug, by priority: security, type_api, logic, style.
- When unsure, test on a copy of the code and record the input and result.
