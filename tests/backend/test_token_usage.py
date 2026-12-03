"""
Tests for the token usage endpoint and its transcript parser.
"""
import json

import pytest


def line(session, msg_id, ts, inp, out, cache_read=0, cache_write=0, text="secret prompt text"):
    return json.dumps({
        "type": "assistant", "sessionId": session, "timestamp": ts,
        "message": {"id": msg_id, "model": "claude-test", "content": [{"type": "text", "text": text}],
                    "usage": {"input_tokens": inp, "output_tokens": out,
                              "cache_read_input_tokens": cache_read,
                              "cache_creation_input_tokens": cache_write}},
    })


@pytest.fixture
def transcripts(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_PROJECTS_DIR", str(tmp_path))
    return tmp_path


class TestTokenUsageEndpoint:
    def test_unavailable_when_folder_missing(self, client, tmp_path, monkeypatch):
        monkeypatch.setenv("CLAUDE_PROJECTS_DIR", str(tmp_path / "nope"))
        data = client.get("/api/token-usage").json()
        assert data["available"] is False
        assert data["daily"] == [] and data["sessions"] == []
        assert data["totals"]["total"] == 0

    def test_aggregates_tokens(self, client, transcripts):
        (transcripts / "a.jsonl").write_text("\n".join([
            line("s1", "m1", "2026-12-01T10:00:00+00:00", 10, 20, 100, 5),
            line("s1", "m2", "2026-12-01T11:00:00+00:00", 1, 2, 3, 4),
        ]))
        data = client.get("/api/token-usage").json()
        assert data["available"] is True
        assert data["totals"] == {"input": 11, "output": 22, "cache_read": 103, "cache_write": 9, "total": 145}
        assert data["sessions"][0]["messages"] == 2

    def test_streamed_duplicates_counted_once(self, client, transcripts):
        """The same API message written twice must keep only its last (largest) counts."""
        (transcripts / "a.jsonl").write_text("\n".join([
            line("s1", "m1", "2026-12-01T10:00:00+00:00", 5, 1),
            line("s1", "m1", "2026-12-01T10:00:01+00:00", 5, 40),
        ]))
        totals = client.get("/api/token-usage").json()["totals"]
        assert totals["output"] == 40 and totals["total"] == 45

    def test_most_recent_session_is_current(self, client, transcripts):
        (transcripts / "a.jsonl").write_text(line("old", "m1", "2026-11-01T10:00:00+00:00", 1, 1))
        (transcripts / "b.jsonl").write_text(line("new", "m2", "2026-12-02T10:00:00+00:00", 1, 1))
        sessions = client.get("/api/token-usage").json()["sessions"]
        assert [s["id"] for s in sessions] == ["new", "old"]
        assert [s["current"] for s in sessions] == [True, False]

    def test_never_returns_message_text(self, client, transcripts):
        (transcripts / "a.jsonl").write_text(line("s1", "m1", "2026-12-01T10:00:00+00:00", 1, 1, text="SUPER-PRIVATE"))
        assert "SUPER-PRIVATE" not in client.get("/api/token-usage").text

    def test_skips_malformed_lines(self, client, transcripts):
        (transcripts / "a.jsonl").write_text("not json\n[]\n" + line("s1", "m1", "2026-12-01T10:00:00+00:00", 2, 3))
        assert client.get("/api/token-usage").json()["totals"]["total"] == 5

    def test_daily_sorted_ascending(self, client, transcripts):
        (transcripts / "a.jsonl").write_text("\n".join([
            line("s1", "m2", "2026-12-03T12:00:00+00:00", 1, 1),
            line("s1", "m1", "2026-12-01T12:00:00+00:00", 1, 1),
        ]))
        dates = [d["date"] for d in client.get("/api/token-usage").json()["daily"]]
        assert dates == sorted(dates) and len(dates) == 2
