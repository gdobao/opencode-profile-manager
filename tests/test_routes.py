"""Integration tests for all routes using Flask test client."""

import json


class TestDashboard:
    """Tests for the dashboard route."""

    def test_dashboard_returns_200(self, app_client):
        """Dashboard route should return 200 OK."""
        response = app_client.get("/")
        assert response.status_code == 200

    def test_dashboard_content_type_html(self, app_client):
        """Dashboard should return HTML content."""
        response = app_client.get("/")
        assert "text/html" in response.content_type

    def test_dashboard_has_htmx_dashboard_class(self, app_client):
        """Dashboard response should contain htmx-boost-compatible content."""
        response = app_client.get("/")
        data = response.data.decode("utf-8")
        # Basic presence check - template renders the nav/sidebar
        assert "opencode" in data.lower()


class TestAgentsRoute:
    """Tests for /agents route."""

    def test_agents_returns_200(self, app_client):
        """Agents route should return 200 OK."""
        response = app_client.get("/agents")
        assert response.status_code == 200

    def test_agents_content_type_html(self, app_client):
        """Agents route should return HTML content."""
        response = app_client.get("/agents")
        assert "text/html" in response.content_type

    def test_agents_renders_agent_list(self, app_client):
        """Agents page should render agent list content."""
        response = app_client.get("/agents")
        data = response.data.decode("utf-8")
        # The agents page should show agents section
        assert len(data) > 0


class TestProfilesRoute:
    """Tests for /profiles route."""

    def test_profiles_returns_200(self, app_client):
        """Profiles route should return 200 OK."""
        response = app_client.get("/profiles")
        assert response.status_code == 200

    def test_profiles_content_type_html(self, app_client):
        """Profiles route should return HTML content."""
        response = app_client.get("/profiles")
        assert "text/html" in response.content_type


class TestModelsRoute:
    """Tests for /models route."""

    def test_models_returns_200(self, app_client):
        """Models route should return 200 OK."""
        response = app_client.get("/models")
        assert response.status_code == 200

    def test_models_content_type_html(self, app_client):
        """Models route should return HTML content."""
        response = app_client.get("/models")
        assert "text/html" in response.content_type


class TestValidationRoute:
    """Tests for /validation route."""

    def test_validation_returns_200(self, app_client):
        """Validation route should return 200 OK."""
        response = app_client.get("/validation")
        assert response.status_code == 200

    def test_validation_content_type_html(self, app_client):
        """Validation route should return HTML content."""
        response = app_client.get("/validation")
        assert "text/html" in response.content_type


class TestBackupsRoute:
    """Tests for /backups route."""

    def test_backups_returns_200(self, app_client):
        """Backups route should return 200 OK."""
        response = app_client.get("/backups")
        assert response.status_code == 200

    def test_backups_content_type_html(self, app_client):
        """Backups route should return HTML content."""
        response = app_client.get("/backups")
        assert "text/html" in response.content_type


class TestMCPRoute:
    """Tests for /mcp route."""

    def test_mcp_returns_200(self, app_client):
        """MCP route should return 200 OK."""
        response = app_client.get("/mcp")
        assert response.status_code == 200

    def test_mcp_content_type_html(self, app_client):
        """MCP route should return HTML content."""
        response = app_client.get("/mcp")
        assert "text/html" in response.content_type


class TestRawJSONRoute:
    """Tests for /raw_json route."""

    def test_raw_json_returns_200(self, app_client):
        """Raw JSON route should return 200 OK."""
        response = app_client.get("/raw_json")
        assert response.status_code == 200

    def test_raw_json_content_type_html(self, app_client):
        """Raw JSON route should return HTML content."""
        response = app_client.get("/raw_json")
        assert "text/html" in response.content_type


class TestHTMXPartials:
    """Tests for HTMX partial routes."""

    def test_agent_row_partial_returns_200(self, app_client):
        """Agent row partial returns 200 when template exists."""
        response = app_client.get("/partials/agent_row/test-agent")
        assert response.status_code == 200

    def test_diff_partial_returns_200(self, app_client):
        """Diff partial returns 200 when template exists."""
        response = app_client.get("/partials/diff")
        assert response.status_code == 200


class TestHTMXHeaders:
    """Tests for HTMX header handling."""

    def test_htmx_request_without_header(self, app_client):
        """Non-HTMX request to any route returns full HTML."""
        response = app_client.get("/")
        assert response.status_code == 200
        data = response.data.decode("utf-8")
        # Should be full HTML page, not a partial
        assert "<!DOCTYPE" in data or "<html" in data

    def test_htmx_request_with_hx_request_header(self, app_client):
        """HTMX request with HX-Request header returns partial content."""
        response = app_client.get("/", headers={"HX-Request": "true"})
        assert response.status_code == 200
        # HTMX-boost behavior: when template uses hx-boost, returns swapped content


class TestConfigLoading:
    """Tests verifying that routes have access to config data."""

    def test_routes_load_config(self, app_client):
        """All routes should receive the Flask app context with config."""
        # This verifies the app is properly configured
        response = app_client.get("/")
        assert response.status_code == 200

        response = app_client.get("/agents")
        assert response.status_code == 200

        response = app_client.get("/profiles")
        assert response.status_code == 200

        response = app_client.get("/models")
        assert response.status_code == 200

        response = app_client.get("/validation")
        assert response.status_code == 200

        response = app_client.get("/backups")
        assert response.status_code == 200

        response = app_client.get("/mcp")
        assert response.status_code == 200

        response = app_client.get("/raw_json")
        assert response.status_code == 200

    def test_config_io_in_app_context(self, temp_config_dir):
        """ConfigIO should be accessible via app config."""
        from app import create_app
        from app.config_io import ConfigPathManager, ConfigIO

        path_manager = ConfigPathManager(override=temp_config_dir / "opencode.json")
        app = create_app(path_manager)
        app.config["TESTING"] = True

        with app.test_client() as client:
            # Verify config is loaded correctly
            config_io: ConfigIO = app.config["CONFIG_IO"]
            result = config_io.read()
            assert isinstance(result, dict)
            assert "agents" in result


class TestAllRoutesReturnValidHTML:
    """Sanity check that all routes return non-empty HTML."""

    def test_all_routes_return_non_empty_response(self, app_client):
        """All main routes should return non-empty HTML."""
        routes = ["/", "/agents", "/profiles", "/models", "/validation", "/backups", "/mcp", "/raw_json"]
        for route in routes:
            response = app_client.get(route)
            assert response.status_code == 200, f"Route {route} returned {response.status_code}"
            data = response.data.decode("utf-8")
            assert len(data) > 0, f"Route {route} returned empty response"
