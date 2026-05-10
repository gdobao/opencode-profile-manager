# AGENTS.md — opencode-profile-manager

Local Flask 3.1 web app to manage `~/.config/opencode/opencode.json`. Runs on `http://127.0.0.1:5055`.

## Stack

Python 3.12+, Flask 3.1, Jinja2, HTMX. Package manager: `uv`. Tests: `pytest`. Lint: `ruff`. Types: `pyright`.

## Commands

```bash
uv sync                                                      # Install dependencies
uv run flask --app app run --debug --port 5055               # Dev server
uv run pytest                                                # All tests
uv run pytest tests/test_config_io.py -v                     # Single test file
uv run ruff check .                                          # Lint
uv run pyright .                                             # Type check
```

`uv run` prefix is mandatory — the project has no system installs. The LSP may report import errors (flask, pytest); ignore them, everything works via `uv run`.

## Architecture

Entrypoint: `app/__init__.py` → `create_app()`. All modules are flat under `app/` with no subpackages.

| File | Responsibility |
|------|---------------|
| `app/config_io.py` | Read, validate, atomic-write `opencode.json`. `ConfigPathManager` for path resolution. |
| `app/backups.py` | `BackupManager`: create timestamped backups, rotate (keep 50), restore with path sandbox. |
| `app/profiles.py` | `ProfileManager`: 6 predefined + custom CRUD + apply logic. |
| `app/models_catalog.py` | `ModelCatalog`: built-in models by provider, cost tiers, custom additions. |
| `app/validation.py` | `ValidationEngine`: rule registry, `ValidationResult` dataclass, runs all rules. |
| `app/diffing.py` | `DiffEngine`: JSON diff with highlight markers for pre-save preview. |
| `app/routes.py` | All route handlers. Uses `flask.g` for staged changes, never `app.config`. |

## Key Conventions

### JSON writes
`sort_keys=False` in ALL `json.dumps()` calls — preserves user's key order. 2-space indent. Never reorder the config.

### Atomic writes
Write to `.{filename}.tmp` first, then `shutil.move()` to target. Clean up `.tmp` on failure. Auto-backup BEFORE every write. Both `config_io.py` and `profiles.py` follow this pattern.

### Error classes
`ParseError(Exception)` and `WriteError(Exception)` in `config_io.py`. They ARE `Exception` subclasses — use `isinstance(x, Exception)` to catch. NEVER pass these to `json.dumps()` or template rendering.

### Secret handling
`_redact_secrets()` in `routes.py` masks values under keys: `apiKey`, `key`, `secret`, `token`, `password`, `api_key` → replaces with `"***REDACTED***"`. Preserves structure. Apply to every endpoint that renders or downloads config JSON. NEVER expand `{env:...}` references — pass through literally.

### Path sandboxing
All file ops sandboxed within `~/.config/opencode`. Guard: `resolved.is_relative_to(allowed_dir.resolve())`. Applied in backup restore/delete/view and config read/write.

### Profile apply
Only modifies `model` fields. Never touches `prompt`, `tools`, or `permission`. Shows diff before save. Warns on non-existent agents and `openai/` model usage.

### Staged changes
Use `flask.g` (thread-safe per-request) for `staged_agent_changes`. Do NOT use `app.config` for transient state.

## Template Resolution

Flask resolves templates from `app/templates/` (because `Flask(__name__)` with `__name__="app"`).

**Important**: The project-root `templates/` directory is labeled "source of truth" but is currently OUT OF SYNC with `app/templates/`:
- `app/templates/mcp.html` vs `templates/mcps.html` — different filenames
- `app/templates/base.html` is missing from `templates/`
- `app/templates/partials/diff.html` is missing from `templates/partials/`

When editing templates, update `app/templates/` first (what Flask actually loads), then sync to `templates/`. The route is `/mcp`, the template is `mcp.html` (singular).

## Security Rules

- No `.env` file reading
- No API key display — redact via `_redact_secrets()` before any render or download
- No `{env:...}` expansion — pass through literally
- Path sandbox — all file access restricted to `~/.config/opencode`
- No auto-activating MCPs — especially `filesystem`
- Backup before every save — no exceptions
- Confirmation required before any destructive action (restore, delete backup, apply profile)

## Known Risks (Accepted)

| Endpoint | Risk | Reason Accepted |
|----------|------|----------------|
| `/raw-json/download` | Downloads config without secret redaction | Localhost only |
| `/backups/view/<path>` | Renders backup without secret redaction | Localhost only |

If deploying beyond localhost, apply `_redact_secrets()` to both endpoints first.

## Testing

All tests run via `uv run pytest`. Flask test client for integration tests. Fixtures in `tests/fixtures/` with sample config files.

One stale assertion exists: `tests/test_models_catalog.py` line ~35 asserts `"anthropic/claude-sonnet-4-20250514"` exists in model IDs, but that model was removed as a duplicate of `claude-opus-4-20250514`. If tests fail after model catalog changes, check this one first.
