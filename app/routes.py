"""Route implementations for opencode-profile-manager."""

from flask import Flask, render_template, jsonify, request


def register(app: Flask) -> None:
    """Register all route blueprints on the Flask app."""

    @app.route("/")
    def dashboard():
        """Dashboard overview — config summary, quick actions, status."""
        return render_template("dashboard.html")

    @app.route("/agents")
    def agents():
        """Agent table with filters and per-agent model dropdowns."""
        return render_template("agents.html")

    @app.route("/profiles")
    def profiles():
        """Profile list with apply, create, edit, duplicate, export, import."""
        return render_template("profiles.html")

    @app.route("/models")
    def models():
        """Model catalog with cost badges and custom model form."""
        from app.models_catalog import ModelCatalog
        catalog = ModelCatalog()
        return render_template(
            "models.html",
            models=catalog.all_models(),
        )

    @app.route("/validation")
    def validation():
        """Validation results with error/warning/info grouping."""
        from app.config_io import ConfigIO
        from app.validation import build_validation_registry, ValidationEngine

        config_io: ConfigIO = app.config["CONFIG_IO"]
        result = config_io.read()
        if isinstance(result, dict):
            config = result
        else:
            config = {}

        registry = build_validation_registry()
        engine = ValidationEngine(registry)
        results = engine.validate(config)

        all_passed = all(r.level == "info" for r in results)

        return render_template(
            "validation.html",
            results=results,
            all_passed=all_passed,
        )

    @app.route("/backups")
    def backups():
        """Backup listing, restore with confirmation, rotation status."""
        return render_template("backups.html")

    @app.route("/mcp")
    def mcp():
        """Read-only MCP server table."""
        return render_template("mcp.html")

    @app.route("/raw_json")
    def raw_json():
        """Read-only syntax-highlighted JSON display."""
        return render_template("raw_json.html")

    # HTMX partials
    @app.route("/partials/agent_row/<agent_name>")
    def agent_row(agent_name: str):
        """Return a single agent row for HTMX partial updates."""
        return render_template("partials/agent_row.html")

    @app.route("/partials/diff")
    def diff_partial():
        """Return side-by-side diff HTML for HTMX partial."""
        from app.config_io import ConfigIO
        from app.diffing import generate_diff

        config_io: ConfigIO = app.config["CONFIG_IO"]
        original = config_io.read()
        if isinstance(original, dict):
            # For demo, use modified from query param JSON
            modified_raw = request.args.get("modified")
            if modified_raw:
                import json
                try:
                    modified = json.loads(modified_raw)
                except Exception:
                    modified = {}
            else:
                modified = original
            diff = generate_diff(original, modified)
            return render_template(
                "partials/diff.html",
                entries=diff.entries,
            )
        return ""

    @app.route("/partials/model_catalog", methods=["GET"])
    def model_catalog_partial():
        """Return filtered model catalog rows as HTMX partial."""
        from app.models_catalog import ModelCatalog

        catalog = ModelCatalog()
        provider = request.args.get("provider-filter", "")
        tier = request.args.get("tier-filter", "")
        query = request.args.get("model-filter", "").lower()

        models = catalog.all_models()
        if provider:
            models = [m for m in models if m.provider == provider]
        if tier:
            models = [m for m in models if m.cost_tier == tier]
        if query:
            models = [m for m in models if query in m.id.lower()]

        return render_template(
            "partials/model_table_rows.html",
            models=models,
        )

    @app.route("/partials/model_catalog", methods=["POST"])
    def model_catalog_add():
        """Add a custom model via HTMX."""
        from app.models_catalog import ModelCatalog

        catalog = ModelCatalog()
        model_id = request.form.get("model_id", "").strip()
        provider = request.form.get("provider", "").strip()
        cost_tier = request.form.get("cost_tier", "").strip()

        if not model_id or not provider or cost_tier not in {"cheap", "medium", "expensive", "very_expensive"}:
            return "Invalid model data", 400

        entry = catalog.add_custom(model_id, provider, cost_tier)
        models = catalog.all_models()
        return render_template(
            "partials/model_table_rows.html",
            models=models,
        )

    @app.route("/partials/model_catalog/<model_id>", methods=["DELETE"])
    def model_catalog_remove(model_id: str):
        """Remove a custom model via HTMX."""
        from app.models_catalog import ModelCatalog

        catalog = ModelCatalog()
        catalog.remove_custom(model_id)
        return ""
