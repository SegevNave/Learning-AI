"""Load the source documents from data/sources/ (and nothing else).

Each source becomes a SourceDoc with:
- its full text (as given to the model),
- its date (policy effective date, or the date the past questionnaire was answered),
- a map from location (section number / heading / question ID) to that location's text,
  used to check that a quote is in the section the model cited.
"""

import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from openpyxl import load_workbook

import config


@dataclass
class SourceDoc:
    name: str                 # file name, used as the citation id
    kind: str                 # "policy" or "questionnaire"
    date: date
    text: str                 # full text given to the model
    locations: dict[str, str] = field(default_factory=dict)


_HEADING = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")
_SECTION_NUM = re.compile(r"^(\d+(?:\.\d+)*)\.?\s+(.*)$")
_EFFECTIVE = re.compile(r"^\|\s*Effective date\s*\|\s*(\d{4}-\d{2}-\d{2})\s*\|", re.MULTILINE)


def _policy_locations(text: str) -> dict[str, str]:
    """Map each section to its text, including its subsections.

    Keys: section number ("4.1") and heading text in lower case ("backup retention period").
    The text before the first numbered section is stored under "header".
    """
    lines = text.splitlines()
    headings = []  # (line index, level, keys)
    for i, line in enumerate(lines):
        m = _HEADING.match(line)
        if not m:
            continue
        level, title = len(m.group(1)), m.group(2)
        num = _SECTION_NUM.match(title)
        keys = [num.group(1), num.group(2).lower()] if num else [title.lower()]
        headings.append((i, level, keys))

    locations: dict[str, str] = {}
    first_section = headings[1][0] if len(headings) > 1 else len(lines)
    locations["header"] = "\n".join(lines[:first_section])
    for n, (start, level, keys) in enumerate(headings):
        end = len(lines)
        for later_start, later_level, _ in headings[n + 1:]:
            if later_level <= level:
                end = later_start
                break
        body = "\n".join(lines[start:end])
        for key in keys:
            locations.setdefault(key, body)
    return locations


def _load_policy(path: Path) -> SourceDoc:
    text = path.read_text(encoding="utf-8")
    m = _EFFECTIVE.search(text)
    if not m:
        raise ValueError(f"{path.name}: no 'Effective date' row in the header table")
    return SourceDoc(
        name=path.name,
        kind="policy",
        date=date.fromisoformat(m.group(1)),
        text=text,
        locations=_policy_locations(text),
    )


def _load_questionnaire(path: Path) -> SourceDoc:
    wb = load_workbook(path, read_only=True)

    answered_on = None
    if "About" in wb.sheetnames:
        for key, value, *_ in wb["About"].iter_rows(values_only=True):
            if key and str(key).strip().lower() == "answered on" and value:
                answered_on = value if isinstance(value, date) else date.fromisoformat(str(value).strip())
    if answered_on is None:
        raise ValueError(f"{path.name}: no 'Answered on' date in the About sheet")
    if hasattr(answered_on, "date"):  # datetime -> date
        answered_on = answered_on.date()

    ws = wb.worksheets[0]
    rows = ws.iter_rows(values_only=True)
    headers = [str(h).strip() if h else "" for h in next(rows)]
    lines = [f"Past security questionnaire, answered on {answered_on.isoformat()}.", ""]
    locations: dict[str, str] = {}
    for row in rows:
        record = dict(zip(headers, row))
        qid = str(record.get("ID") or "").strip()
        if not qid:
            continue
        question = str(record.get("Question") or "").strip()
        answer = str(next((v for k, v in record.items() if "answer" in k.lower()), "") or "").strip()
        category = str(record.get("Category") or "").strip()
        block = f"{qid} [{category}]\nQuestion: {question}\nAnswer: {answer}"
        lines += [block, ""]
        locations[qid.lower()] = block
    return SourceDoc(
        name=path.name,
        kind="questionnaire",
        date=answered_on,
        text="\n".join(lines),
        locations=locations,
    )


def load_sources(sources_dir: Path = config.SOURCES_DIR) -> list[SourceDoc]:
    docs = []
    for path in sorted(sources_dir.rglob("*")):
        if not path.is_file() or path.name.startswith((".", "~$")):
            continue
        if path.suffix == ".md":
            docs.append(_load_policy(path))
        elif path.suffix == ".xlsx":
            docs.append(_load_questionnaire(path))
        else:
            raise ValueError(f"Unsupported source file type: {path}")
    if not docs:
        raise ValueError(f"No sources found in {sources_dir}")
    return docs


def render_for_prompt(docs: list[SourceDoc]) -> str:
    parts = []
    for d in docs:
        date_label = "effective_date" if d.kind == "policy" else "answered_on"
        parts.append(
            f'<document name="{d.name}" type="{d.kind}" {date_label}="{d.date.isoformat()}">\n'
            f"{d.text.strip()}\n</document>"
        )
    return "\n\n".join(parts)
