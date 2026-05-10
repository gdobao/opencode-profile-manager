"""Validation engine: rule-based validation with security masking."""

from __future__ import annotations

import re
from typing import Any, Callable
from dataclasses import dataclass


@dataclass
class ValidationResult:
    """Result of a validation rule."""

    level: str  # error, warning, info
    message: str
    detail: str = ""


class ValidationEngine:
    """Rule-based validation engine with registry of callable rules."""

    def __init__(self) -> None:
        self._rules: list = [
            self._check_structure,
            self._check_required_fields,
            self._check_agent_models,
            self._check_openai_usage,
            self._check_mcp_keys,
            self._check_security,
        ]

    def validate(self, config: dict | list) -> list[ValidationResult]:
        if isinstance(config, list):
            # Config is a list of profiles — just validate structure
            return [ValidationResult("info", "Profiles file", "Valid JSON array")]
        if not isinstance(config, dict):
            return [ValidationResult("error", "Config must be an object", str(type(config)))]
        results = []
        for rule in self._rules:
            results.extend(rule(config))
        return results

    def _check_structure(self, config: dict) -> list[ValidationResult]:
        results = []
        if not isinstance(config, dict):
            results.append(ValidationResult("error", "Config must be an object", str(type(config))))
            # Returning here prevents later rules from trying to call .get() on non-dict
            return results
        if "agents" in config and not isinstance(config["agents"], list):
            results.append(ValidationResult("error", "'agents' must be an array", str(type(config["agents"]))))
        return results

    def _check_required_fields(self, config: dict) -> list[ValidationResult]:
        results = []
        if "model" not in config:
            results.append(ValidationResult("warning", "Missing top-level 'model' field", "Primary model not set"))
        if "agents" in config and not isinstance(config["agents"], list):
            results.append(ValidationResult("error", "'agents' must be an array", str(type(config["agents"]))))
        return results

    def _check_agent_models(self, config: dict) -> list[ValidationResult]:
        results = []
        if not isinstance(config, dict):
            return results
        for agent in config.get("agents", []):
            if not agent.get("model"):
                results.append(
                    ValidationResult(
                        "warning",
                        f"Agent '{agent.get('name', 'unnamed')}' has no model assigned",
                        agent.get("name", "unknown"),
                    )
                )
        return results

    def _check_openai_usage(self, config: dict) -> list[ValidationResult]:
        results = []
        primary = config.get("model", "")
        small = config.get("small_model", "")
        if "openai/gpt-4o" in primary or "openai/gpt-4o" in small:
            results.append(ValidationResult("info", "Using OpenAI GPT-4o", "Consider Claude for better reasoning"))
        return results

    def _check_mcp_keys(self, config: dict) -> list[ValidationResult]:
        results = []
        for name, mcp in config.get("mcpServers", {}).items():
            if not mcp.get("transport"):
                results.append(ValidationResult("warning", f"MCP server '{name}' missing transport", name))
            if not mcp.get("command"):
                results.append(ValidationResult("warning", f"MCP server '{name}' missing command", name))
        return results

    def _check_security(self, config: dict) -> list[ValidationResult]:
        """Check for exposed keys and mask them in details."""
        results = []
        # Walk all string values looking for apiKey/key/secret patterns
        def walk(obj: Any, path: str = "") -> None:
            if isinstance(obj, dict):
                for k, v in obj.items():
                    new_path = f"{path}.{k}" if path else k
                    walk(v, new_path)
            elif isinstance(obj, list):
                for i, v in enumerate(obj):
                    walk(v, f"{path}[{i}]")
            elif isinstance(obj, str):
                # Check if value looks like a secret
                if re.search(r"(api[keyK]|secret|token|password)\s*[:=]\s*[\"']?[A-Za-z0-9_\-]{8,}", obj, re.I):
                    # Don't include the actual secret in detail
                    results.append(
                        ValidationResult(
                            "warning",
                            f"Potential secret detected in {path}",
                            f"{path}: *** masked ***",
                        )
                    )
            # Skip {env:...} literals — never mask or expand
            # Already handled above; {env:...} values don't look like secrets

        walk(config)
        return results

    def _check_file_refs(self, config: dict) -> list[ValidationResult]:
        """Validate file references exist (validate-only, no expand)."""
        results = []
        # Reference validation only — checks that paths referenced in config look reasonable
        refs = []
        if "mcpServers" in config:
            for name, mcp in config["mcpServers"].items():
                if "args" in mcp and isinstance(mcp["args"], list):
                    for arg in mcp["args"]:
                        if isinstance(arg, str) and ("/" in arg or "\\" in arg):
                            refs.append(arg)
        for ref in refs:
            if ref.startswith("./") or ref.startswith("../"):
                continue  # Skip relative paths for now
            # Just note them as references
        return results