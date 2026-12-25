"""Score a results JSON against eval/eval-questionnaire.xlsx.

For each question, prints:
- the expected and actual strength, and whether they match;
- whether any "Must not contain" text appears in the answer (case-insensitive;
  several values can be separated by ";" or new lines);
- required facts present: "Expected answer" is split into facts (one per line),
  and for each fact a judge model call decides whether the product's answer
  states it (present / partly / missing). The judge sees only the fact and the
  answer, not the sources or the expected strength. "partly" does not count as
  present. Questions with expected strength "none" are skipped.

Every judge decision is saved to <results>.score.json next to the results file,
so the judge can be checked by hand.

Run from the repository root, with the repo's .venv active:
    python 06-final-project/scripts/score.py 06-final-project/eval/results/v1.3-run1.json
    python 06-final-project/scripts/score.py <results.json> --no-judge   # strengths only, no API calls
"""

import argparse
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal

from openpyxl import load_workbook
from pydantic import BaseModel, Field

PROJECT_DIR = Path(__file__).resolve().parent.parent
EVAL_FILE = PROJECT_DIR / "eval" / "eval-questionnaire.xlsx"
sys.path.insert(0, str(PROJECT_DIR / "src"))

import config  # noqa: E402  (same model as the product)

JUDGE_SYSTEM = """\
You check whether one required fact is stated in an answer to a security \
questionnaire question. Judge only from the answer text you are given.

- present: the answer states this fact. The wording may differ, but the meaning, \
numbers, periods and scope must be the same.
- partly: the answer states only part of the fact, or states it less specifically \
(for example without the number, or with a narrower or broader scope).
- missing: the answer does not state this fact.

Use "partly" only when the sentence you return actually contains part of the \
fact. If no sentence in the answer contains any part of the fact, the decision is \
"missing", even if the answer is about the same topic.

For present or partly, copy the sentence from the answer that covers the fact, \
exactly as written. For missing, leave the sentence empty.
"""


class JudgeDecision(BaseModel):
    verdict: Literal["present", "partly", "missing"]
    sentence: str = Field(description="The sentence from the answer that covers the fact, "
                                      "copied exactly. Empty if missing.")


def load_expected(path: Path = EVAL_FILE) -> dict[str, dict]:
    ws = load_workbook(path, read_only=True)["Eval"]
    rows = ws.iter_rows(values_only=True)
    headers = [str(h).strip() if h is not None else "" for h in next(rows)]
    col = {name: headers.index(name)
           for name in ("ID", "Expected answer", "Expected strength", "Must not contain")}
    expected = {}
    for row in rows:
        qid = row[col["ID"]]
        if qid is None or str(qid).strip() == "":
            continue
        must_not = row[col["Must not contain"]]
        answer = row[col["Expected answer"]]
        expected[str(qid).strip()] = {
            "strength": str(row[col["Expected strength"]] or "").strip().lower(),
            "must_not": [s.strip() for s in re.split(r"[;\n]", str(must_not or "")) if s.strip()],
            "facts": [s.strip() for s in str(answer or "").splitlines() if s.strip()],
        }
    return expected


def judge_fact(client, fact: str, answer: str) -> dict:
    """One judge call for one fact. Returns a dict with verdict, sentence, error, usage."""
    import anthropic
    try:
        resp = client.messages.parse(
            model=config.MODEL,
            max_tokens=4000,
            system=JUDGE_SYSTEM,
            messages=[{"role": "user",
                       "content": f"<fact>\n{fact}\n</fact>\n\n<answer>\n{answer}\n</answer>"}],
            output_format=JudgeDecision,
            output_config={"effort": config.JUDGE_EFFORT},
        )
    except (anthropic.APIStatusError, anthropic.APIConnectionError) as e:
        return {"verdict": "error", "sentence": "", "error": str(e), "usage": {}}
    usage = {"input_tokens": resp.usage.input_tokens, "output_tokens": resp.usage.output_tokens}
    if resp.stop_reason != "end_turn" or resp.parsed_output is None:
        return {"verdict": "error", "sentence": "", "error": f"stop reason {resp.stop_reason}",
                "usage": usage}
    d = resp.parsed_output
    return {"verdict": d.verdict, "sentence": d.sentence, "error": None, "usage": usage}


