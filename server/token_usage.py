"""Aggregate Claude Code token usage from the session transcripts saved on this machine.

Claude Code writes one JSONL transcript per session under
~/.claude/projects/<project-path-with-slashes-as-dashes>/. Each assistant message carries a
`usage` object. We read ONLY those counts plus timestamps and session ids; message text and
tool inputs are never kept or returned, so nothing private leaves this module.
"""
import json
import os
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FIELDS = ("input", "output", "cache_read", "cache_write")


def transcripts_dir() -> Path:
    """Where this project's transcripts live. CLAUDE_PROJECTS_DIR overrides the default (used by tests)."""
    override = os.environ.get("CLAUDE_PROJECTS_DIR")
    if override:
        return Path(override)
    # Claude Code names the folder after the project path with every "/" replaced by "-"
    slug = str(PROJECT_ROOT).replace("/", "-")
    return Path.home() / ".claude" / "projects" / slug


def _usage_from(entry: dict) -> Optional[dict]:
    message = entry.get("message")
    usage = message.get("usage") if isinstance(message, dict) else None
    if not isinstance(usage, dict):
        return None
    return {
        "input": int(usage.get("input_tokens") or 0),
        "output": int(usage.get("output_tokens") or 0),
        "cache_read": int(usage.get("cache_read_input_tokens") or 0),
        "cache_write": int(usage.get("cache_creation_input_tokens") or 0),
    }


def collect(directory: Optional[Path] = None) -> dict:
    directory = directory or transcripts_dir()
    if not directory.is_dir():
        return {"available": False, "daily": [], "sessions": [], "totals": dict.fromkeys((*FIELDS, "total"), 0)}

    # A streamed response can be written to the transcript more than once with growing counts,
    # so keep only the last record per API message to avoid counting it twice.
    records = {}
    for path in sorted(directory.rglob("*.jsonl")):
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for n, line in enumerate(lines):
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            if not isinstance(entry, dict):
                continue
            usage = _usage_from(entry)
            stamp = entry.get("timestamp")
            if not usage or not stamp:
                continue
            message = entry["message"]
            key = message.get("id") or entry.get("requestId") or f"{path.name}:{n}"
            records[key] = {
                "usage": usage,
                "timestamp": stamp,
                "session": entry.get("sessionId") or path.stem,
                "model": message.get("model") or "unknown",
            }

    daily = defaultdict(lambda: dict.fromkeys(FIELDS, 0))
    sessions = {}
    for rec in records.values():
        try:
            when = datetime.fromisoformat(rec["timestamp"].replace("Z", "+00:00")).astimezone()
        except ValueError:
            continue
        day = daily[when.date().isoformat()]
        session = sessions.setdefault(rec["session"], {
            "id": rec["session"], "started": when, "last": when, "messages": 0,
            "models": set(), **dict.fromkeys(FIELDS, 0)})
        session["started"], session["last"] = min(session["started"], when), max(session["last"], when)
        session["messages"] += 1
        session["models"].add(rec["model"])
        for f in FIELDS:
            day[f] += rec["usage"][f]
            session[f] += rec["usage"][f]

    def with_total(d):
        return {**d, "total": sum(d[f] for f in FIELDS)}

    session_rows = []
    for s in sessions.values():
        row = with_total(s)
        row["started"], row["last"] = s["started"].isoformat(timespec="seconds"), s["last"].isoformat(timespec="seconds")
        row["models"] = sorted(s["models"])
        session_rows.append(row)
    session_rows.sort(key=lambda r: r["last"], reverse=True)
    for i, row in enumerate(session_rows):
        row["current"] = i == 0  # the most recently active session is "current"

    return {
        "available": True,
        "daily": [{"date": d, **with_total(v)} for d, v in sorted(daily.items())],
        "sessions": session_rows,
        "totals": with_total({f: sum(v[f] for v in daily.values()) for f in FIELDS}),
    }
