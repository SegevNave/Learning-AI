"""All settings for the questionnaire assistant, in one place."""

from pathlib import Path

# --- Model ---------------------------------------------------------------
MODEL = "claude-haiku-5-5"   # change here to switch models
EFFORT = "medium"            # low | medium | high | xhigh | max
MAX_TOKENS = 16000
MAX_WORKERS = 4              # questions answered in parallel (after the first)
JUDGE_MODEL = "claude-sonnet-5-5"  # judge in scripts/score.py (required facts, extra claims)
JUDGE_EFFORT = "low"         # effort for the judge

# --- Paths ---------------------------------------------------------------
PROJECT_DIR = Path(__file__).resolve().parent.parent
SOURCES_DIR = PROJECT_DIR / "data" / "sources"
OUTPUT_DIR = PROJECT_DIR / "output"

# --- Input ---------------------------------------------------------------
# The input file must have exactly these headers, so the product can't be run
# on a file that contains expected answers.
INPUT_COLUMNS = ["ID", "Question"]

# --- Output --------------------------------------------------------------
NO_SOURCE_ANSWER = "No source found – needs human review"
ERROR_ANSWER = "Error – needs human review"

# Row colours (fill, font) per answer strength.
STRENGTH_COLOURS = {
    "strong": ("C6EFCE", "000000"),   # green
    "medium": ("FFEB9C", "000000"),   # yellow
    "weak":   ("9C0006", "FFFFFF"),   # dark red
    "none":   ("9C0006", "FFFFFF"),   # dark red
    "error":  ("9C0006", "FFFFFF"),   # dark red
}
