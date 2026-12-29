"""Print the review list for one run of the questionnaire assistant.

Usage (from the repository root):
    .venv/bin/python .claude/skills/answer-questionnaire/summarize.py <answers.json>

Reads only the JSON that 06-final-project/src/main.py writes. No API calls.
"""

import json
import sys
from collections import Counter
from pathlib import Path

ORDER = ("strong", "medium", "weak", "none", "error")
NEEDS_REVIEW = ("weak", "none", "error")


def citations(result: dict) -> list[dict]:
    claims = result["claims"] + result.get("claims_discarded", [])
    return [c for cl in claims for c in cl["supporting"] + cl["contradicting"]]


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__.strip())
    path = Path(sys.argv[1])
    data = json.loads(path.read_text(encoding="utf-8"))
    results = data["results"]

    print(f"Run: {data['created']}  model {data['model']} (effort {data['effort']})  input {data['input']}")
    print(f"Questions: {len(results)}")
    counts = Counter(r["strength"] for r in results)
    print("Strength: " + ", ".join(f"{k} {counts[k]}" for k in ORDER if counts[k]))

    print("\n== Needs attention (weak / none / error) ==")
    flagged = [r for r in results if r["strength"] in NEEDS_REVIEW]
    if not flagged:
        print("(none)")
    for r in flagged:
        print(f"\n[{r['id']}] {r['strength'].upper()}: {r['question']}")
        if r.get("error"):
            print(f"  error: {r['error']}")
        weakest = [c for c in r["claims"] if c["strength"] in ("weak", "none")]
        for c in weakest:
            print(f"  claim ({c['strength']}, {c['reason']}): {c['text']}")
        for g in r["gaps"]:
            print(f"  gap: {g}")

    print("\n== Medium ==")
    medium = [r["id"] for r in results if r["strength"] == "medium"]
    print(", ".join(medium) if medium else "(none)")

    print("\n== Quote checks ==")
    any_issue = False
    for r in results:
        cites = citations(r)
        failed = [c for c in cites if not c["found"]]
        wrong_loc = [c for c in cites if c["found"] and not c.get("in_location", True)]
        corrected = [c for c in cites if c.get("citation_corrected")]
        if failed or wrong_loc or corrected:
            any_issue = True
            print(f"[{r['id']}] {len(failed)} not found, {len(wrong_loc)} found outside the cited location, "
                  f"{len(corrected)} citations corrected")
    if not any_issue:
        print("(all quotes verified in their cited locations)")
    all_cites = [c for r in results for c in citations(r)]
    trimmed = sum(c["found"] and c.get("punctuation_trimmed", False) for c in all_cites)
    print(f"Total: {sum(c['found'] for c in all_cites)} verified, "
          f"{sum(not c['found'] for c in all_cites)} failed, {trimmed} passed only after trimming final punctuation")

    print("\n== Consistency warnings ==")
    warned = [r for r in results if r.get("warnings")]
    if not warned:
        print("(none)")
    for r in warned:
        for w in r["warnings"]:
            print(f"[{r['id']}] {w}")

    totals = Counter()
    for r in results:
        totals.update(r["usage"])
    print("\nTokens: " + ", ".join(f"{k} {v}" for k, v in totals.items()))
    xlsx = path.with_suffix(".xlsx")
    if xlsx.exists():
        print(f"Excel: {xlsx}")
    print(f"JSON:  {path}")


if __name__ == "__main__":
    main()
