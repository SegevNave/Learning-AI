"""Offline experiment: how well does searching by the question text find the expected sources?

No API calls: uses only the local embedding index (src/retrieval.py) and stored results.

For each question in eval/input-questions.xlsx, retrieval recall against the
"Expected source" column of eval/eval-questionnaire.xlsx, in four ways:
  A. question text only, top 8 chunks
  B. question text only, top 16 chunks
  C. A plus the chunks retrieved for the claims in each stored v2.0 run (per run)
  D. the claims only, as in v2.0 (per run, from the stored results)
An expected section also counts when one of its subsections was retrieved.

Run from the repository root, with the repo's .venv active:
    python 06-final-project/scripts/retrieval_experiment.py
"""

import json
import sys
from collections import defaultdict
from pathlib import Path

from openpyxl import load_workbook

PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR / "src"))
sys.path.insert(0, str(PROJECT_DIR / "scripts"))

from excel_io import read_questions  # noqa: E402
from retrieval import Index, build_chunks  # noqa: E402
from score import EVAL_FILE, load_expected  # noqa: E402
from sources import load_sources  # noqa: E402

INPUT = PROJECT_DIR / "eval" / "input-questions.xlsx"
RESULTS = PROJECT_DIR / "eval" / "results"
RUNS = [RESULTS / f"v2.0-run{i}.json" for i in range(1, 6)]
RANK_LIMIT = 30


def load_traps(path: Path = EVAL_FILE) -> dict[str, str]:
    ws = load_workbook(path, read_only=True)["Eval"]
    rows = ws.iter_rows(values_only=True)
    headers = [str(h).strip() if h is not None else "" for h in next(rows)]
    i_id, i_trap = headers.index("ID"), headers.index("Trap")
    return {str(r[i_id]).strip(): str(r[i_trap] or "").strip().lower() for r in rows if r[i_id] is not None}


def matches(expected: tuple[str, str], doc: str, loc: str) -> bool:
    """Expected (doc stem, location) vs a chunk's (file name, location)."""
    e_doc, e_loc = expected[0], expected[1].lower()
    loc = loc.lower()
    return Path(doc).stem == e_doc and (loc == e_loc or loc.startswith(e_loc + "."))


def recall(expected: list[tuple[str, str]], chunks: set[tuple[str, str]]) -> list[bool]:
    return [any(matches(e, d, l) for d, l in chunks) for e in expected]


def label(e: tuple[str, str]) -> str:
    return f"{e[0][:2] if e[0][0].isdigit() and not e[0].startswith('20') else 'past'} §{e[1]}"


def main() -> None:
    questions = read_questions(INPUT)
    expected = load_expected()
    traps = load_traps()
    chunks = build_chunks(load_sources())
    index = Index(chunks)
    runs = [{r["id"]: r for r in json.loads(p.read_text())["results"]} for p in RUNS]

    rows, totals = [], defaultdict(lambda: [0, 0])  # way -> [found, total]
    by_trap = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    distinct_c = []
    for qid, question in questions:
        exp = expected[qid]["sources"]
        ranking = index.search(question, k=len(chunks))
        top = lambda k: {(c.document, c.location) for c, _ in ranking[:k]}  # noqa: E731
        rank_a = []
        for e in exp:
            r = next((n for n, (c, _) in enumerate(ranking, start=1) if matches(e, c.document, c.location)), None)
            rank_a.append(r)
        hit_a, hit_b = recall(exp, top(8)), recall(exp, top(16))
        hit_c, hit_d, n_c = [], [], []
        for run in runs:
            res = run.get(qid, {})
            claim_chunks = {(x["document"], x["location"]) for c in res.get("claims", []) + res.get("claims_discarded", [])
                            for x in c.get("retrieved", [])}
            union = top(8) | claim_chunks
            hit_c.append(recall(exp, union))
            hit_d.append(recall(exp, claim_chunks))
            n_c.append(len(union))
        distinct_c.append(sum(n_c) / len(n_c))
        found = {"A": sum(hit_a), "B": sum(hit_b),
                 "C": sum(map(sum, hit_c)) / len(runs), "D": sum(map(sum, hit_d)) / len(runs)}
        for way, f in found.items():
            totals[way][0] += f
            totals[way][1] += len(exp)
            by_trap[traps.get(qid, "")][way][0] += f
            by_trap[traps.get(qid, "")][way][1] += len(exp)
        missed = {
            "A": [f"{label(e)} (rank {r})" if r and r <= RANK_LIMIT else f"{label(e)} (rank >{RANK_LIMIT})"
                  for e, h, r in zip(exp, hit_a, rank_a) if not h],
            "B": [label(e) for e, h in zip(exp, hit_b) if not h],
            "C": sorted({f"{label(e)} ({sum(not hc[i] for hc in hit_c)}/5 runs)"
                         for i, e in enumerate(exp) if any(not hc[i] for hc in hit_c)}),
            "D": sorted({f"{label(e)} ({sum(not hd[i] for hd in hit_d)}/5 runs)"
                         for i, e in enumerate(exp) if any(not hd[i] for hd in hit_d)}),
        }
        rows.append((qid, traps.get(qid, ""), len(exp), found, missed, n_c, rank_a, exp, ranking))

    def pct(f, t):
        return f"{100 * f / t:.0f}%" if t else "–"

    print("## Total recall\n\n| Way | Found / expected | Recall |\n|---|---|---|")
    names = {"A": "A. question, top 8", "B": "B. question, top 16",
             "C": "C. A + v2.0 claim chunks (avg of 5 runs)", "D": "D. v2.0 claim chunks only (avg of 5 runs)"}
    for way, name in names.items():
        f, t = totals[way]
        print(f"| {name} | {f:.1f} / {t} | {pct(f, t)} |")

    print("\n## Per question\n\n| ID | Trap | Expected | A | B | C | D | Missed by A (rank) | Missed by B | Missed by C | Missed by D |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for qid, trap, n, found, missed, *_ in rows:
        if n == 0:
            print(f"| {qid} | {trap} | 0 | – | – | – | – | | | | |")
            continue
        cells = [f"{found[w]:.1f}".rstrip("0").rstrip(".") + f"/{n}" for w in "ABCD"]
        print(f"| {qid} | {trap} | {n} | " + " | ".join(cells) + " | "
              + " | ".join(", ".join(missed[w]) for w in "ABCD") + " |")

    print("\n## By trap type\n\n| Trap | Questions | Expected sources | A | B | C | D |\n|---|---|---|---|---|---|---|")
    counts = defaultdict(int)
    for _, trap, *_ in rows:
        counts[trap] += 1
    for trap in sorted(by_trap):
        t = by_trap[trap]["A"][1]
        print(f"| {trap} | {counts[trap]} | {t} | " + " | ".join(pct(*by_trap[trap][w]) for w in "ABCD") + " |")

    q12 = next(r for r in rows if r[0] == "12")
    print("\n## Q12: ranks of the expected sources when searching by the question text")
    for e, r in zip(q12[7], q12[6]):
        print(f"- {label(e)}: rank {r}")
    print("- top 8:", ", ".join(f"{label((Path(c.document).stem, c.location))} ({s:.3f})" for c, s in q12[8][:8]))

    print(f"\n## C: distinct chunks per question\n\nAverage {sum(distinct_c) / len(distinct_c):.1f} "
          f"(min {min(distinct_c):.1f}, max {max(distinct_c):.1f}) over {len(distinct_c)} questions; "
          f"questions with no claims (no source) count A's 8 chunks only.")


if __name__ == "__main__":
    main()
