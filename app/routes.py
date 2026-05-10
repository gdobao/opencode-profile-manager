"""Routes for opencode-profile-manager."""

from flask import Flask, redirect, render_template, request, session

from app.backups import BackupManager
from app.config_io import ConfigIO, ConfigPathManager
from app.profiles import ProfileManager


def register(app: Flask) -> None:
    """Register all route blueprints on the Flask app."""

    def _get_config_io(app: Flask) -> ConfigIO:
        return app.config.get("CONFIG_IO")

    def _get_profile_manager(app: Flask) -> ProfileManager:
        config_io = _get_config_io(app)
        return ProfileManager(config_io)

    def _get_backup_manager(app: Flask) -> BackupManager:
        config_io = _get_config_io(app)
        return BackupManager(config_io)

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
        config_io = _get_config_io(app)
        pm = ProfileManager(config_io)
        pm.load()

        message = None
        exported_profile = None

        if request.method == "POST":
            action = request.form.get("action")
            config_io = _get_config_io(app)

            if action == "apply":
                profile_name = request.form.get("profile_name")
                profile = pm.get_profile(profile_name)
                if profile:
                    config = config_io.read()
                    if not isinstance(config, Exception):
                        # Auto-backup before modifying
                        bm = BackupManager(config_io)
                        bm.create()
                        bm.rotate(max_keep=50)

                        modified = pm.apply(profile, config)
                        result = config_io.write(modified)
                        if isinstance(result, Exception):
                            message = f"Failed to apply profile: {result}"
                        else:
                            message = f"success: Profile '{profile_name}' applied."
                    else:
                        message = f"Cannot read config: {config}"
                else:
                    message = f"Profile not found: {profile_name}"

            elif action == "create":
                profile = {
                    "name": request.form.get("name"),
                    "description": request.form.get("description", ""),
                    "model": request.form.get("model", ""),
                    "small_model": request.form.get("small_model", ""),
                }
                if profile["name"]:
                    result = pm.save_custom(profile)
                    message = f"success: Profile '{profile['name']}' saved." if not isinstance(result, Exception) else f"Failed: {result}"
                else:
                    message = "Profile name is required."

            elif action == "duplicate":
                profile_name = request.form.get("profile_name")
                new_name = f"{profile_name}-copy"
                result = pm.duplicate(profile_name, new_name)
                message = f"success: Duplicated as '{new_name}'." if not isinstance(result, Exception) else f"Failed: {result}"

            elif action == "delete":
                profile_name = request.form.get("profile_name")
                if pm.delete_custom(profile_name):
                    message = f"success: Profile '{profile_name}' deleted."
                else:
                    message = f"Failed to delete profile '{profile_name}'."

            elif action == "export":
                profile_name = request.form.get("profile_name")
                exported = pm.export_profile(profile_name)
                if exported:
                    import json
                    exported_profile = json.dumps(exported, indent=2)
                else:
                    message = f"Profile not found: {profile_name}"

            elif action == "import":
                try:
                    import json
                    profile = json.loads(request.form.get("profile_json", "{}"))
                    result = pm.import_profile(profile)
                    message = f"success: Profile '{profile.get('name', 'unknown')}' imported." if not isinstance(result, Exception) else f"Failed to import: {result}"
                except json.JSONDecodeError:
                    message = "Invalid JSON. Please check your input."

        profiles = pm.list_profiles()
        return render_template("profiles.html", profiles=profiles, message=message, exported_profile=exported_profile)

    @app.route("/models")
    def models():
        """Model catalog with cost badges and custom model form."""
        return render_template("models.html")

    @app.route("/validation")
    def validation():
        """Validation results with error/warning/info grouping."""
        return render_template("validation.html")

    @app.route("/backups")
    def backups():
        """Backup listing, restore with confirmation, rotation status."""
        config_io = _get_config_io(app)
        bm = BackupManager(config_io)
        message = None

        if request.method == "POST":
            action = request.form.get("action")
            backup_path_str = request.form.get("backup_path", "")

            if action == "restore" and backup_path_str:
                from pathlib import Path
                backup_path = Path(backup_path_str)
                restored = bm.restore(backup_path)
                if isinstance(restored, Exception):
                    message = f"Restore failed: {restored}"
                else:
                    # Auto-backup before restoring
                    bm.create()
                    result = config_io.write(restored)
                    message = f"success: Restored from {backup_path.name}." if not isinstance(result, Exception) else f"Restore failed: {result}"

            elif action == "delete" and backup_path_str:
                from pathlib import Path
                backup_path = Path(backup_path_str)
                try:
                    backup_path.unlink()
                    message = f"success: Deleted {backup_path.name}."
                except OSError as e:
                    message = f"Delete failed: {e}"

        backup_list = bm.list()
        return render_template("backups.html", backups=backup_list, message=message)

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