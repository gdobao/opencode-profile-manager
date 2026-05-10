"""Security tests for secret exposure, path sandboxing, and no {env:...} expansion."""

import json


class TestSecretExposure:
    """Tests that API keys and secrets are never exposed in the UI."""

    def test_apiKey_not_in_response_body(self, app_client):  # noqa: N802
        """apiKey values should never appear in plain text in any route response."""
        import shutil
        import tempfile
        from pathlib import Path

        from app import create_app
        from app.config_io import ConfigPathManager

        config_with_key = {
            "model": "openai/gpt-4o",
            "agents": [
                {
                    "name": "test-agent",
                    "type": "primary",
                    "model": "openai/gpt-4o",
                    "apiKey": "sk-secret12345abcdef",
                }
            ],
        }

        tmp = tempfile.mkdtemp()
        try:
            config_dir = Path(tmp) / ".config" / "opencode"
            config_dir.mkdir(parents=True, exist_ok=True)
            config_path = config_dir / "opencode.json"
            config_path.write_text(json.dumps(config_with_key), encoding="utf-8")

            path_manager = ConfigPathManager(override=config_path)
            app = create_app(path_manager)
            app.config["TESTING"] = True

            with app.test_client() as client:
                # Hit every route and verify no secret appears in any response
                routes = ["/", "/agents", "/profiles", "/models", "/validation", "/backups", "/mcp", "/raw_json"]
                for route in routes:
                    response = client.get(route)
                    assert response.status_code == 200
                    data = response.data.decode("utf-8")
                    assert "sk-secret12345abcdef" not in data, f"apiKey leaked on route {route}"
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_key_field_not_in_response_body(self, app_client):
        """key fields should never appear in plain text in any route response."""
        import shutil
        import tempfile
        from pathlib import Path

        from app import create_app
        from app.config_io import ConfigPathManager

        config_with_key = {
            "model": "openai/gpt-4o",
            "agents": [
                {
                    "name": "test-agent",
                    "type": "primary",
                    "model": "openai/gpt-4o",
                    "key": "my-secret-key-value",
                }
            ],
        }

        tmp = tempfile.mkdtemp()
        try:
            config_dir = Path(tmp) / ".config" / "opencode"
            config_dir.mkdir(parents=True, exist_ok=True)
            config_path = config_dir / "opencode.json"
            config_path.write_text(json.dumps(config_with_key), encoding="utf-8")

            path_manager = ConfigPathManager(override=config_path)
            app = create_app(path_manager)
            app.config["TESTING"] = True

            with app.test_client() as client:
                routes = ["/", "/agents", "/profiles", "/models", "/validation", "/backups", "/mcp", "/raw_json"]
                for route in routes:
                    response = client.get(route)
                    assert response.status_code == 200
                    data = response.data.decode("utf-8")
                    assert "my-secret-key-value" not in data, f"key field leaked on route {route}"
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_secret_field_not_in_response_body(self, app_client):
        """secret fields should never appear in plain text in any route response."""
        import shutil
        import tempfile
        from pathlib import Path

        from app import create_app
        from app.config_io import ConfigPathManager

        config_with_secret = {
            "model": "openai/gpt-4o",
            "mcpServers": {
                "filesystem": {
                    "transport": "stdio",
                    "command": "npx",
                    "secret": "super-secret-value",
                }
            },
        }

        tmp = tempfile.mkdtemp()
        try:
            config_dir = Path(tmp) / ".config" / "opencode"
            config_dir.mkdir(parents=True, exist_ok=True)
            config_path = config_dir / "opencode.json"
            config_path.write_text(json.dumps(config_with_secret), encoding="utf-8")

            path_manager = ConfigPathManager(override=config_path)
            app = create_app(path_manager)
            app.config["TESTING"] = True

            with app.test_client() as client:
                routes = ["/", "/agents", "/profiles", "/models", "/validation", "/backups", "/mcp", "/raw_json"]
                for route in routes:
                    response = client.get(route)
                    assert response.status_code == 200
                    data = response.data.decode("utf-8")
                    assert "super-secret-value" not in data, f"secret field leaked on route {route}"
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class TestEnvExpansion:
    """Tests that {env:...} is NEVER expanded in the UI."""

    def test_env_var_not_read_from_os_environ(self, app_client):
        """{env:SECRET} must not read values from os.environ."""
        import os

        test_value = "THIS_SHOULD_NEVER_APPEAR"
        original_value = os.environ.get("OPENCODE_TEST_SECRET")
        try:
            os.environ["OPENCODE_TEST_SECRET"] = test_value

            import shutil
            import tempfile
            from pathlib import Path

            from app import create_app
            from app.config_io import ConfigPathManager

            config_with_env = {
                "model": "openai/gpt-4o",
                "agents": [
                    {
                        "name": "test-agent",
                        "type": "primary",
                        "model": "{env:OPENCODE_TEST_SECRET}",
                    }
                ],
            }

            tmp = tempfile.mkdtemp()
            try:
                config_dir = Path(tmp) / ".config" / "opencode"
                config_dir.mkdir(parents=True, exist_ok=True)
                config_path = config_dir / "opencode.json"
                config_path.write_text(json.dumps(config_with_env), encoding="utf-8")

                path_manager = ConfigPathManager(override=config_path)
                app = create_app(path_manager)
                app.config["TESTING"] = True

                with app.test_client() as client:
                    routes = ["/", "/agents", "/profiles", "/models", "/validation", "/backups", "/mcp", "/raw_json"]
                    for route in routes:
                        response = client.get(route)
                        assert response.status_code == 200
                        data = response.data.decode("utf-8")
                        assert test_value not in data, f"os.environ value leaked on route {route}"
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
        finally:
            if original_value is not None:
                os.environ["OPENCODE_TEST_SECRET"] = original_value
            else:
                os.environ.pop("OPENCODE_TEST_SECRET", None)


