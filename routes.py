"""Hermes Observatory — routes."""

from flask import Blueprint, render_template, request, jsonify
import hermes_data

bp = Blueprint("main", __name__)


@bp.route("/")
def index():
    """Dashboard overview."""
    overview = hermes_data.overview()
    cost_by_model = hermes_data.cost_by_model()
    cost_by_day = hermes_data.cost_by_day()
    hourly = hermes_data.hourly_activity()
    return render_template(
        "index.html",
        overview=overview,
        cost_by_model=cost_by_model,
        cost_by_day=cost_by_day,
        hourly=hourly,
    )


@bp.route("/sessions")
def sessions_list():
    """Session list with filters."""
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 25, type=int)
    source = request.args.get("source", None)
    model = request.args.get("model", None)

    offset = (page - 1) * per_page
    data = hermes_data.sessions(limit=per_page, offset=offset, source=source, model=model)

    total_pages = (data["total"] + per_page - 1) // per_page
    return render_template(
        "sessions.html",
        sessions=data["sessions"],
        total=data["total"],
        page=page,
        per_page=per_page,
        total_pages=total_pages,
        source=source,
        model=model,
    )


@bp.route("/sessions/<session_id>")
def session_detail(session_id):
    """Session detail with messages."""
    data = hermes_data.session_detail(session_id)
    if not data:
        return render_template("404.html"), 404
    return render_template("detail.html", session=data["session"], messages=data["messages"])


@bp.route("/costs")
def costs():
    """Cost breakdown page."""
    by_model = hermes_data.cost_by_model()
    by_day = hermes_data.cost_by_day()
    by_source = hermes_data.cost_by_source()
    return render_template(
        "costs.html",
        by_model=by_model,
        by_day=by_day,
        by_source=by_source,
    )


@bp.route("/tools")
def tools():
    """Tool usage page."""
    usage = hermes_data.tool_usage()
    return render_template("tools.html", usage=usage)


@bp.route("/profiles")
def profiles_list():
    """Hermes profiles page."""
    profiles = hermes_data.profiles()
    return render_template("profiles.html", profiles=profiles)


# ── JSON API ─────────────────────────────────────────────────────────

@bp.route("/api/overview")
def api_overview():
    return jsonify(hermes_data.overview())


@bp.route("/api/sessions")
def api_sessions():
    limit = request.args.get("limit", 25, type=int)
    offset = request.args.get("offset", 0, type=int)
    return jsonify(hermes_data.sessions(limit=limit, offset=offset))


@bp.route("/api/costs")
def api_costs():
    return jsonify({
        "by_model": hermes_data.cost_by_model(),
        "by_day": hermes_data.cost_by_day(),
        "by_source": hermes_data.cost_by_source(),
    })


@bp.route("/api/tools")
def api_tools():
    return jsonify(hermes_data.tool_usage())
