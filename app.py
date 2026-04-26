"""Hermes Observatory — Flask application factory."""

import logging
import os
from datetime import datetime, timezone

from flask import Flask, jsonify
from flask_socketio import SocketIO

db = None  # No SQLAlchemy — we read from state.db directly
socketio = SocketIO()

log = logging.getLogger("hermes-observatory")

STATE_DB = os.path.expanduser("~/.hermes/state.db")


def create_app():
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "hermes-observatory-dev")

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    # Verify state.db exists
    if not os.path.exists(STATE_DB):
        log.error("state.db not found at %s", STATE_DB)

    socketio.init_app(app, async_mode="eventlet")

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

    # Register routes
    from routes import bp
    app.register_blueprint(bp)

    # ── Health endpoint ──────────────────────────────────────────────
    @app.route("/health")
    def health():
        import hermes_data
        try:
            overview = hermes_data.overview()
            return jsonify({
                "status": "healthy",
                "service": "hermes-observatory",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "sessions": overview["total_sessions"],
                "cost": overview["total_cost"],
                "state_db": STATE_DB,
            })
        except Exception as e:
            return jsonify({
                "status": "degraded",
                "service": "hermes-observatory",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "error": str(e),
            }), 503

    # ── Error handlers ───────────────────────────────────────────────
    @app.errorhandler(403)
    def forbidden(e):
        return jsonify({"error": "forbidden", "status": 403}), 403

    @app.errorhandler(404)
    def not_found(e):
        return jsonify({"error": "not found", "status": 404}), 404

    @app.errorhandler(500)
    def server_error(e):
        log.error("Internal server error: %s", e)
        return jsonify({"error": "internal server error", "status": 500}), 500

    # ── Auth middleware ───────────────────────────────────────────────
    AUTH_EMAIL = os.environ.get("AUTH_EMAIL", "cassie@omg.lol")

    @app.before_request
    def _auth_check():
        from flask import request, abort
        if request.path == "/health":
            return
        if request.path.startswith("/api/"):
            return  # API bypasses auth for internal use
        if app.config.get("TESTING"):
            return
        email = request.headers.get("X-ExeDev-Email", "")
        if email != AUTH_EMAIL:
            abort(403)

    return app
