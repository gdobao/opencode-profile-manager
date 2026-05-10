"""Route stubs for opencode-profile-manager.

All routes are registered here. Implementation follows in later PRs.
"""

from flask import Flask


def register(app: Flask) -> None:
    """Register all route blueprints on the Flask app."""

    @app.route("/")
    def dashboard():
        """Dashboard overview — config summary, quick actions, status."""
        from flask import render_template
        return render_template("dashboard.html")

    @app.route("/agents")
    def agents():
        """Agent table with filters and per-agent model dropdowns."""
        from flask import render_template
        return render_template("agents.html")

    @app.route("/profiles")
    def profiles():
        """Profile list with apply, create, edit, duplicate, export, import."""
        from flask import render_template
        return render_template("profiles.html")

    @app.route("/models")
    def models():
        """Model catalog with cost badges and custom model form."""
        from flask import render_template
        return render_template("models.html")

    @app.route("/validation")
    def validation():
        """Validation results with error/warning/info grouping."""
        from flask import render_template
        return render_template("validation.html")

    @app.route("/backups")
    def backups():
        """Backup listing, restore with confirmation, rotation status."""
        from flask import render_template
        return render_template("backups.html")

    @app.route("/mcp")
    def mcp():
        """Read-only MCP server table."""
        from flask import render_template
        return render_template("mcp.html")

    @app.route("/raw_json")
    def raw_json():
        """Read-only syntax-highlighted JSON display."""
        from flask import render_template
        return render_template("raw_json.html")

    # HTMX partials
    @app.route("/partials/agent_row/<agent_name>")
    def agent_row(agent_name: str):
        """Return a single agent row for HTMX partial updates."""
        ...

    @app.route("/partials/diff")
    def diff_partial():
        """Return side-by-side diff HTML for HTMX partial."""
        ...
