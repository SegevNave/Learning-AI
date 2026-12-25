"""Build the product's input questionnaire from the evaluation questionnaire.

Copies ONLY the ID and Question columns of the "Eval" sheet in
eval/eval-questionnaire.xlsx into eval/input-questions.xlsx, so the product
never sees the expected answers, sources, traps or strengths.

Run from the repository root, with the repo's .venv active:
    python 06-final-project/scripts/build_input_questions.py
"""

from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font

PROJECT_DIR = Path(__file__).resolve().parent.parent
EVAL_FILE = PROJECT_DIR / "eval" / "eval-questionnaire.xlsx"
OUTPUT = PROJECT_DIR / "eval" / "input-questions.xlsx"
COLUMNS = ["ID", "Question"]


def main() -> None:
    ws = load_workbook(EVAL_FILE, read_only=True)["Eval"]
    rows = ws.iter_rows(values_only=True)
    headers = [str(h).strip() if h is not None else "" for h in next(rows)]
    missing = [c for c in COLUMNS if c not in headers]
    if missing:
        raise SystemExit(f"{EVAL_FILE.name} is missing columns: {missing}")
    idx = [headers.index(c) for c in COLUMNS]

    out_wb = Workbook()
    out = out_wb.active
    out.title = "Questions"
    out.append(COLUMNS)
    for cell in out[1]:
        cell.font = Font(bold=True)

    count = 0
    for row in rows:
        values = [row[i] for i in idx]
        if all(v is None or str(v).strip() == "" for v in values):
            continue
        out.append(values)
        count += 1

    out.column_dimensions["A"].width = 8
    out.column_dimensions["B"].width = 100
    out.freeze_panes = "A2"
    out_wb.save(OUTPUT)
    print(f"Wrote {count} questions to {OUTPUT}")


if __name__ == "__main__":
    main()
