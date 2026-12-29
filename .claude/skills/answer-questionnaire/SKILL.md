---
name: answer-questionnaire
description: Draft answers to a customer security questionnaire (.xlsx with exactly the columns ID and Question) using the 06-final-project assistant, then list which answers need human review.
argument-hint: <questions.xlsx> [-o answers.xlsx]
disable-model-invocation: true
allowed-tools: Bash(.venv/bin/python 06-final-project/src/main.py *), Bash(.venv/bin/python .claude/skills/answer-questionnaire/summarize.py *), Bash(.venv/bin/python .claude/skills/answer-questionnaire/check_auth.py)
---

# Answer a security questionnaire

Arguments: `$ARGUMENTS` (an input `.xlsx`, optionally followed by `-o <answers.xlsx>`).

Run every command from the repository root. Use `.venv/bin/python` directly; activating the venv does not carry over between commands.

## 1. Check before running

Stop and tell the user, without running anything, if any of these fail:

- No input path was given, or the file does not exist.
- The input is `06-final-project/eval/eval-questionnaire.xlsx`. That is the answer key, and the product must never read it. For the eval questions, use `06-final-project/eval/input-questions.xlsx`.
- Sign-in fails. Run `.venv/bin/python .claude/skills/answer-questionnaire/check_auth.py`. It passes if `ANTHROPIC_API_KEY` is set (never printed), or else if `ant auth status` shows a sign-in that has not expired, and then confirms the SDK can sign in with a free `models.list()` call. If it prints `FAIL`, report its reason and tell the user to run `! ant auth login`. If both are present, the API key is used.

You don't need to check the columns yourself. `main.py` refuses any file whose headers are not exactly `ID`, `Question`, before it makes any API call. If it refuses, report its message as is.

A run costs about 3 US cents per 25 questions (Haiku at effort medium).

## 2. Run

```bash
.venv/bin/python 06-final-project/src/main.py $ARGUMENTS
```

The last two lines of its output are `Wrote <path>.xlsx` and `Wrote <path>.json`. If it fails, show the error and stop. Don't retry with changed settings.

## 3. Report

```bash
.venv/bin/python .claude/skills/answer-questionnaire/summarize.py <path>.json
```

Tell the user, from that output:

- the strength counts;
- every question rated weak, none or error, with its gaps;
- questions with consistency warnings, failed quotes or corrected citations;
- the paths of the `.xlsx` and `.json` files.

End by reminding the user that every answer, including the strong ones, must be reviewed by the security lead before anything is sent.

## Rules

- Never edit answers, strengths or the output files by hand. Strength is computed in code from verified quotes only.
- Don't change `06-final-project/src/config.py` (model, effort, paths) without asking.
- Don't copy runs into `06-final-project/eval/results/` unless the user asks.

## When to read reference.md

Read [reference.md](reference.md) only when the user asks why an answer got its strength, or what a field in the output JSON means. Otherwise don't load it.
