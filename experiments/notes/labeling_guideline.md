# Labeling guideline (DRAFT v0.2, 30 Dec 2026)
Not frozen and not yet approved by the guide. Revised after the g019 and g020 development trials.

## 1. What counts as a bug
Code that is wrong or unsafe in a way you can point to on specific lines. For logic and
type_api bugs, name a realistic input or action and the wrong thing that happens.
Preferences and "could be nicer" ideas do not count. Judge by the task prompt and do not
invent requirements, except where a rule below says otherwise.

Realistic input: something a user could plausibly do, such as entering nothing, zero, a
negative number, a duplicate, an unknown ID, a non-English name or a missing filename.

## 2. Categories
One category per bug. If two fit, take the first in this order:
- security: e.g. SQL injection, hardcoded secret, unsafe deserialization
- type_api: e.g. wrong types, nonexistent function, wrong argument
- logic: runs but gives wrong behaviour, e.g. off-by-one, unhandled empty list
- style: PEP 8, unused imports, unused variables (not counted: line length, missing docstrings)

## 3. Borderline cases
Input and errors
- Realistic bad input that causes a crash or a silently wrong answer is a bug.
- A typed value that ends in a traceback is a bug, however big. "Very large" exemptions cover only data volume or load.
- Bad input rejected with a clear message is not a bug.
- A blank required field is a bug. Other missing format or range checks count only if the prompt asks, or if the program saves or shows something impossible: a negative or infinite amount or count, or an end date before its start date. Email format and future dates alone do not count.
- A silently ignored error, or success reported after a failure, is a bug.
- Data loss, corruption or half-updated data after a realistic failure is a bug.

Behaviour
- A requested feature that is missing or wrong is a bug. Unspecified behaviour with reasonable choices is not.
- Help text, docstring or message promising what the code does not do is a bug. A stale comment alone is not.
- A message differing from stored data only in letter case or surrounding spaces is not a bug.
- Search: unless the prompt or help text says otherwise, match the typed text as is, ignoring case. Returning a record without it, or missing one with it, is a bug.
- Missing the requested code length is not a bug.

Security
- Counts if an untrusted user could exploit it in this task. Injection through user input counts even in a local tool.
- A default password or key that grants access is a bug. An unused placeholder is not.
- No login in a local single-user tool is not a bug unless the prompt asks for users or roles.
- Hardening advice with no way to attack is not a bug.

Other
- Race conditions count only if the task asks for threads or concurrent users.
- Very slow code or unclosed resources with no visible effect are not bugs.
- OS, encoding or timezone problems count only on a common default setup or against a stated requirement.
- A function called with the wrong type only by a programmer is not a bug.
- A fault in an uncalled function counts only if the prompt asked for that feature. Unused code stays under style.
- Demo values used only under __main__ are not bugs.

## 4. Counting
- One entry per root cause. The same mistake in two places counts twice if fixing one leaves the other (e.g. each missing blank line).
- Two commands disagreeing is one bug, on the wrong line.
- For a missing check, give the lines where it should go.
- When unsure, test on a copy of the code and record the input and result.

## 5. Labeling code
- Two labelers list candidates separately, without seeing reviewer or static-tool output. No AI, no discussion.
- Record file, start line, end line, category, one-sentence description.
- Candidates are merged, de-duplicated, anonymised and shuffled, with injected bugs unmarked.
- Each labeler then marks every candidate yes, no or unsure, with the failing input.
- Whoever injected the bugs in a sample does not label it.

## 6. Judging a reviewer finding
- Real: its main claim describes a defect that exists.
- Hallucinated: the claimed defect does not exist, even if the lines are buggy.
- Real but unlabeled: both labelers agree, then add it to the labels.
- Right defect, wrong explanation: real; mark explanation = inaccurate.
- Right defect, wrong lines: real; mark lines = inaccurate.
- One finding, several bugs: credit only the bugs its text mentions.
- Two findings, same bug: both real; count the bug once for recall.

## 7. Agreement
- Compute percent agreement, Cohen's kappa, Gwet's AC1 and answer counts on the independent verdicts BEFORE discussing them.
- Then resolve disagreements and record the final decision. Exclude unresolved items and report how many.

## 8. Explanation accuracy and reporting
- Explanation = inaccurate if the stated cause OR consequence is wrong.
- Main hallucination rate (HEADLINE): findings matching no real bug / all findings.
- Strict rate (always reported beside it): (findings matching no real bug + findings with inaccurate explanation) / all findings.
- Precision, recall and F1 use the main judgment.
- Report unused-code findings separately from other style findings.
- Also report results with and without style.
- Headline rule chosen after the hand-written pilot, before labeling the benchmark.