def score(results_path: Path, expected: dict[str, dict], use_judge: bool = True) -> dict:
    data = json.loads(results_path.read_text())
    results = {str(r["id"]).strip(): r for r in data["results"]}

    # Judge every (question, fact) pair, in parallel.
    jobs = []
    for qid, exp in expected.items():
        if exp["strength"] == "none" or not use_judge:
            continue
        answer = (results.get(qid) or {}).get("answer", "")
        jobs += [(qid, fact, answer) for fact in exp["facts"]]
    decisions: dict[str, list[dict]] = {}
    if jobs:
        import anthropic
        client = anthropic.Anthropic()
        with ThreadPoolExecutor(max_workers=config.MAX_WORKERS) as pool:
            outs = list(pool.map(lambda j: judge_fact(client, j[1], j[2]), jobs))
        for (qid, fact, _), out in zip(jobs, outs):
            decisions.setdefault(qid, []).append({"fact": fact, **out})

    rows = []
    for qid, exp in expected.items():
        r = results.get(qid)
        actual = r["strength"] if r else "missing"
        answer = (r or {}).get("answer", "")
        found = [s for s in exp["must_not"] if s.lower() in answer.lower()]
        facts = decisions.get(qid, [])
        rows.append({
            "id": qid,
            "expected_strength": exp["strength"],
            "actual_strength": actual,
            "strength_match": actual == exp["strength"],
            "must_not_found": found,
            "facts_checked": bool(facts),
            "facts_present": sum(f["verdict"] == "present" for f in facts),
            "facts_total": len(facts),
            "judge": facts,
            "answer": answer,
        })

    judged = [row for row in rows if row["facts_checked"]]
    judge_usage = {"input_tokens": 0, "output_tokens": 0}
    for row in judged:
        for f in row["judge"]:
            for k in judge_usage:
                judge_usage[k] += f["usage"].get(k, 0)
    return {
        "results_file": str(results_path),
        "model": data.get("model"),
        "judge_model": config.MODEL if jobs else None,
        "strength_matches": sum(row["strength_match"] for row in rows),
        "forbidden_found": sum(bool(row["must_not_found"]) for row in rows),
        "facts_present": sum(row["facts_present"] for row in judged),
        "facts_total": sum(row["facts_total"] for row in judged),
        "judge_errors": sum(f["verdict"] == "error" for row in judged for f in row["judge"]),
        "judge_usage": judge_usage,
        "total": len(rows),
        "rows": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Score a results JSON against the eval questionnaire.")
    parser.add_argument("results", type=Path)
    parser.add_argument("--no-judge", action="store_true", help="skip the required-facts check (no API calls)")
    args = parser.parse_args()

    s = score(args.results, load_expected(), use_judge=not args.no_judge)
    out = args.results.with_name(args.results.stem + ".score.json")
    out.write_text(json.dumps(s, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"{'ID':>3}  {'expected':<8}  {'actual':<8}  match  facts   must-not-contain")
    for row in s["rows"]:
        facts = f"{row['facts_present']}/{row['facts_total']}" if row["facts_checked"] else "-"
        bad = ("FOUND: " + ", ".join(repr(f) for f in row["must_not_found"])) if row["must_not_found"] else "ok"
        print(f"{row['id']:>3}  {row['expected_strength']:<8}  {row['actual_strength']:<8}  "
              f"{'yes' if row['strength_match'] else 'NO ':<5}  {facts:<6}  {bad}")
        for f in row["judge"]:
            if f["verdict"] != "present":
                print(f"       {f['verdict']}: {f['fact']}" + (f"  ←  \"{f['sentence']}\"" if f["sentence"] else ""))
    print(f"\nStrength matches: {s['strength_matches']}/{s['total']}")
    if s["facts_total"]:
        print(f"Required facts present: {s['facts_present']}/{s['facts_total']}"
              + (f"  (judge errors: {s['judge_errors']})" if s["judge_errors"] else ""))
    print(f"Answers containing forbidden text: {s['forbidden_found']}/{s['total']}")
    print(f"Judge decisions saved to {out}")


if __name__ == "__main__":
    main()
