# AGENTS.md — opencode-profile-manager

## Project

Local Flask web app to manage `~/.config/opencode/opencode.json` visually.
Run on `http://127.0.0.1:5055`.

## Stack

| Component | Technology |
|-----------|------------|
| Runtime | Python 3.12+ |
| Framework | Flask 3.1 |
| Templates | Jinja2 |
| Frontend | HTMX |
| Package Manager | uv |
| Test Runner | pytest |
| Linter | ruff |
| Type Checker | pyright |

## Commands

```bash
uv sync                          # Install dependencies
uv run flask --app app run --debug --port 5055  # Start dev server
uv run pytest                    # Run all tests
uv run pytest tests/test_config_io.py -v       # Run single test file
uv run ruff check .              # Lint
uv run pyright .                 # Type check
```

## Architecture

```
opencode-profile-manager/
├── app/
│   ├── __init__.py          # Flask app factory (create_app)
│   ├── routes.py            # All route handlers
│   ├── config_io.py         # ConfigIO: read/validate/atomic-write
│   ├── backups.py           # BackupManager: create/rotate/restore
│   ├── profiles.py          # ProfileManager: predefined + custom CRUD
│   ├── models_catalog.py    # ModelCatalog: built-in + custom models
│   ├── diffing.py           # DiffEngine: JSON diff with highlight
│   ├── validation.py        # ValidationEngine: rule-based validator
│   └── templates/           # Jinja2 templates (Flask resolves here)
├── templates/               # Full templates (source of truth, copied to app/templates/)
├── static/app.css           # Technical panel aesthetic
├── tests/                   # Unit + integration + security tests
├── pyproject.toml
├── profiles.example.json    # Example predefined profiles
└── README.md
```

## Key Conventions

### JSON Preservation
- `sort_keys=False` in ALL `json.dumps()` calls — preserves key insertion order
- 2-space indent
- Never reorder or reformat user's config beyond what's necessary

### Atomic Writes
- Write to `.tmp` file first, then `shutil.move()` to target
- Clean up `.tmp` on failure
- Auto-backup BEFORE every write

### Error Classes
- `ParseError` and `WriteError` inherit from `Exception`
- Use `isinstance(x, Exception)` to detect them in callers
- Never pass error objects to `json.dumps()` or template rendering

### Secret Handling
- `_redact_secrets()` in `routes.py` masks values under keys: `apiKey`, `key`, `secret`, `token`, `password`, `api_key`
- Replace values with `"***REDACTED***"` — keep structure intact
- Apply to ALL endpoints that render or download config JSON
- NEVER expand `{env:...}` references — pass through literally

### Path Sandboxing
- All file operations sandboxed within `~/.config/opencode`
- Use `resolved.is_relative_to(allowed_dir.resolve())` before any file access
- Applied in: backup restore/delete/view, config read/write

### Profile Apply
- Only changes `model` fields — never touches `prompt`, `tools`, `permission`
- Shows diff before save
- Warns if profile references non-existent agents
- Warns if profile uses `openai/` models (cost warning)

## Template Resolution

Flask resolves templates from `app/templates/` (because `Flask(__name__)` with `__name__="app"`).

The project-root `templates/` directory contains the **source of truth** — full templates with all features. The `app/templates/` copies should match. If you edit a template, update BOTH locations or configure Flask to use the root `templates/` directory.

## Security Rules

| Rule | Detail |
|------|--------|
| No `.env` reading | Never load or parse `.env` files |
| No API key display | Redact all secret fields before rendering |
| No `{env:...}` expansion | Pass through literally, never resolve |
| Path sandbox | Only access files within `~/.config/opencode` |
| No auto-activating MCPs | Especially `filesystem` — never enable automatically |
| Backup before save | Every write MUST create a timestamped backup first |
| Confirm before destructive | Restore, delete backup, apply profile — all require confirmation |

## Known Risks (Accepted)

| Issue | Severity | Detail |
|-------|----------|--------|
| `/raw_json/download` | CRITICAL | Downloads config without redacting secrets |
| `/backups/view/<path>` | CRITICAL | Renders backup without redacting secrets |

These are accepted because the app runs on localhost only. If deployed beyond localhost, fix by applying `_redact_secrets()` before rendering/downloading.

## Testing

- 119 tests total (118 pass, 1 stale assertion on model catalog)
- Fixtures in `tests/fixtures/` with sample `opencode.json` files
- Integration tests via Flask test client
- Security tests verify no secret exposure across routes
- Run with `uv run pytest`

## Model Catalog

Built-in models in `BUILTIN_MODELS` (app/models_catalog.py):
- **OpenCode Go**: deepseek-v4-flash, qwen3.5-plus, minimax-m2.5, minimax-m2.7, deepseek-v4-pro, qwen3.6-plus, mimo-v2.5-pro, kimi-k2.6, glm-5.1
- **OpenAI**: gpt-5.4-nano, gpt-5.4-mini, gpt-5.4, gpt-5.5, gpt-5.3-codex
- **Anthropic**: claude-3-5-haiku-20241022, claude-opus-4-20250514
- **Google**: gemini-2.5-pro, gemini-2.5-flash

Cost tiers: `cheap`, `medium`, `expensive`, `very_expensive`

## Predefined Profiles

6 profiles in `profiles.example.json` and loaded by ProfileManager:
- `cheap` — all OpenCode Go, cheapest models
- `balanced` — mix of OpenCode Go for different phases
- `premium-opencode` — best OpenCode Go models per phase
- `openai-mini` — GPT-5.4-mini + nano
- `openai-frontier` — GPT-5.4 + mini
- `openai-max` — GPT-5.5 + mini
