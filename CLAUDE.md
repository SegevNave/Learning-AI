# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

A personal 24-week AI learning plan. Numbered phase folders (`00-foundations/` … `06-final-project/`, plus `07-math-numpy/`) sort in plan order; each has its own README describing its scope. `04-coding-with-llms/` runs in parallel with all other phases (one subfolder per week, e.g. `week-01-<short-name>/`). `journal/journal.md` holds weekly notes, mostly in Hebrew. Most phase folders are still placeholders; the substantial code is the final project.

Work happens on feature branches merged to `main` via PRs.

## Rules

1. Never write an API key in code, in a file that is committed, or in a commit message. The code reads `ANTHROPIC_API_KEY` from the environment; if a key file is needed, use `.env` at the repo root (already in `.gitignore`).
2. Never commit `.env`, `.cache/` folders, `06-final-project/output/` or other generated output.
3. Part 2 exercises (`07-math-numpy/` and later Part 2 folders): the user writes the code himself. Only explain, give hints and review; do not write or edit code there.
4. Keep API experiments cheap: estimate the cost before a run that calls the API, and ask before anything likely to cost more than $2.

## Environment

- Use the repo-root `.venv` (Python 3.15). There is no requirements file; the final project needs `anthropic`, `openpyxl`, `pydantic` (and `07-math-numpy/` needs `numpy`).
- Run all commands **from the repository root**. Scripts in `06-final-project/src/` use flat imports (`import config`), so they are run by path rather than as a package; `scripts/` and `tests/` add `src/` to `sys.path` themselves.
- API calls need either `ANTHROPIC_API_KEY`, or a CLI sign-in (`ant auth login`) with no key set. The SDK uses the key first, then the active `ant` profile in `~/.config/anthropic`.

## Final project: security questionnaire assistant (`06-final-project/`)

Drafts answers to security questionnaires for a fictional company, answering **only** from `data/sources/` (6 Markdown policies + 1 past questionnaire `.xlsx`, which contains one deliberately outdated answer). All data is fictional.

### Commands

```bash
# Answer a questionnaire (input must have exactly the columns ID, Question)
python 06-final-project/src/main.py 06-final-project/eval/input-questions.xlsx [-o out.xlsx]

# Score a run against the answer key (eval/eval-questionnaire.xlsx)
python 06-final-project/scripts/score.py 06-final-project/eval/results/v1.6-run1.json
python 06-final-project/scripts/score.py <results.json> --no-judge     # strengths only, no API calls
python 06-final-project/scripts/score.py <results.json> --extras       # judge also checks every claim
python 06-final-project/scripts/score.py <results.json> --judge-model claude-haiku-5-5

# Offline tests (no API calls)
python -m unittest discover -s 06-final-project/tests -v
python -m unittest discover -s 06-final-project/tests -k TestSources   # single test class/method
```

Default output goes to `06-final-project/output/` (gitignored). Eval runs that are kept are copied into `eval/results/` as `v<version>-run<n>.json` with a matching `.score.json`.

### Pipeline (one model call per question)

1. `sources.py` loads every source into a `SourceDoc` (kind `policy`/`questionnaire`, date, full text, and a `locations` map from section number/heading/question ID → text).
2. `prompt.py` puts **all** sources into the system prompt (no RAG); `schemas.py` builds a Pydantic structured-output model whose document field is restricted to the loaded source names.
3. `main.py` runs the first question alone to write the prompt cache, then the rest in parallel (`MAX_WORKERS`). Only the question text is sent — the ID stays in code.
4. `answer.py` (`call_model` + `process`) post-processes each answer in code:
   - `verify.py` checks every quote word-for-word against the **cited location** (only whitespace, Markdown markers, quote/dash styles and one trailing `. , ; :` are normalized), and can correct a citation that points at the wrong document.
   - `strength.py` computes strength per claim from verified citations only (strong/medium/weak/none, per the formula sheet in `eval/eval-questionnaire.xlsx`); the answer's strength is its weakest claim's. Claims with no verified source are discarded; if none remain, the answer becomes `config.NO_SOURCE_ANSWER`.
   - `consistency.py` only adds warnings to the JSON; it never changes answer or strength.
5. `excel_io.py` writes the colour-coded `.xlsx`; a same-named `.json` holds full details (claims, quotes, verification, warnings, token usage).

Key invariants: strength is decided in code, never by the model; the input reader refuses any column besides `ID`/`Question` so the product can never see the answer key.

All settings (model `claude-haiku-5-5` at effort `medium`, judge model, paths, colours) live in `src/config.py`.

### Versions and evaluation

v1.6 is the main version. v2.x experiments (per-claim retrieval over embedded chunks, completeness check, Sonnet variants) live on branch `v2-claim-retrieval` and were not adopted. When comparing runs, "required facts" depends on the judge model, so only compare it between runs scored with the same judge; strength matches and over-strong counts are judge-independent. Results history is in `06-final-project/README.md`; the case study and design rationale are in `06-final-project/docs/` and `product-doc.md`.
