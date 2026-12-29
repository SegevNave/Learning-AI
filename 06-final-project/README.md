# Final Project: Security Questionnaire Assistant (weeks 22–24)

The assistant drafts answers to customer security questionnaires for a fictional B2B chatbot company, SuperFiction. It answers only from the company's own documents: six security policies and one past questionnaire. Each question gets a draft answer split into claims, and every claim has exact quotes from the sources. Code checks each quote word for word against the cited section. It then rates the answer as strong, medium, weak or none from the verified quotes, and lists the gaps the security lead should check. If no quote can be verified, the draft is discarded and the answer says "No source found – needs human review". The security lead reviews every answer before anything is sent.

All company data in this project is fictional and was created for learning.

## How to run

Run everything from the repository root, with the repo's `.venv` active and one of these ways of signing in:

- `ANTHROPIC_API_KEY` set; or
- a CLI sign-in with `ant auth login`, and no `ANTHROPIC_API_KEY` set. The SDK then uses the active `ant` profile.

If both are present, the API key is used. The packages needed are `anthropic`, `openpyxl` and `pydantic`.

**Answer a questionnaire**

```bash
python 06-final-project/src/main.py 06-final-project/eval/input-questions.xlsx
python 06-final-project/src/main.py <questions.xlsx> -o <answers.xlsx>
```

- **Input:** an Excel file with exactly two columns, `ID` and `Question`. Any other columns are refused, so the product can never read an answer key.
- **Output:** by default `06-final-project/output/answers-<date-time>.xlsx`, or the path given with `-o`. The Excel file has the columns ID, Question, How it was understood, Answer, Sources and quotes, Strength, and Gaps and weak points, and each row is coloured by strength. A `.json` file with the same name holds every detail: claims, quotes, verification results, warnings and token usage.
- **Settings:** the model, effort and paths are in `src/config.py`. The default model is `claude-haiku-5-5`, at effort `medium`.

**Score a run against the answer key**

```bash
python 06-final-project/scripts/score.py 06-final-project/eval/results/v1.6-run1.json
python 06-final-project/scripts/score.py <results.json> --extras                         # also check every claim
python 06-final-project/scripts/score.py <results.json> --judge-model claude-haiku-5-5   # cheaper judge
python 06-final-project/scripts/score.py <results.json> --no-judge                       # strengths only, no API calls
```

- **Strength:** compared with the expected strength. A mismatch counts as over-strong if the product's rating is higher than expected, or under-strong if lower.
- **Required facts:** a judge model checks each fact in the answer key against the answer.
- **Forbidden text:** answers are checked for text the answer key says must not appear.
- **`--extras`:** the judge also checks every claim, to find claims that state no expected fact (extra commitments).
- **Judge model:** `JUDGE_MODEL` in `src/config.py`, which is `claude-sonnet-5-5` on this branch. `--judge-model` overrides it for one run.
- **Output:** every decision is saved to `<results>.score.json`.

**Tests** (offline, no API calls): `python -m unittest discover -s 06-final-project/tests -v`

## Folder structure

| Folder | What it holds |
|---|---|
| `src/` | The product: `main.py` (command line), `sources.py`, `prompt.py`, `schemas.py`, `answer.py`, `verify.py` (quote checks and citation correction), `strength.py`, `consistency.py`, `excel_io.py`, `config.py` |
| `data/sources/` | The only sources the product reads: `policies/` (6 Markdown policies) and `past_questionnaires/` (one answered questionnaire from 2025, with one deliberately outdated answer) |
| `eval/` | `eval-questionnaire.xlsx` (25 questions with expected answers, sources, traps and strengths), `input-questions.xlsx` (ID and Question only), and `results/` (every run and its score file) |
| `scripts/` | `score.py` (scoring), `build_input_questions.py`, `generate_past_questionnaire.py` |
| `tests/` | Offline unit tests for sources, quote verification, strength and the consistency check |
| `docs/` | The case study and an explainer (see below) |

## Status

- **Version 1.6 is the main version** and is on this branch (`main`). One call per question with all sources in the prompt, quotes verified in code, citation correction, and the v1.4 completeness rule.
- **Version 2.0 and the later experiments are on branch [`v2-claim-retrieval`](https://github.com/SegevNave/Learning-AI/tree/v2-claim-retrieval) and were not adopted:**
  - v2.0: answer first, then a separate source-finding call per claim over locally embedded chunks;
  - v2.0 at high effort;
  - v2.1: a completeness check;
  - Sonnet in both steps, and Sonnet for the source step only.
- **Why not adopted:** none of them improved strength matches beyond run-to-run variation. The changes that found missing facts also added many unrequested claims, and every setup cost more. The remaining failures (an omitted fact, a missed scope contradiction, a missed second source) are not fixed by a bigger model or a separate source step.

## Results

All runs use `claude-haiku-5-5` at effort `medium`, on the 25 eval questions. A value is the average over the runs, with the range in brackets.

| Version | Runs | Strength matches /25 | Over-strong | Required facts /62 | Cost per run | Judge |
|---|---|---|---|---|---|---|
| v1.0 | 1 | 14.0 | 1.0 | 57.0 | $0.033 | Sonnet |
| v1.1 | 3 | 22.0 (20–24) | 2.3 (1–3) | 49.0 (48–51) | $0.024 | Sonnet |
| v1.2 | 3 | 21.7 (21–22) | 3.3 (3–4) | 48.0 (47–49) | $0.027 | Sonnet |
| v1.3 | 3 | 22.0 (20–23) | 2.3 (2–3) | 48.7 (47–51) | $0.027 | Sonnet |
| v1.4 | 3 | 23.0 (22–24) | 1.0 (0–3) | 57.0 (56–58) | $0.029 | Sonnet |
| v1.5 | 3 | 20.7 (20–21) | 2.7 (2–3) | 54.0 (54–54)¹ | $0.029 | Sonnet |
| **v1.6** | 3 | 21.0 (20–22) | 3.0 (3–3) | 55.7 (54–57) | $0.029 | Sonnet |
| v1.6 | 5 | 20.8 (20–22) | 2.8 (2–3) | 53.6 (52–55) | $0.030 | Haiku² |
| v2.0 | 5 | 21.2 (20–22) | 1.6 (1–3) | 56.6 (55–58) | $0.043 | Haiku² |

¹ Runs 1–2 only. The judge calls for run 3 failed when the API credit ran out.
² From branch `v2-claim-retrieval`: v1.6 runs 1–5 and v2.0 runs 1–5, both scored with the Haiku judge, so these two rows compare fairly with each other.

Strength matches and over-strong don't depend on the judge. Required facts do, so compare that column only between rows with the same judge. Cost is the product's own API cost (Haiku 5.5 list prices), not including the judge.

## Documents

- [Case study (English)](docs/case-study-en.md)
- [Case study (Hebrew)](docs/case-study-he.md)
- [How it works (Hebrew)](docs/how-it-works-he.md)
- [Product document](product-doc.md)
