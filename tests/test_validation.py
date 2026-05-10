"""Tests for the Validation Engine."""

import pytest
from app.validation import ValidationEngine, ValidationResult


VALID_CFG = {
    "model": "openai/gpt-4o",
    "small_model": "openai/gpt-4o-mini",
    "agents": [
        {"name": "sdd-architect", "type": "primary", "model": "anthropic/claude-sonnet-4"},
        {"name": "sdd-coder", "type": "subagent", "model": "openai/gpt-4o"},
    ],
    "mcpServers": {
        "filesystem": {
            "transport": "stdio",
            "command": "npx",
            "args": ["-y", "@modelcontextprotocol/server-filesystem", "./projects"],
        }
    },
}


class TestValidationEngine:
    def test_validate_valid_config(self):
        engine = ValidationEngine()
        results = engine.validate(VALID_CFG)
        assert isinstance(results, list)
        assert all(isinstance(r, ValidationResult) for r in results)

    def test_check_structure_rejects_non_dict(self):
        engine = ValidationEngine()
        results = engine.validate("not-a-dict")
        assert any(r.level == "error" for r in results)

    def test_check_required_fields_warns_missing_model(self):
        engine = ValidationEngine()
        results = engine.validate({"agents": []})
        assert any("model" in r.message.lower() for r in results)

    def test_check_agent_models_warns_missing_model(self):
        engine = ValidationEngine()
        cfg = {"agents": [{"name": "bad-agent"}]}
        results = engine.validate(cfg)
        assert any("warning" in r.level.lower() and "model" in r.message.lower() for r in results)

    def test_check_openai_usage_info(self):
        engine = ValidationEngine()
        results = engine.validate(VALID_CFG)
        assert any("openai" in r.message.lower() for r in results)

    def test_check_mcp_keys_warns_missing_transport(self):
        engine = ValidationEngine()
        cfg = {"mcpServers": {"test": {"command": "npx"}}}
        results = engine.validate(cfg)
        assert any("warning" in r.level.lower() for r in results)

    def test_check_mcp_keys_warns_missing_command(self):
        engine = ValidationEngine()
        cfg = {"mcpServers": {"test": {"transport": "stdio"}}}
        results = engine.validate(cfg)
        assert any("warning" in r.level.lower() and "command" in r.message.lower() for r in results)

    def test_validate_list_config_returns_info(self):
        engine = ValidationEngine()
        results = engine.validate([{"name": "profile"}])
        assert any(r.level == "info" for r in results)


class TestValidationResult:
    def test_validation_result_dataclass(self):
        r = ValidationResult(level="info", message="test message", detail="extra")
        assert r.level == "info"
        assert r.message == "test message"
        assert r.detail == "extra"

    def test_validation_result_default_detail(self):
        r = ValidationResult(level="warning", message="test")
        assert r.detail == ""