class TestPathSandboxing:
    """Tests that file paths are sandboxed and cannot escape the config directory."""

    def test_raw_json_only_shows_config_content(self, app_client):
        """Raw JSON route should only display the opencode.json config content."""
        import shutil
        import tempfile
        from pathlib import Path

        from app import create_app
        from app.config_io import ConfigPathManager

        tmp = tempfile.mkdtemp()
        try:
            config_dir = Path(tmp) / ".config" / "opencode"
            config_dir.mkdir(parents=True, exist_ok=True)
            config_path = config_dir / "opencode.json"
            config_data = {"model": "openai/gpt-4o", "agents": []}
            config_path.write_text(json.dumps(config_data), encoding="utf-8")

            # Create a secret file outside config dir
            secret_file = Path(tmp) / "secret.txt"
            secret_file.write_text("super secret data", encoding="utf-8")

            path_manager = ConfigPathManager(override=config_path)
            app = create_app(path_manager)
            app.config["TESTING"] = True

            with app.test_client() as client:
                response = client.get("/raw_json")
                assert response.status_code == 200
                data = response.data.decode("utf-8")
                # Secret file path should not be exposed
                assert "secret.txt" not in data
                # Secret content should not appear
                assert "super secret data" not in data
                # Template should render without crashing
                assert "<!DOCTYPE html>" in data or "<html" in data
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_config_path_not_traversable(self):
        """ConfigPathManager resolves paths within the expected config directory."""
        from app.config_io import ConfigPathManager

        path_manager = ConfigPathManager()
        config_path = path_manager.config_path

        # Path should be within expected config directory
        assert "opencode" in str(config_path)
        assert config_path.name == "opencode.json"


class TestNoDotEnvRead:
    """Tests that .env files are never read by the application."""

    def test_env_file_content_not_in_response(self, app_client):
        """Application should not read from .env files in routes."""
        import shutil
        import tempfile
        from pathlib import Path

        from app import create_app
        from app.config_io import ConfigPathManager

        tmp = tempfile.mkdtemp()
        try:
            config_dir = Path(tmp) / ".config" / "opencode"
            config_dir.mkdir(parents=True, exist_ok=True)
            config_path = config_dir / "opencode.json"
            config_path.write_text(json.dumps({"model": "test"}), encoding="utf-8")

            # Create a .env file with a fake secret
            env_file = Path(tmp) / ".env"
            env_file.write_text("FAKE_SECRET=should_not_be_read\n", encoding="utf-8")

            path_manager = ConfigPathManager(override=config_path)
            app = create_app(path_manager)
            app.config["TESTING"] = True

            with app.test_client() as client:
                routes = ["/", "/agents", "/profiles", "/models", "/validation", "/backups", "/mcp", "/raw_json"]
                for route in routes:
                    response = client.get(route)
                    assert response.status_code == 200
                    data = response.data.decode("utf-8")
                    assert "should_not_be_read" not in data, f".env content leaked on route {route}"
                    assert "FAKE_SECRET" not in data, f".env var name leaked on route {route}"
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
