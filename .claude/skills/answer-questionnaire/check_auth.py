"""Check that the questionnaire assistant can sign in to the Anthropic API.

Usage (from the repository root):
    .venv/bin/python .claude/skills/answer-questionnaire/check_auth.py

1. Pass the first step if ANTHROPIC_API_KEY is set (its value is never printed).
2. Otherwise, pass it if `ant auth status` shows a sign-in that has not expired.
3. Finally, call models.list() with the same client setup as main.py. This makes
   no model calls and costs nothing, and proves the SDK can really sign in.

Exit code 0 if signed in, 1 otherwise, with the reason on the last line.
"""

import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "06-final-project" / "src"))

LOGIN_HINT = "Run `ant auth login` (in Claude Code: `! ant auth login`), or export ANTHROPIC_API_KEY."


def fail(reason: str) -> None:
    print(f"FAIL: {reason}")
    sys.exit(1)


def cli_sign_in() -> str:
    """Describe a valid `ant` sign-in, or fail."""
    if shutil.which("ant") is None:
        fail(f"ANTHROPIC_API_KEY is not set and the `ant` CLI is not installed. {LOGIN_HINT}")
    proc = subprocess.run(["ant", "auth", "status", "--format", "json"],
                          capture_output=True, text=True, timeout=30)
    try:
        status = json.loads(proc.stdout)
    except json.JSONDecodeError:
        fail(f"ANTHROPIC_API_KEY is not set and `ant auth status` shows no sign-in. {LOGIN_HINT}")
    if not status.get("credential"):
        fail(f"ANTHROPIC_API_KEY is not set and `ant auth status` shows no sign-in. {LOGIN_HINT}")
    expires = status.get("expires_at")
    if expires:
        expires_at = datetime.fromisoformat(expires.replace("Z", "+00:00"))
        if expires_at <= datetime.now(timezone.utc):
            fail(f"ANTHROPIC_API_KEY is not set and the `ant` sign-in expired at {expires}. {LOGIN_HINT}")
    profile = status.get("active_profile", "default")
    return f"`ant` profile '{profile}'" + (f" (expires {expires})" if expires else "")


def main() -> None:
    if os.environ.get("ANTHROPIC_API_KEY"):
        method = "ANTHROPIC_API_KEY"
    else:
        method = cli_sign_in()
    print(f"Credential: {method}")

    import anthropic
    import config

    try:
        ids = [m.id for m in anthropic.Anthropic().models.list(limit=100)]
    except anthropic.AuthenticationError:
        if method == "ANTHROPIC_API_KEY":
            fail("the API rejected ANTHROPIC_API_KEY. Fix the key, or unset it and run "
                 "`ant auth login` (in Claude Code: `! ant auth login`) to use the CLI sign-in.")
        fail(f"the API rejected the credential from {method}. {LOGIN_HINT}")
    except anthropic.APIConnectionError as e:
        fail(f"could not reach the API: {e}")
    except anthropic.APIError as e:
        fail(f"models.list() failed: {e}")
    except Exception as e:  # e.g. no credential could be resolved at all
        fail(f"the SDK could not sign in ({type(e).__name__}: {e}). {LOGIN_HINT}")

    print(f"models.list(): OK, {len(ids)} models")
    if config.MODEL not in ids:
        print(f"Warning: {config.MODEL} (config.MODEL) is not in the model list.")
    print("PASS")


if __name__ == "__main__":
    main()
