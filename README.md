# OpenCode Profile Manager

Interfaz visual local para gestionar `~/.config/opencode/opencode.json` — perfiles de modelos, validación, backups y diff antes de guardar.

## Quick Start

```bash
uv sync
uv run flask --app app run --debug --port 5055
```

Abre http://127.0.0.1:5055

## Requisitos

- Python 3.12+
- [uv](https://docs.astral.sh/uv/)

## Stack

| Componente | Tecnología |
|------------|------------|
| Backend | Flask 3.1 |
| Templates | Jinja2 |
| Frontend | HTMX |
| Package Manager | uv |
| Tests | pytest |
| Linting | ruff |
| Type checking | pyright |

## Funcionalidades

### Dashboard
Resumen del estado actual: modelo global, small_model, agentes, MCPs, último backup, advertencias.

### Perfiles
- **6 perfiles predefinidos**: cheap, balanced, premium-opencode, openai-mini, openai-frontier, openai-max
- **Perfiles personalizados**: crear, editar, duplicar, borrar, exportar, importar
- **Apply con diff**: preview de cambios antes de guardar

### Agentes
- Tabla con todos los agentes configurados
- Cambiar modelo por agente
- Filtros: `sdd-*`, `*-gpt`, primary, subagent, sin modelo

### Catálogo de Modelos
- Modelos OpenCode Go, OpenAI, Anthropic, Google
- Badges de coste: cheap / medium / expensive / very_expensive
- Agregar/quitar modelos personalizados

### Validación
- JSON válido
- Campos requeridos: `model`, `small_model`, `agent`, `gentle-orchestrator`
- Referencias `{file:...}` existentes
- Agentes sin modelo
- Uso de modelos OpenAI (advertencia de coste)
- MCPs con `enabled: true` pero sin API key configurada
- Rutas absolutas sospechosas

### Backups
- Auto-backup antes de cada guardado
- Timestamped: `opencode-YYYYMMDD-HHMMSS.json`
- Retención: últimos 50 backups
- Restaurar con confirmación

### Diff
- Side-by-side entre config actual y nueva
- Resalta modelos cambiados

### MCPs
- Vista read-only de MCPs configurados

### Raw JSON
- JSON actual en modo solo lectura (con secretos redactados)

## Estructura

```
opencode-profile-manager/
├── app/
│   ├── __init__.py          # Flask app factory
│   ├── routes.py            # Route handlers
│   ├── config_io.py         # Read/validate/atomic-write
│   ├── backups.py           # BackupManager
│   ├── profiles.py          # ProfileManager
│   ├── models_catalog.py    # Model catalog
│   ├── diffing.py           # JSON diff engine
│   ├── validation.py        # Validation engine
│   └── templates/           # Jinja2 templates
├── static/
│   └── app.css              # Technical panel aesthetic
├── tests/
│   ├── test_config_io.py    # 15 tests
│   ├── test_backups.py      # 9 tests
│   ├── test_profiles.py     # 21 tests
│   ├── test_models_catalog.py # 16 tests
│   ├── test_diffing.py      # 15 tests
│   ├── test_validation.py   # 11 tests
│   ├── test_routes.py       # 25 integration tests
│   ├── test_security.py     # 9 security tests
│   └── fixtures/            # Sample opencode.json files
├── pyproject.toml
├── profiles.example.json
└── README.md
```

## Rutas

| Ruta | Método | Descripción |
|------|--------|-------------|
| `/` | GET | Dashboard |
| `/agents` | GET, POST | Gestión de agentes |
| `/profiles` | GET, POST | Perfiles |
| `/models` | GET, POST | Catálogo de modelos |
| `/validation` | GET | Validación |
| `/validation/run` | POST | Ejecutar validación |
| `/backups` | GET, POST | Backups |
| `/backups/view/<path>` | GET | Ver backup |
| `/mcp` | GET | MCPs |
| `/raw-json` | GET | JSON raw (secrets redactados) |
| `/raw-json/download` | GET | Descargar config |
| `/partials/agent_row` | GET | HTMX partial |
| `/partials/diff` | GET | HTMX partial |
| `/partials/model_catalog` | GET | HTMX partial |

## Seguridad

- No lee `.env`
- No muestra API keys (redacta automáticamente)
- No expande `{env:...}`
- Sandbox de paths dentro de `~/.config/opencode`
- Backup automático antes de cada guardado
- Path traversal guard en backup restore/delete/view

## Notas

- App local, solo localhost:5055
- No requiere base de datos
- Persistencia en JSON
- Los 2 CRITICALs aceptados (endpoints de download/backup-view sin redactar secretos) son seguros para uso localhost
