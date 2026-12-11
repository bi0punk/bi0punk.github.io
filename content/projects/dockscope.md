**Docker TUI + CLI con modo solo lectura por defecto, logs en vivo, métricas y auditoría.**

DockScope es una herramienta de terminal para inspeccionar contenedores Docker sin convertir la operación en una cadena de comandos dispersos. Está construida con Textual, Rich y el Docker SDK, y evoluciona el proyecto `pretty-docker`.

Repositorio público: [github.com/bi0punk/dockscope](https://github.com/bi0punk/dockscope).

## Características

- **TUI interactiva**: tabla de contenedores, detalle, logs y métricas en una sola vista.
- **CLI scriptable**: listado en tabla o JSON, logs, métricas y acciones.
- **Solo lectura por defecto**: ninguna operación muta contenedores sin `--allow-actions`.
- **Acciones protegidas**: `start`, `stop` y `restart` requieren flag explícito y confirmación.
- **Logs**: tail configurable y modo `--follow` en CLI; auto-refresh en la TUI.
- **Métricas**: CPU, memoria, red, block I/O y PIDs desde `container.stats()`.
- **Filtros**: por texto, estado, imagen y proyecto `docker compose`.
- **Auditoría**: JSONL append-only con permisos `0600`.
- **Sin `shell=True`**: todo pasa por el Docker SDK.
- **Tests y CI**: pytest con Docker mockeado, ruff y build.

## Modelo de seguridad

| Operación | Por defecto | Requiere |
|---|---|---|
| Listar, inspeccionar, logs, métricas | Permitido | — |
| `start`, `stop`, `restart` | Bloqueado | `--allow-actions` + confirmación |
| Auditoría | Activa | — |

El acceso al socket Docker equivale a privilegios de root sobre el host. DockScope no oculta ese riesgo: lo hace explícito y deja rastro.

```bash
tail -f ~/.local/state/dockscope/audit.jsonl
```

## Arquitectura

```text
dockscope (CLI) ─┐
                 ├── docker_ops ── Docker SDK ── Docker Engine
dockscope-tui ───┘
        │
        ├── ContainerInfo / ContainerStats
        ├── logs (tail / follow)
        ├── métricas (CPU, RAM, red, block I/O, PIDs)
        └── auditoría JSONL 0600
```

La capa `docker_ops` no usa `shell=True`. La TUI (Textual + Rich) y la CLI comparten el mismo modelo de datos.

## Stack

| Componente | Tecnología |
|---|---|
| Lenguaje | Python 3.10+ |
| TUI | Textual >= 8.0 |
| CLI / formato | Rich >= 13.0 |
| Docker | Docker SDK >= 7.0 |
| Tests | pytest + mocks |
| CI | GitHub Actions + ruff + build |

## Instalación

```bash
pipx install git+https://github.com/bi0punk/dockscope.git
```

Desde fuente:

```bash
git clone https://github.com/bi0punk/dockscope.git
cd dockscope
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Uso

### TUI

```bash
dockscope-tui
dockscope-tui --allow-actions
```

Atajos: `r` refresca, `l` carga logs, `m` carga métricas, `s`/`x` start/stop y `Ctrl+R` restart (solo con `--allow-actions`), `q` sale.

### CLI

```bash
dockscope
dockscope --json
dockscope --running
dockscope --filter nginx
dockscope --state running --image postgres
dockscope --compose mi-proyecto

dockscope logs mi-contenedor --tail 100
dockscope logs mi-contenedor --follow
dockscope stats mi-contenedor
dockscope stats mi-contenedor --json

dockscope action mi-contenedor restart --allow-actions
dockscope action mi-contenedor stop --allow-actions --yes
```

## Auditoría

Cada operación registra una línea JSON:

```json
{"ts":"2026-12-11T12:00:00+00:00","action":"action","target":"mi-contenedor","result":"ok","detail":{"action":"restart","state":"running"}}
```

Ruta por defecto: `~/.local/state/dockscope/audit.jsonl` (permisos `0600`). Configurable con `DOCKSCOPE_AUDIT_LOG` o `--audit-log`.

## Configuración

| Variable | Default | Uso |
|---|---|---|
| `DOCKSCOPE_AUDIT_LOG` | `~/.local/state/dockscope/audit.jsonl` | Ruta del JSONL |
| `DOCKSCOPE_REFRESH_SECONDS` | `2` | Refresco de la TUI |
| `DOCKSCOPE_LOG_TAIL` | `200` | Líneas de log |

## Tests y CI

```bash
pip install -e ".[dev]"
ruff check .
pytest -q --cov=dockscope --cov-report=term-missing
python -m build
```

La suite usa mocks del Docker SDK: no necesita un daemon Docker para correr.

## Roadmap

- Agrupación por proyecto compose y vistas plegables.
- Exportación de métricas a Prometheus/OpenTelemetry.
- Eventos de Docker (`docker events`) en vivo.
- Búsqueda en logs y resaltado de errores.
- Perfiles de configuración y temas.
- Empaquetado en PyPI y binarios standalone.

## Licencia

MIT. DockScope es una evolución de `pretty-docker`, reutilizando su enfoque de TUI/CLI con Textual, Rich y Docker SDK.
