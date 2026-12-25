"""Read the input questionnaire and write the answered one."""

from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill

import config
from answer import Result


def read_questions(path: Path) -> list[tuple[str, str]]:
    """Read (ID, Question) rows. Refuses any file whose headers aren't exactly ID, Question."""
    ws = load_workbook(path, read_only=True).worksheets[0]
    rows = ws.iter_rows(values_only=True)
    headers = [str(h).strip() for h in next(rows) if h is not None and str(h).strip()]
    if headers != config.INPUT_COLUMNS:
        raise SystemExit(
            f"{path.name}: expected exactly the columns {config.INPUT_COLUMNS}, found {headers}. "
            "The input must contain only IDs and questions."
        )
    questions = []
    for row in rows:
        qid, question = (row + (None, None))[:2]
        if question is None or not str(question).strip():
            continue
        questions.append((str(qid).strip(), str(question).strip()))
    if not questions:
        raise SystemExit(f"{path.name}: no questions found")
    return questions


def _format_citation(c: dict) -> str:
    mark = "✓" if c["found"] and c["in_location"] else ("~" if c["found"] else "✗")
    line = f'  {mark} {c["document"]} §{c["location"]}: "{c["quote"]}"'
    if c["problem"]:
        line += f"  [{c['problem']}]"
    if c.get("citation_corrected"):
        line += f"  [corrected: cited as {c['original_document']} §{c['original_location']}]"
    return line


def format_sources(result: Result) -> str:
    blocks = []
    for n, claim in enumerate(result.claims, start=1):
        lines = [f'Claim {n} ({claim["strength"]} – {claim["reason"]}): {claim["text"]}']
        lines += [_format_citation(c) for c in claim["supporting"]]
        if claim["contradicting"]:
            lines.append("  Contradicted by:")
            lines += ["  " + _format_citation(c) for c in claim["contradicting"]]
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


HEADERS = ["ID", "Question", "How it was understood", "Answer",
           "Sources and quotes", "Strength", "Gaps and weak points"]
WIDTHS = [8, 45, 40, 60, 80, 10, 60]


def write_results(path: Path, results: list[Result]) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Answers"
    ws.append(HEADERS)
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F3864")

    for r in results:
        ws.append([
            r.id,
            r.question,
            r.understanding,
            r.answer,
            format_sources(r),
            r.strength,
            "\n".join(f"• {g}" for g in r.gaps),
        ])
        fill, font = config.STRENGTH_COLOURS[r.strength]
        for cell in ws[ws.max_row]:
            cell.fill = PatternFill("solid", fgColor=fill)
            cell.font = Font(color=font)
            cell.alignment = Alignment(wrap_text=True, vertical="top")

    for i, width in enumerate(WIDTHS):
        ws.column_dimensions[chr(ord("A") + i)].width = width
    ws.freeze_panes = "A2"
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
