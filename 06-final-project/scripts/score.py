"""Score a results JSON against eval/eval-questionnaire.xlsx.

For each question, prints the expected and actual strength, whether they match,
and whether any "Must not contain" text appears in the answer (case-insensitive;
several values can be separated by ";" or new lines). Prints the totals at the end.

Run from the repository root, with the repo's .venv active:
    python 06-final-project/scripts/score.py 06-final-project/eval/results/v1.1.json
"""

import argparse
import json
import re
from pathlib import Path

from openpyxl import load_workbook

PROJECT_DIR = Path(__file__).resolve().parent.parent
EVAL_FILE = PROJECT_DIR / "eval" / "eval-questionnaire.xlsx"


def load_expected(path: Path = EVAL_FILE) -> dict[str, dict]:
    ws = load_workbook(path, read_only=True)["Eval"]
    rows = ws.iter_rows(values_only=True)
    headers = [str(h).strip() if h is not None else "" for h in next(rows)]
    col = {name: headers.index(name) for name in ("ID", "Expected strength", "Must not contain")}
    expected = {}
    for row in rows:
        qid = row[col["ID"]]
        if qid is None or str(qid).strip() == "":
            continue
        must_not = row[col["Must not contain"]]
        expected[str(qid).strip()] = {
            "strength": str(row[col["Expected strength"]] or "").strip().lower(),
            "must_not": [s.strip() for s in re.split(r"[;\n]", str(must_not or "")) if s.strip()],
        }
    return expected


def score(results_path: Path, expected: dict[str, dict]) -> dict:
    results = {str(r["id"]).strip(): r for r in json.loads(results_path.read_text())["results"]}
    rows, matches, violations = [], 0, 0
    for qid, exp in expected.items():
        r = results.get(qid)
        actual = r["strength"] if r else "missing"
        answer = (r or {}).get("answer", "")
        found = [s for s in exp["must_not"] if s.lower() in answer.lower()]
        match = actual == exp["strength"]
        matches += match
        violations += bool(found)
        rows.append((qid, exp["strength"], actual, match, found))
    return {"rows": rows, "matches": matches, "violations": violations, "total": len(expected)}


def main() -> None:
    parser = argparse.ArgumentParser(description="Score a results JSON against the eval questionnaire.")
    parser.add_argument("results", type=Path)
    args = parser.parse_args()

    s = score(args.results, load_expected())
    print(f"{'ID':>3}  {'expected':<8}  {'actual':<8}  match  must-not-contain")
    for qid, exp, act, match, found in s["rows"]:
        bad = ("FOUND: " + ", ".join(repr(f) for f in found)) if found else "ok"
        print(f"{qid:>3}  {exp:<8}  {act:<8}  {'yes' if match else 'NO ':<5}  {bad}")
    print(f"\nStrength matches: {s['matches']}/{s['total']}")
    print(f"Answers containing forbidden text: {s['violations']}/{s['total']}")


if __name__ == "__main__":
    main()
