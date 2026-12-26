"""Security questionnaire assistant.

Pipelines:
- v1 (default): one call per question, all sources in the prompt; the model cites as it writes.
- v2: the same answer call without citations, then one source-finding call per claim
  over the chunks retrieved for that claim (see pipeline_v2.py).

Run from the repository root, with the repo's .venv active:
    python 06-final-project/src/main.py 06-final-project/eval/input-questions.xlsx
    python 06-final-project/src/main.py 06-final-project/eval/input-questions.xlsx --pipeline v2

Writes output/answers-<date-time>.xlsx and a .json file with the full results.
"""

import argparse
import json
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

import anthropic

import config
from answer import call_model, process
from excel_io import read_questions, write_results
from prompt import build_system_prompt
from schemas import build_answer_model
from sources import load_sources, render_for_prompt


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("input", type=Path, help="Excel file with exactly the columns ID, Question")
    parser.add_argument("-o", "--output", type=Path, help="output .xlsx path (default: output/answers-<time>.xlsx)")
    parser.add_argument("--pipeline", choices=["v1", "v2"], default="v1")
    args = parser.parse_args()

    if args.pipeline == "v2":
        return main_v2(args)

    questions = read_questions(args.input)
    docs_list = load_sources()
    docs = {d.name: d for d in docs_list}
    system_prompt = build_system_prompt(render_for_prompt(docs_list))
    answer_model = build_answer_model(list(docs))

    print(f"Model: {config.MODEL} (effort {config.EFFORT})")
    print(f"Sources: {len(docs)} documents from {config.SOURCES_DIR}")
    print(f"Questions: {len(questions)} from {args.input}")

    client = anthropic.Anthropic()

    def run(item):
        qid, question = item
        parsed, usage, error = call_model(client, system_prompt, answer_model, question)
        result = process(qid, question, parsed, usage, error, docs)
        print(f"  {qid}: {result.strength}" + (f" ({result.error})" if result.error else ""))
        return result

    # The first call writes the prompt cache; the rest run in parallel and read it.
    results = [run(questions[0])]
    with ThreadPoolExecutor(max_workers=config.MAX_WORKERS) as pool:
        results += list(pool.map(run, questions[1:]))

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out_xlsx = args.output or config.OUTPUT_DIR / f"answers-{stamp}.xlsx"
    write_results(out_xlsx, results)
    out_json = out_xlsx.with_suffix(".json")
    out_json.write_text(json.dumps({
        "model": config.MODEL,
        "effort": config.EFFORT,
        "input": str(args.input),
        "created": stamp,
        "results": [asdict(r) for r in results],
    }, indent=2, ensure_ascii=False, default=str), encoding="utf-8")

    totals = Counter()
    for r in results:
        totals.update(r.usage)
    counts = Counter(r.strength for r in results)
    print("\nStrength:", ", ".join(f"{k} {counts[k]}" for k in ("strong", "medium", "weak", "none", "error") if counts[k]))
    cites = [c for r in results for cl in r.claims + r.claims_discarded
             for c in cl["supporting"] + cl["contradicting"]]
    print(f"Quotes: {sum(c['found'] for c in cites)} verified, "
          f"{sum(not c['found'] for c in cites)} failed, "
          f"{sum(c['found'] and c['punctuation_trimmed'] for c in cites)} passed only "
          "after ignoring a final . , ; or :, "
          f"{sum(c.get('citation_corrected', False) for c in cites)} corrected to another document")
    warnings = sum(len(r.warnings) for r in results)
    print(f"Consistency warnings: {warnings}"
          + (f" (in questions {', '.join(r.id for r in results if r.warnings)})" if warnings else ""))
    print("Tokens:", ", ".join(f"{k} {v}" for k, v in totals.items()))
    print(f"Wrote {out_xlsx}\nWrote {out_json}")


def main_v2(args) -> None:
    from concurrent.futures import ThreadPoolExecutor as Pool

    from pipeline_v2 import PipelineV2
    from retrieval import Index, build_chunks
    from schemas_v2 import build_sources_model

    started = time.monotonic()
    questions = read_questions(args.input)
    docs_list = load_sources()
    chunks = build_chunks(docs_list)
    t0 = time.monotonic()
    index = Index(chunks)
    index.search("warm-up")  # load the embedding model before the timed answer calls
    index_seconds = time.monotonic() - t0

    print(f"Pipeline v2. Model: {config.MODEL} (effort {config.EFFORT}, sources step {config.V2_SOURCES_EFFORT})")
    print(f"Sources: {len(docs_list)} documents, {len(chunks)} chunks; index "
          f"{'rebuilt' if index.rebuilt else 'loaded from cache'} ({index_seconds:.1f}s, {config.EMBEDDING_MODEL})")
    print(f"Questions: {len(questions)} from {args.input}")

    client = anthropic.Anthropic()
    with Pool(max_workers=config.V2_CLAIM_WORKERS) as claim_pool:
        pipe = PipelineV2(client, docs_list, index, build_sources_model([d.name for d in docs_list]),
                          render_for_prompt(docs_list), claim_pool)

        def run(item):
            r = pipe.run(*item)
            print(f"  {r.id}: {r.strength} ({r.calls} calls, {r.seconds:.0f}s)"
                  + (f" ({r.error})" if r.error else ""))
            return r

        # The first question writes the prompt cache; the rest run in parallel and read it.
        results = [run(questions[0])]
        with Pool(max_workers=config.MAX_WORKERS) as pool:
            results += list(pool.map(run, questions[1:]))
    seconds = time.monotonic() - started

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out_xlsx = args.output or config.OUTPUT_DIR / f"answers-{stamp}.xlsx"
    write_results(out_xlsx, results)
    out_json = out_xlsx.with_suffix(".json")
    out_json.write_text(json.dumps({
        "pipeline": "v2",
        "model": config.MODEL,
        "effort": config.EFFORT,
        "sources_effort": config.V2_SOURCES_EFFORT,
        "embedding_model": config.EMBEDDING_MODEL,
        "top_k": config.RETRIEVAL_TOP_K,
        "input": str(args.input),
        "created": stamp,
        "seconds": round(seconds, 1),
        "index_seconds": round(index_seconds, 1),
        "index_rebuilt": index.rebuilt,
        "results": [asdict(r) for r in results],
    }, indent=2, ensure_ascii=False, default=str), encoding="utf-8")

    totals = Counter()
    for r in results:
        totals.update(r.usage)
    counts = Counter(r.strength for r in results)
    print("\nStrength:", ", ".join(f"{k} {counts[k]}" for k in ("strong", "medium", "weak", "none", "error") if counts[k]))
    cites = [c for r in results for cl in r.claims + r.claims_discarded
             for c in cl["supporting"] + cl["contradicting"]]
    print(f"Quotes: {sum(c['found'] for c in cites)} verified, "
          f"{sum(not c['found'] for c in cites)} failed, "
          f"{sum(c['found'] and c['punctuation_trimmed'] for c in cites)} passed only "
          "after ignoring a final . , ; or :, "
          f"{sum(c.get('citation_corrected', False) for c in cites)} corrected to another document")
    calls = sum(r.calls for r in results)
    print(f"Model calls: {calls} ({calls / len(results):.1f} per question)")
    print("Tokens:", ", ".join(f"{k} {v}" for k, v in totals.items()))
    print(f"Time: {seconds:.0f}s")
    print(f"Wrote {out_xlsx}\nWrote {out_json}")


if __name__ == "__main__":
    main()
