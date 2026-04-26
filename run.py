#!/usr/bin/env python3
"""Hermes Observatory — entry point."""

import os
import sys

PORT = int(os.environ.get("OBSERVATORY_PORT", 8892))

if __name__ == "__main__":
    from app import create_app, socketio

    app = create_app()

    # Register Jinja2 template filters
    @app.template_filter("timestamp")
    def timestamp_filter(ts):
        """Convert unix timestamp to readable date."""
        if not ts:
            return "—"
        from datetime import datetime, timezone
        try:
            dt = datetime.fromtimestamp(float(ts), tz=timezone.utc)
            return dt.strftime("%Y-%m-%d %H:%M")
        except (ValueError, OSError):
            return str(ts)

    print(f"🔭 Hermes Observatory starting on port {PORT}")
    socketio.run(app, host="0.0.0.0", port=PORT, debug=False)
