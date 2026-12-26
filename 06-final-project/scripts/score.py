"""Score a results JSON against eval/eval-questionnaire.xlsx.

For each question, prints:
- the expected and actual strength, and whether they match;
- whether any "Must not contain" text appears in the answer (case-insensitive;
  several values can be separated by ";" or new lines);
- over-strong / under-strong: a mismatch where the product's strength is higher
  than expected (dangerous: the reviewer trusts it) or lower (costs review time).
  Order: none < weak < medium < strong; an error counts as none;
- required facts present: "Expected answer" is split into facts (one per line),
  and for each fact a judge model call decides whether the product's answer
  states it (present / partly / missing). The judge sees only the fact and the
  answer, not the sources or the expected strength. "partly" does not count as
  present. Questions with expected strength "none" are skipped.

- retrieval recall (pipeline v2 results only, no judge): for each question, the
  share of the "Expected source" locations that are among the chunks retrieved
  for at least one of its claims. A section also counts when one of its
  subsections was retrieved;
- with --extras: for every claim in the answer, a judge call decides whether it
  states one of the expected facts and whether it is on the question's topic.
  A claim that states no expected fact is an "extra claim".

Every judge decision is saved to <results>.score.json next to the results file
(or to --output), so the judge can be checked by hand. The judge model is
config.JUDGE_MODEL unless --judge-model is given.

Run from the repository root, with the repo's .venv active:
    python 06-final-project/scripts/score.py 06-final-project/eval/results/v1.3-run1.json
    python 06-final-project/scripts/score.py <results.json> --no-judge   # strengths only, no API calls
    python 06-final-project/scripts/score.py <results.json> --extras     # also check every claim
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

import config  # noqa: E402

STRENGTH_RANK = {"none": 0, "error": 0, "missing": 0, "weak": 1, "medium": 2, "strong": 3}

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


EXTRAS_SYSTEM = """\
You review one claim from an answer to a security questionnaire question.
You get the question, the list of facts the answer is expected to contain, and the claim.

