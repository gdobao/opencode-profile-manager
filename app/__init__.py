"""Flask application factory for opencode-profile-manager."""

from flask import Flask

from app.config_io import ConfigIO, ConfigPathManager
from app.models_catalog import ModelCatalog


def create_app(config_path: ConfigPathManager | None = None) -> Flask:
    """Create and configure the Flask application."""
    app = Flask(__name__)
    app.config["SECRET_KEY"] = "dev-secret-do-not-use-in-production"

    # Config path manager and ConfigIO instances
    config_path_manager: ConfigPathManager
    if config_path is not None:
        config_path_manager = config_path
    else:
        config_path_manager = ConfigPathManager()
    app.config["CONFIG_PATH_MANAGER"] = config_path_manager
    app.config["CONFIG_IO"] = ConfigIO(config_path_manager)

    # Make get_cost_tier available in all templates as a global
    app.jinja_env.globals["get_cost_tier"] = ModelCatalog.get_cost_tier

    # Register routes
    from app import routes  # noqa: F401
    routes.register(app)

    return app
