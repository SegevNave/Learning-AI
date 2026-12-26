"""All settings for the questionnaire assistant, in one place."""

from pathlib import Path

# --- Model ---------------------------------------------------------------
MODEL = "claude-haiku-5-5"   # change here to switch models
EFFORT = "medium"            # low | medium | high | xhigh | max
MAX_TOKENS = 16000
MAX_WORKERS = 4              # questions answered in parallel (after the first)
JUDGE_MODEL = "claude-haiku-5-5"  # judge in scripts/score.py (required facts, extra claims)
JUDGE_EFFORT = "low"         # effort for the judge

# --- Pipeline v2 (separate source-finding step per claim) ------------------
EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"   # local sentence-transformers model
RETRIEVAL_TOP_K = 8          # chunks retrieved per claim
V2_SOURCES_EFFORT = "medium"  # effort for the per-claim source-finding call
V2_SOURCES_MAX_TOKENS = 8000
V2_SOURCES_MODEL = None     # model for the source step; None = the product model (MODEL)
V2_COMPLETENESS_EFFORT = "medium"  # effort for the completeness check (pipeline v2.1)
V2_CLAIM_WORKERS = 8         # source-finding calls in parallel (across all questions)

# --- Paths ---------------------------------------------------------------
PROJECT_DIR = Path(__file__).resolve().parent.parent
SOURCES_DIR = PROJECT_DIR / "data" / "sources"
OUTPUT_DIR = PROJECT_DIR / "output"
INDEX_CACHE_DIR = PROJECT_DIR / ".cache"   # embedding index (not in git)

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
