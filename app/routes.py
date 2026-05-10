"""Routes for opencode-profile-manager."""

import json
from pathlib import Path
from typing import cast

from flask import Flask, Response, g, redirect, render_template, request

from app.backups import BackupManager
from app.config_io import ConfigIO, ConfigPathManager, ParseError
from app.models_catalog import ModelCatalog
from app.profiles import ProfileManager
from app.validation import ValidationEngine

SECRET_KEYS = frozenset({"apiKey", "key", "secret", "token", "password", "api_key"})

def _redact_secrets(obj):
    """Recursively mask secret values, preserving structure."""
    if isinstance(obj, dict):
        return {k: ("***REDACTED***" if k in SECRET_KEYS else _redact_secrets(v)) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_redact_secrets(item) for item in obj]
    return obj


def register(app: Flask) -> None:
    """Register all route blueprints on the Flask app."""

    def _config_io() -> ConfigIO:
        return cast(ConfigIO, app.config.get("CONFIG_IO"))

    def _path_manager() -> ConfigPathManager:
        return cast(ConfigPathManager, app.config.get("CONFIG_PATH_MANAGER"))

    def _read_config() -> tuple[dict | None, ParseError | None]:
        result = _config_io().read()
        if isinstance(result, ParseError):
            return None, result
        return result, None

    def _catalog() -> ModelCatalog:
        return ModelCatalog(Path(__file__).parent.parent)

    # -------------------------------------------------------------------------
    # Dashboard
    # -------------------------------------------------------------------------
    @app.route("/")
    def dashboard():
        """Dashboard overview — config summary, quick actions, status."""
        config_data, parse_error = _read_config()
        config_path = str(_path_manager().config_path)
        config_exists = _path_manager().config_path.exists()

        agent_count = len(config_data.get("agents", [])) if config_data else 0
        mcp_count = len(config_data.get("mcpServers", {})) if config_data else 0
        primary_tier = ModelCatalog.get_cost_tier(config_data.get("model", "")) if config_data else "unknown"
        validation_warnings = 0

        warnings = []
        if parse_error:
            warnings.append(f"Config parse error: {parse_error.message}")
        elif config_data:
            engine = ValidationEngine()
            results = engine.validate(config_data)
            validation_warnings = sum(1 for r in results if r.level == "warning")

        return render_template(
            "dashboard.html",
            config_data=config_data,
            parse_error=parse_error,
            config_path=config_path,
            config_exists=config_exists,
            agent_count=agent_count,
            mcp_count=mcp_count,
            model_tier=primary_tier.replace("_", " ").title() if primary_tier != "unknown" else "Unknown",
            validation_warnings=validation_warnings,
            warnings=warnings,
        )

    # -------------------------------------------------------------------------
    # Agents
    # -------------------------------------------------------------------------
    @app.route("/agents")
    def agents():
        """Agent table with filters and per-agent model dropdowns."""
        config_data, parse_error = _read_config()
        catalog = _catalog()
        all_models = catalog.all_models()

        staged = g.get("staged_agent_changes", [])

        return render_template(
            "agents.html",
            config_data=config_data,
            parse_error=parse_error,
            all_models=all_models,
            staged_changes=staged,
        )

    @app.route("/agents/update-model", methods=["POST"])
    def update_agent_model():
        """Stage a model change for an agent (HTMX)."""
        agent_name = request.form.get("agent_name", "")
        new_model = request.form.get("new_model", "")
        if not agent_name or not new_model:
            return "Invalid request", 400

        config_data, _ = _read_config()
        if not config_data:
            return "No config", 400

        staged = g.get("staged_agent_changes", [])
        staged = [s for s in staged if s["agent_name"] != agent_name]

        old_model = None
        for agent in config_data.get("agents", []):
            if agent.get("name") == agent_name:
                old_model = agent.get("model", "")
                break

        staged.append({"agent_name": agent_name, "old_model": old_model, "new_model": new_model})
        g.staged_agent_changes = staged

        return render_template("partials/agent_row.html", agent_name=agent_name, agent={"name": agent_name, "type": "subagent", "model": new_model}, all_models=_catalog().all_models(), loop=type("Loop", (), {"index0": 0})())

    @app.route("/agents/save-staged", methods=["POST"])
    def save_staged_changes():
        """Apply all staged agent model changes and save to config."""
        staged = g.pop("staged_agent_changes", [])
        if not staged:
            return redirect("/agents")

        config_data, parse_error = _read_config()
        if not config_data or parse_error:
            return "Config error", 400

        for change in staged:
            for agent in config_data.get("agents", []):
                if agent.get("name") == change["agent_name"]:
                    agent["model"] = change["new_model"]

        # Auto-backup before write
        bm = BackupManager(_config_io())
        bm.create()
        bm.rotate(50)

        write_result = _config_io().write(config_data)
        if isinstance(write_result, Exception):
            return f"Write error: {write_result.message}", 500

        return redirect("/agents")

    @app.route("/agents/discard-staged", methods=["POST"])
    def discard_staged_changes():
        """Discard all staged agent model changes."""
        g.pop("staged_agent_changes", None)
        return redirect("/agents")

    # -------------------------------------------------------------------------
    # Profiles
    # -------------------------------------------------------------------------
    @app.route("/profiles", methods=["GET", "POST"])
    def profiles():
        """Profile list with apply, create, duplicate, delete, export, import."""
        config_data, _ = _read_config()
        pm = ProfileManager(_config_io())
        pm.load()
        catalog = _catalog()

        message = None
        exported_profile = None

        if request.method == "POST":
            action = request.form.get("action")
            config_io = _config_io()

            if action == "apply":
                profile_name = request.form.get("profile_name", "")
                profile = pm.get_profile(profile_name)
                if profile:
                    config = config_io.read()
                    if not isinstance(config, Exception):
                        bm = BackupManager(config_io)
                        bm.create()
                        bm.rotate(max_keep=50)
                        modified = pm.apply(profile, config)
                        result = config_io.write(modified)
                        message = f"Profile '{profile_name}' applied." if not isinstance(result, Exception) else f"Failed: {result}"
                    else:
                        message = f"Cannot read config: {config}"
                else:
                    message = f"Profile not found: {profile_name}"

            elif action == "create":
                profile = {
                    "name": request.form.get("name", "").strip(),
                    "description": request.form.get("description", ""),
                    "model": request.form.get("model", ""),
                    "small_model": request.form.get("small_model", ""),
                }
                if profile["name"]:
                    result = pm.save_custom(profile)
                    message = f"Profile '{profile['name']}' saved." if not isinstance(result, Exception) else f"Failed: {result}"
                else:
                    message = "Profile name is required."

            elif action == "duplicate":
                profile_name = request.form.get("profile_name", "")
                new_name = f"{profile_name}-copy"
                result = pm.duplicate(profile_name, new_name)
                message = f"Duplicated as '{new_name}'." if not isinstance(result, Exception) else f"Failed: {result}"

            elif action == "delete":
                profile_name = request.form.get("profile_name", "")
                if pm.delete_custom(profile_name):
                    message = f"Profile '{profile_name}' deleted."
                else:
                    message = f"Failed to delete profile '{profile_name}'."

            elif action == "export":
                profile_name = request.form.get("profile_name", "")
                exported = pm.export_profile(profile_name)
                if exported:
                    exported_profile = json.dumps(exported, indent=2)
                else:
                    message = f"Profile not found: {profile_name}"

            elif action == "import":
                try:
                    profile_json = "{}"
                    if "profile_file" in request.files:
                        file = request.files["profile_file"]
                        if file.filename:
                            profile_json = file.read().decode("utf-8")
                    profile = json.loads(profile_json)
                    result = pm.import_profile(profile)
                    message = f"Profile '{profile.get('name', 'unknown')}' imported." if not isinstance(result, Exception) else f"Failed: {result}"
                except json.JSONDecodeError:
                    message = "Invalid JSON."

        all_profiles = pm.list_profiles()
        predefined = [p for p in all_profiles if p.get("source") == "predefined"]
        custom = [p for p in all_profiles if p.get("source") == "custom"]

        return render_template(
            "profiles.html",
            config_data=config_data,
            predefined_profiles=predefined,
            custom_profiles=custom,
            all_models=catalog.all_models(),
            message=message,
            exported_profile=exported_profile,
        )

    # -------------------------------------------------------------------------
    # Models
    # -------------------------------------------------------------------------
    @app.route("/models")
    def models():
        """Model catalog with cost badges and custom model form."""
        catalog = _catalog()
        all_models = catalog.all_models()

        by_provider: dict[str, list] = {}
        for m in all_models:
            prov = m.provider
            if prov not in by_provider:
                by_provider[prov] = []
            by_provider[prov].append(m)

        return render_template(
            "models.html",
            models_by_provider=by_provider,
            total_models=len(all_models),
            custom_count=len([m for m in all_models if m.is_custom]),
            builtin_count=len([m for m in all_models if not m.is_custom]),
        )

    @app.route("/models/add-custom", methods=["POST"])
    def add_custom_model():
        """Add a custom model to the catalog."""
        model_id = request.form.get("model_id", "").strip()
        provider = request.form.get("provider", "").strip()
        cost_tier = request.form.get("cost_tier", "medium")

        if model_id and provider:
            catalog = _catalog()
            try:
                catalog.add_custom(model_id, provider, cost_tier)
            except ValueError:
                pass

        return redirect("/models")

    @app.route("/models/remove-custom", methods=["POST"])
    def remove_custom_model():
        """Remove a custom model from the catalog."""
        model_id = request.form.get("model_id", "")
        if model_id:
            catalog = _catalog()
            catalog.remove_custom(model_id)
        return redirect("/models")

    # -------------------------------------------------------------------------
    # Validation
    # -------------------------------------------------------------------------
    @app.route("/validation")
    def validation():
        """Validation results with error/warning/info grouping."""
        results = app.config.get("validation_results", [])
        all_passed = all(r.level != "error" for r in results)
        return render_template("validation.html", results=results, all_passed=all_passed)

    @app.route("/validation/run", methods=["POST"])
    def run_validation():
        """Run validation on the current config."""
        config_data, parse_error = _read_config()
        if parse_error or not config_data:
            app.config["validation_results"] = [
                {"level": "error", "message": f"Cannot validate: {parse_error.message if parse_error else 'No config'}", "detail": ""}
            ]
            return redirect("/validation")

        engine = ValidationEngine()
        results = engine.validate(config_data)
        app.config["validation_results"] = [vars(r) for r in results]
        return redirect("/validation")

    # -------------------------------------------------------------------------
    # Backups
    # -------------------------------------------------------------------------
    @app.route("/backups", methods=["GET", "POST"])
    def backups():
        """Backup listing, restore with confirmation, rotation status."""
        config_io = _config_io()
        bm = BackupManager(config_io)
        message = None

        if request.method == "POST":
            action = request.form.get("action")
            backup_path_str = request.form.get("backup_path", "")

            if action == "restore" and backup_path_str:
                from pathlib import Path
                backup_path = Path(backup_path_str)
                resolved = backup_path.resolve()
                if not resolved.is_relative_to(bm.backup_dir.resolve()):
                    message = "Invalid backup path"
                else:
                    restored = bm.restore(backup_path)
                    if isinstance(restored, Exception):
                        message = f"Restore failed: {restored}"
                    else:
                        bm.create()
                        result = config_io.write(restored)
                        message = f"Restored from {backup_path.name}." if not isinstance(result, Exception) else f"Restore failed: {result}"

            elif action == "delete" and backup_path_str:
                from pathlib import Path
                backup_path = Path(backup_path_str)
                resolved = backup_path.resolve()
                if not resolved.is_relative_to(bm.backup_dir.resolve()):
                    message = "Invalid backup path"
                else:
                    try:
                        backup_path.unlink()
                        message = f"Deleted {backup_path.name}."
                    except OSError as e:
                        message = f"Delete failed: {e}"

        backup_list = bm.list()
        return render_template("backups.html", backups=backup_list, message=message)

    @app.route("/backups/view/<backup_path>")
    def view_backup(backup_path: str):
        """View the contents of a backup file."""
        from flask import abort
        config_io = _config_io()
        backup_dir = config_io.backup_path()
        path = backup_dir / backup_path
        resolved = path.resolve()
        if not resolved.is_relative_to(backup_dir.resolve()):
            abort(400)
        if not path.exists():
            return "Backup not found", 404
        try:
            content = path.read_text(encoding="utf-8")
            parsed = json.loads(content)
            return render_template("raw_json.html", config_data=parsed, config_json=json.dumps(parsed, indent=2))
        except (OSError, json.JSONDecodeError):
            return "Cannot read backup", 500

    # -------------------------------------------------------------------------
    # MCP
    # -------------------------------------------------------------------------
    @app.route("/mcp")
    def mcp():
        """Read-only MCP server table."""
        config_data, _ = _read_config()
        mcps_data = config_data.get("mcpServers", {}) if config_data else {}
        return render_template("mcp.html", mcps=mcps_data)

    # -------------------------------------------------------------------------
    # Raw JSON
    # -------------------------------------------------------------------------
    @app.route("/raw_json")
    def raw_json():
        """Read-only syntax-highlighted JSON display."""
        config_data, _ = _read_config()
        safe_data = _redact_secrets(config_data) if config_data else {}
        config_json = json.dumps(safe_data, indent=2)
        return render_template("raw_json.html", config_data=safe_data, config_json=config_json)

    @app.route("/raw_json/download")
    def download_config():
        """Download the raw JSON config file."""
        config_data, _ = _read_config()
        if not config_data:
            return "No config", 400
        data = json.dumps(config_data, indent=2)
        return Response(data, mimetype="application/json", headers={"Content-Disposition": "attachment;filename=opencode.json"})

    # -------------------------------------------------------------------------
    # HTMX partials
    # -------------------------------------------------------------------------
    @app.route("/partials/agent_row/<agent_name>")
    def agent_row_partial(agent_name: str):
        """Return a single agent row for HTMX partial updates."""
        catalog = _catalog()
        config_data, _ = _read_config()
        agent = {"name": agent_name, "type": "subagent", "model": ""}
        if config_data:
            for a in config_data.get("agents", []):
                if a.get("name") == agent_name:
                    agent = a
                    break
        # Fake loop index
        class FakeLoop:
            index0 = 0
        return render_template("partials/agent_row.html", agent_name=agent_name, agent=agent, all_models=catalog.all_models(), loop=FakeLoop())

    @app.route("/partials/diff")
    def diff_partial():
        """Return side-by-side diff HTML for HTMX partial."""
        from app.diffing import generate_diff

        config_io = _config_io()
        original = config_io.read()
        if isinstance(original, dict):
            modified_raw = request.args.get("modified", "")
            if modified_raw and len(modified_raw) <= 10000:
                try:
                    modified = json.loads(modified_raw)
                except Exception:
                    modified = original
            else:
                modified = original
            diff = generate_diff(original, modified)
            return render_template("partials/diff.html", entries=diff.entries)
        return ""


# Convenience wrapper so templates can call get_cost_tier(...) without instantiate
def get_cost_tier(model_id: str) -> str:
    return ModelCatalog.get_cost_tier(model_id)
