"""Copy every Claude Code session of this project into prompts/claude-code/, unchanged except for
redactions the assessment allows (credentials, personal information, local file paths).

    uv run --project backend python scripts/export_prompts.py

Run it again just before submitting so the newest messages are included.
"""

import re
from pathlib import Path

PROJECT_DIR = Path.home() / ".claude" / "projects" / "D--TDD-Kata-Event-Ticket-Booking-System"
OUT = Path(__file__).resolve().parent.parent / "prompts" / "claude-code"

# What must not be published lives in a git-ignored file next to this script, one per line as
# `text => replacement`, so the secrets never enter the repository themselves.
REDACTIONS_FILE = Path(__file__).with_name("redactions.local.txt")
# The Windows user folder in paths, in every spelling the transcripts use (JSON-escaped included).
USER_PATH = re.compile(r"(Users(?:\\\\|\\|/))akash(?=\\|/|\b)")


def load_redactions() -> dict[str, str]:
    lines = REDACTIONS_FILE.read_text(encoding="utf-8").splitlines()
    pairs = [line.split(" => ", 1) for line in lines if " => " in line]
    return {secret: replacement for secret, replacement in sorted(pairs, key=lambda p: -len(p[0]))}  # longest first


REDACTIONS = load_redactions()


def redact(text: str) -> str:
    for secret, replacement in REDACTIONS.items():
        text = text.replace(secret, replacement)
    return USER_PATH.sub(r"\1<user>", text)


def main() -> None:
    sessions = sorted(PROJECT_DIR.glob("*.jsonl")) + sorted(PROJECT_DIR.glob("*/subagents/*.jsonl"))
    OUT.mkdir(parents=True, exist_ok=True)
    for source in sessions:
        name = source.name if source.parent == PROJECT_DIR else f"{source.parent.parent.name}.subagent.{source.name}"
        text = redact(source.read_text(encoding="utf-8"))
        assert not any(secret in text for secret in REDACTIONS), f"redaction missed in {name}"
        (OUT / name).write_text(text, encoding="utf-8", newline="")
        print(f"{name}: {len(text) // 1024} KB")


if __name__ == "__main__":
    main()
