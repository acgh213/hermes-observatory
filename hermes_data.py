"""Hermes Observatory — data layer. Reads from Hermes state.db (read-only)."""

import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

STATE_DB = os.path.expanduser("~/.hermes/state.db")
PROFILES_DIR = os.path.expanduser("~/.hermes/profiles")
SESSIONS_DIR = os.path.expanduser("~/.hermes/sessions")


def get_db():
    """Get a read-only connection to state.db."""
    conn = sqlite3.connect(f"file:{STATE_DB}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def overview():
    """Dashboard overview stats."""
    conn = get_db()
    try:
        row = conn.execute("""
            SELECT
                count(*) as total_sessions,
                coalesce(sum(message_count), 0) as total_messages,
                coalesce(sum(tool_call_count), 0) as total_tool_calls,
                coalesce(sum(input_tokens), 0) as total_input_tokens,
                coalesce(sum(output_tokens), 0) as total_output_tokens,
                coalesce(sum(estimated_cost_usd), 0) as total_cost,
                coalesce(sum(api_call_count), 0) as total_api_calls
            FROM sessions
        """).fetchone()

        # Sessions today
        today_start = datetime.now().replace(hour=0, minute=0, second=0).timestamp()
        today = conn.execute("""
            SELECT count(*) as count, coalesce(sum(estimated_cost_usd), 0) as cost
            FROM sessions WHERE started_at >= ?
        """, (today_start,)).fetchone()

        # Active models
        models = conn.execute("""
            SELECT DISTINCT model FROM sessions WHERE model IS NOT NULL AND model != ''
        """).fetchall()

        return {
            "total_sessions": row["total_sessions"],
            "total_messages": row["total_messages"],
            "total_tool_calls": row["total_tool_calls"],
            "total_input_tokens": row["total_input_tokens"],
            "total_output_tokens": row["total_output_tokens"],
            "total_cost": round(row["total_cost"], 4),
            "total_api_calls": row["total_api_calls"],
            "today_sessions": today["count"],
            "today_cost": round(today["cost"], 4),
            "active_models": [m["model"] for m in models],
        }
    finally:
        conn.close()


def sessions(limit=50, offset=0, source=None, model=None):
    """List sessions with optional filters."""
    conn = get_db()
    try:
        where = []
        params = []
        if source:
            where.append("source = ?")
            params.append(source)
        if model:
            where.append("model = ?")
            params.append(model)

        where_clause = "WHERE " + " AND ".join(where) if where else ""

        rows = conn.execute(f"""
            SELECT
                id, source, model, message_count, tool_call_count,
                input_tokens, output_tokens, estimated_cost_usd,
                started_at, ended_at, title, api_call_count,
                parent_session_id
            FROM sessions
            {where_clause}
            ORDER BY started_at DESC
            LIMIT ? OFFSET ?
        """, params + [limit, offset]).fetchall()

        total = conn.execute(f"""
            SELECT count(*) as count FROM sessions {where_clause}
        """, params).fetchone()["count"]

        return {
            "sessions": [dict(r) for r in rows],
            "total": total,
            "limit": limit,
            "offset": offset,
        }
    finally:
        conn.close()


def session_detail(session_id):
    """Get full session detail with messages."""
    conn = get_db()
    try:
        session = conn.execute("""
            SELECT * FROM sessions WHERE id = ?
        """, (session_id,)).fetchone()

        if not session:
            return None

        messages = conn.execute("""
            SELECT role, content, tool_name, tool_call_id, timestamp,
                   token_count, finish_reason, reasoning
            FROM messages
            WHERE session_id = ?
            ORDER BY timestamp
        """, (session_id,)).fetchall()

        return {
            "session": dict(session),
            "messages": [dict(m) for m in messages],
        }
    finally:
        conn.close()


def cost_by_model():
    """Cost breakdown by model."""
    conn = get_db()
    try:
        rows = conn.execute("""
            SELECT
                model,
                count(*) as sessions,
                sum(message_count) as messages,
                sum(tool_call_count) as tool_calls,
                sum(input_tokens) as input_tokens,
                sum(output_tokens) as output_tokens,
                sum(estimated_cost_usd) as cost
            FROM sessions
            WHERE model IS NOT NULL AND model != ''
            GROUP BY model
            ORDER BY cost DESC
        """).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def cost_by_day():
    """Cost over time (daily)."""
    conn = get_db()
    try:
        rows = conn.execute("""
            SELECT
                date(started_at, 'unixepoch', 'localtime') as day,
                count(*) as sessions,
                sum(message_count) as messages,
                sum(estimated_cost_usd) as cost
            FROM sessions
            GROUP BY day
            ORDER BY day DESC
            LIMIT 30
        """).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def cost_by_source():
    """Cost breakdown by platform/source."""
    conn = get_db()
    try:
        rows = conn.execute("""
            SELECT
                source,
                count(*) as sessions,
                sum(message_count) as messages,
                sum(estimated_cost_usd) as cost
            FROM sessions
            GROUP BY source
            ORDER BY cost DESC
        """).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def tool_usage():
    """Most used tools across all sessions."""
    conn = get_db()
    try:
        rows = conn.execute("""
            SELECT
                tool_name,
                count(*) as uses
            FROM messages
            WHERE tool_name IS NOT NULL AND tool_name != ''
            GROUP BY tool_name
            ORDER BY uses DESC
            LIMIT 30
        """).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def profiles():
    """List Hermes profiles with their config."""
    profiles_dir = Path(PROFILES_DIR)
    if not profiles_dir.is_dir():
        return []

    result = []
    for entry in sorted(profiles_dir.iterdir()):
        if not entry.is_dir() or entry.name.startswith("."):
            continue

        soul_path = entry / "SOUL.md"
        config_path = entry / "config.yaml"

        soul = ""
        if soul_path.exists():
            soul = soul_path.read_text(encoding="utf-8")

        model = ""
        if config_path.exists():
            try:
                import yaml
                config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
                model = config.get("model", {}).get("default", "")
            except Exception:
                pass

        # Count sessions for this profile
        session_count = 0
        sessions_path = entry / "sessions"
        if sessions_path.is_dir():
            session_count = len(list(sessions_path.glob("*.jsonl")))

        result.append({
            "name": entry.name,
            "soul": soul,
            "model": model,
            "sessions": session_count,
            "path": str(entry),
        })

    return result


def hourly_activity():
    """Session activity by hour of day."""
    conn = get_db()
    try:
        rows = conn.execute("""
            SELECT
                cast(strftime('%H', started_at, 'unixepoch', 'localtime') as integer) as hour,
                count(*) as sessions,
                sum(message_count) as messages
            FROM sessions
            GROUP BY hour
            ORDER BY hour
        """).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()