- covered_fact: the expected fact this claim states (copy it exactly from the list), \
or null if it states none of them.
- topic: "same_topic" if the claim is about what the question asks (including the \
conditions, limits, exceptions and controls of the fact asked about); "other_topic" if \
it is about a different topic the question did not ask about.
"""


class ExtraDecision(BaseModel):
    covered_fact: str | None
    topic: Literal["same_topic", "other_topic"]
    note: str = Field(description="One short sentence explaining the decision.")


def strength_direction(expected: str, actual: str) -> str:
    """match, over (higher than expected), under (lower), or other (different but same rank)."""
    if expected == actual:
        return "match"
    e, a = STRENGTH_RANK.get(expected, 0), STRENGTH_RANK.get(actual, 0)
    return "over" if a > e else "under" if a < e else "other"


def _judge_call(client, model: str, system: str, content: str, schema):
    """One structured judge call. Returns (parsed or None, usage, error or None)."""
    import anthropic
    try:
        resp = client.messages.parse(
            model=model,
            max_tokens=4000,
            system=system,
            messages=[{"role": "user", "content": content}],
            output_format=schema,
            output_config={"effort": config.JUDGE_EFFORT},
        )
    except (anthropic.APIStatusError, anthropic.APIConnectionError) as e:
        return None, {}, str(e)
    usage = {"input_tokens": resp.usage.input_tokens, "output_tokens": resp.usage.output_tokens}
    if resp.stop_reason != "end_turn" or resp.parsed_output is None:
        return None, usage, f"stop reason {resp.stop_reason}"
    return resp.parsed_output, usage, None


def load_expected(path: Path = EVAL_FILE) -> dict[str, dict]:
    ws = load_workbook(path, read_only=True)["Eval"]
    rows = ws.iter_rows(values_only=True)
    headers = [str(h).strip() if h is not None else "" for h in next(rows)]
    col = {name: headers.index(name)
           for name in ("ID", "Expected answer", "Expected strength", "Must not contain",
                        "Expected source")}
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
            "sources": parse_expected_sources(row[col["Expected source"]]),
        }
    return expected


def parse_expected_sources(cell) -> list[tuple[str, str]]:
    """'02-access-control-policy; sections 4.2, 4.3' -> [('02-access-control-policy', '4.2'), ...]."""
    sources = []
    for line in str(cell or "").splitlines():
        if ";" not in line:
            continue  # e.g. "no source"
        doc, locs = (part.strip() for part in line.split(";", 1))
        locs = re.sub(r"^(sections?|§)\s*", "", locs, flags=re.IGNORECASE)
        sources += [(doc, loc.strip()) for loc in locs.split(",") if loc.strip()]
    return sources


def retrieval_recall(expected_sources: list[tuple[str, str]], result: dict) -> dict:
    """Which expected source locations were retrieved for at least one claim of a v2 result."""
    retrieved = {(Path(r["document"]).stem, r["location"].lower())
                 for c in result.get("claims", []) + result.get("claims_discarded", [])
                 for r in c.get("retrieved", [])}

    def hit(doc: str, loc: str) -> bool:
        loc = loc.lower()
        return any(d == doc and (l == loc or l.startswith(loc + ".")) for d, l in retrieved)

    found = [f"{d}; {l}" for d, l in expected_sources if hit(d, l)]
    missing = [f"{d}; {l}" for d, l in expected_sources if not hit(d, l)]
    return {"found": found, "missing": missing, "total": len(expected_sources)}


def judge_fact(client, model: str, fact: str, answer: str) -> dict:
    """One judge call for one fact. Returns a dict with verdict, sentence, error, usage."""
    d, usage, error = _judge_call(client, model, JUDGE_SYSTEM,
                                  f"<fact>\n{fact}\n</fact>\n\n<answer>\n{answer}\n</answer>",
                                  JudgeDecision)
    if d is None:
        return {"verdict": "error", "sentence": "", "error": error, "usage": usage}
    return {"verdict": d.verdict, "sentence": d.sentence, "error": None, "usage": usage}


def judge_claim(client, model: str, question: str, facts: list[str], claim: str) -> dict:
    """One judge call for one claim: does it state an expected fact, and is it on topic?"""
    content = (f"<question>\n{question}\n</question>\n\n<expected_facts>\n"
               + "\n".join(f"- {f}" for f in facts)
               + f"\n</expected_facts>\n\n<claim>\n{claim}\n</claim>")
    d, usage, error = _judge_call(client, model, EXTRAS_SYSTEM, content, ExtraDecision)
    if d is None:
        return {"claim": claim, "covered_fact": None, "topic": "error", "note": "",
                "extra": None, "error": error, "usage": usage}
    return {"claim": claim, "covered_fact": d.covered_fact, "topic": d.topic, "note": d.note,
            "extra": d.covered_fact is None, "error": None, "usage": usage}


def score(results_path: Path, expected: dict[str, dict], use_judge: bool = True,
          extras: bool = False, judge_model: str = config.JUDGE_MODEL) -> dict:
    data = json.loads(results_path.read_text())
    results = {str(r["id"]).strip(): r for r in data["results"]}
    is_v2 = str(data.get("pipeline", "")).startswith("v2")
    # A results file for a subset of the questions (e.g. input-hard-questions.xlsx) is
    # scored on those questions only.
    expected = {qid: exp for qid, exp in expected.items() if qid in results}

    # Judge every (question, fact) pair, in parallel.
    jobs = []
    for qid, exp in expected.items():
        if exp["strength"] == "none" or not use_judge:
            continue
        answer = (results.get(qid) or {}).get("answer", "")
        jobs += [(qid, fact, answer) for fact in exp["facts"]]
    claim_jobs = []
    if extras:
        for qid, exp in expected.items():
            r = results.get(qid) or {}
            claim_jobs += [(qid, r.get("question", ""), exp["facts"], c["text"])
                           for c in r.get("claims", [])]
    decisions: dict[str, list[dict]] = {}
    claim_decisions: dict[str, list[dict]] = {}
    if jobs or claim_jobs:
        import anthropic
        client = anthropic.Anthropic()
        with ThreadPoolExecutor(max_workers=config.MAX_WORKERS) as pool:
            outs = list(pool.map(lambda j: judge_fact(client, judge_model, j[1], j[2]), jobs))
            claim_outs = list(pool.map(lambda j: judge_claim(client, judge_model, *j[1:]), claim_jobs))
        for (qid, fact, _), out in zip(jobs, outs):
            decisions.setdefault(qid, []).append({"fact": fact, **out})
        for (qid, *_), out in zip(claim_jobs, claim_outs):
            claim_decisions.setdefault(qid, []).append(out)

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
            "strength_direction": strength_direction(exp["strength"], actual),
            "must_not_found": found,
            "facts_checked": bool(facts),
            "facts_present": sum(f["verdict"] == "present" for f in facts),
            "facts_total": len(facts),
            "judge": facts,
            "claims_checked": claim_decisions.get(qid, []) if extras else None,
            "retrieval": (retrieval_recall(exp["sources"], r or {})
                          if is_v2 and exp["sources"] else None),
            "answer": answer,
        })

    judged = [row for row in rows if row["facts_checked"]]
    judge_usage = {"input_tokens": 0, "output_tokens": 0}
    claim_rows = [c for row in rows for c in (row["claims_checked"] or [])]
    for d in [f for row in judged for f in row["judge"]] + claim_rows:
        for k in judge_usage:
            judge_usage[k] += d["usage"].get(k, 0)
    return {
        "results_file": str(results_path),
        "model": data.get("model"),
        "judge_model": judge_model if (jobs or claim_jobs) else None,
        "pipeline": data.get("pipeline", "v1"),
        "questions_scored": list(expected),
        "strength_matches": sum(row["strength_match"] for row in rows),
        "retrieval_found": (sum(len(row["retrieval"]["found"]) for row in rows if row["retrieval"])
                            if is_v2 else None),
        "retrieval_total": (sum(row["retrieval"]["total"] for row in rows if row["retrieval"])
                            if is_v2 else None),
        "over_strong": sum(row["strength_direction"] == "over" for row in rows),
        "under_strong": sum(row["strength_direction"] == "under" for row in rows),
        "extras_checked": extras,
        "claims_total": len(claim_rows) if extras else None,
        "extra_claims": sum(c["extra"] is True for c in claim_rows) if extras else None,
        "extra_claims_other_topic": (sum(c["extra"] is True and c["topic"] == "other_topic"
                                         for c in claim_rows) if extras else None),
        "extras_errors": sum(c["error"] is not None for c in claim_rows) if extras else None,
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
    parser.add_argument("--extras", action="store_true",
                        help="also judge every claim: does it state an expected fact, is it on topic")
    parser.add_argument("--judge-model", default=config.JUDGE_MODEL,
                        help=f"judge model (default: config.JUDGE_MODEL = {config.JUDGE_MODEL})")
    parser.add_argument("-o", "--output", type=Path, help="score file (default: <results>.score.json)")
    args = parser.parse_args()

    s = score(args.results, load_expected(), use_judge=not args.no_judge,
              extras=args.extras, judge_model=args.judge_model)
    out = args.output or args.results.with_name(args.results.stem + ".score.json")
    out.write_text(json.dumps(s, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"{'ID':>3}  {'expected':<8}  {'actual':<8}  match  facts   must-not-contain")
    for row in s["rows"]:
        facts = f"{row['facts_present']}/{row['facts_total']}" if row["facts_checked"] else "-"
        bad = ("FOUND: " + ", ".join(repr(f) for f in row["must_not_found"])) if row["must_not_found"] else "ok"
        match = {"match": "yes", "over": "OVER", "under": "under"}.get(row["strength_direction"], "NO")
        print(f"{row['id']:>3}  {row['expected_strength']:<8}  {row['actual_strength']:<8}  "
              f"{match:<5}  {facts:<6}  {bad}")
        for f in row["judge"]:
            if f["verdict"] != "present":
                print(f"       {f['verdict']}: {f['fact']}" + (f"  ←  \"{f['sentence']}\"" if f["sentence"] else ""))
        if row["retrieval"] and row["retrieval"]["missing"]:
            print(f"       not retrieved: {', '.join(row['retrieval']['missing'])}")
        for c in row["claims_checked"] or []:
            if c["extra"] is not False:
                print(f"       extra claim ({c['topic']}): {c['claim']}")
    print(f"\nStrength matches: {s['strength_matches']}/{s['total']}  "
          f"(over-strong {s['over_strong']}, under-strong {s['under_strong']})")
    if s["facts_total"]:
        print(f"Required facts present: {s['facts_present']}/{s['facts_total']}"
              + (f"  (judge errors: {s['judge_errors']})" if s["judge_errors"] else ""))
    print(f"Answers containing forbidden text: {s['forbidden_found']}/{s['total']}")
    if s["retrieval_total"]:
        print(f"Retrieval recall: {s['retrieval_found']}/{s['retrieval_total']} expected sources "
              "retrieved for at least one claim")
    if s["extras_checked"]:
        print(f"Extra claims (state no expected fact): {s['extra_claims']}/{s['claims_total']}, "
              f"of which other topic: {s['extra_claims_other_topic']}"
              + (f"  (judge errors: {s['extras_errors']})" if s["extras_errors"] else ""))
    print(f"Judge decisions saved to {out}")


if __name__ == "__main__":
    main()
