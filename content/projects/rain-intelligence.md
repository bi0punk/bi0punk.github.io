**Versión 4.0.0.** Aplicación de pronóstico, nowcast y trazabilidad meteorológica para Vallenar, Región de Atacama. Fusiona la plataforma Kamasys Rain Intelligence con el prototipo de predicción de lluvia y la estación meteorológica local.

Demo, repositorio y datos operativos son privados; el acceso se comparte bajo solicitud. Esta documentación describe la arquitectura y el funcionamiento público del sistema.

## Qué incluye

- Horizontes ML de **1 h, 3 h, 6 h, 24 h y 72 h**.
- Nowcast de corto plazo con calibración Platt e isotónica.
- Ingesta de la estación local por HTTP (`direct`) o mediante `estacion-meteo` (`api`).
- Persistencia de observaciones y verificación pronóstico vs observación.
- Monitor ligero por consola con salida JSON.
- Ensemble ML + pronóstico externo + reglas físicas.
- Motor de avisos determinístico; LLM opcional y apagado por defecto.
- Dashboard con ventana móvil de 48 h, tabla diaria de 7 días y panel de estación.
- Scheduler de pronóstico, histórico, NASA POWER, consolidación, modelos y estación.
- Docker Compose con usuario sin privilegios, filesystem de solo lectura y healthchecks.

## Arquitectura

```text
Navegador
  ├─ GET /                         panel principal
  ├─ GET /api/dashboard/charts    polling cada 5 min
  ├─ GET /api/nowcast             horizontes 1h/3h/6h/24h/72h
  └─ GET /api/station/*           estado, histórico y verificación

Flask / Gunicorn
  ├─ caché móvil del pronóstico (48 h / 7 días)
  ├─ reglas físicas por horizonte
  ├─ inferencia ML 1h/3h/6h/24h/72h
  ├─ ensemble ponderado con fallback explicado
  ├─ motor de avisos + LLM validado (opcional)
  └─ SQLite + Parquet + snapshots de pronóstico

Scheduler
  ├─ estación local cada 60 s (configurable)
  ├─ pronóstico cada 20 min
  ├─ histórico cada 6 h
  ├─ NASA POWER cada 24 h
  ├─ consolidación cada 24 h
  └─ entrenamiento semanal o bootstrap si faltan modelos

Estación meteorológica local
  └─ observaciones ─► verificación y bias
```

## Requisitos

- Linux y Python 3.13 recomendado.
- Docker Engine con Compose v2 para despliegue contenedorizado.
- Acceso HTTPS saliente a Open-Meteo, NASA POWER y fuentes de índices.
- Estación meteorológica accesible en la red local.
- 2–4 GB libres para entorno, histórico, Parquet, SQLite y modelos.

## Inicio rápido local

```bash
uv venv --python 3.13 .venv
uv pip install --python .venv/bin/python -r requirements-dev.txt
cp .env.example .env
.venv/bin/python -m rain_app.cli doctor
.venv/bin/python -m rain_app.cli collect-forecast --force
.venv/bin/python -m rain_app.cli collect-station
make dev
```

Abrir `http://127.0.0.1:5000`.

## Estación meteorológica

Configuración en `config/settings.yml` (sección `station`) o por entorno:

| Variable | Uso |
|---|---|
| `STATION_ENABLED` | Activa la recolección |
| `STATION_SOURCE` | `direct` (ESP8266) o `api` (estacion-meteo) |
| `STATION_DIRECT_URL` | URL de la estación local |
| `STATION_API_URL` | URL del panel estacion-meteo |
| `STATION_POLL_SECONDS` | Frecuencia de muestreo (default 60) |
| `STATION_INGEST_TOKEN` | Token Bearer para ingesta externa |

```bash
.venv/bin/python -m rain_app.cli collect-station
.venv/bin/python -m rain_app.cli collect-station --prune
.venv/bin/python -m rain_app.cli station-status --hours 24 --days 7
```

## Horizontes y modelos

| Horizonte | Target | Uso |
|---|---|---|
| 1 h | `target_rain_next_1h` | Nowcast inmediato |
| 3 h | `target_rain_next_3h` | Ventana operacional corta |
| 6 h | `target_rain_next_6h` | Turno |
| 24 h | `target_rain_next_24h` | Horizonte principal |
| 72 h | `target_rain_next_72h` | Planificación |

```bash
make train-fast   # sin walk-forward, para bootstrap
make train        # con backtesting completo
```

Cada bundle guarda métricas de validación/test, calibración, umbrales por perfil, importancia de features, drift y model card en `reports/`.

## Monitor por consola

```bash
.venv/bin/python -m rain_app.monitor --once --json
.venv/bin/python -m rain_app.monitor --once --json --station --threshold 60
.venv/bin/python -m rain_app.monitor --interval 5 --threshold 60
```

Diseñado para cron, systemd o integración con agentes; no requiere navegador. Incluye unidades de ejemplo en `deploy/rain-monitor.service` y `deploy/rain-monitor.timer`.

## Modelo reducido

Baseline interpretable de tres variables y target 1 h, útil para demos y como respaldo:

```bash
.venv/bin/python -m rain_app.cli train-reduced
.venv/bin/python -m rain_app.cli predict-reduced \
  --humidity 92 --temperature 15.8 --pressure 1013.4
```

## Comandos operativos

| Comando | Acción |
|---|---|
| `make dev` | Servidor Flask de desarrollo |
| `make forecast` | Fuerza pronóstico actual |
| `make history` | Recolecta/actualiza histórico |
| `make station` | Lee la estación y persiste la observación |
| `make monitor` | Ejecuta el monitor una vez en JSON |
| `make audit-model` | Audita continuidad, faltantes y leakage |
| `make train-fast` | Entrena sin walk-forward |
| `make train` | Entrena con validación completa |
| `make doctor` | Diagnóstico de entorno |
| `make verify` | Lint, formato, tests, compileall y shell |
| `make compose-up` | Build y arranque con Compose |

## Endpoints

| Método | Endpoint | Uso |
|---|---|---|
| GET | `/api/forecast` | Resumen del pronóstico móvil |
| GET | `/api/dashboard/charts` | Payload liviano del dashboard |
| GET | `/api/nowcast` | Horizontes 1h/3h/6h/24h/72h |
| POST | `/api/forecast/refresh` | Refresh manual con rate limit |
| GET | `/api/station/current` | Última observación y frescura |
| GET | `/api/station/history?hours=24` | Serie observada |
| GET | `/api/station/verification?days=7` | Bias, MAE y contingencia de lluvia |
| POST | `/api/station/observations` | Ingesta externa (token opcional) |
| POST | `/api/station/refresh` | Fuerza lectura de la estación |
| GET | `/api/history/summary` | Histórico agregado |
| GET | `/api/model/status` | Estado y metadata de modelos |
| GET | `/api/health/live` | Liveness |
| GET | `/api/health/ready` | Readiness y modo degradado |
| GET | `/api/meta` | Versión, zona horaria y endpoints |

## Persistencia

```text
data/
├── rain_intelligence.sqlite3
├── raw/            # Open-Meteo, NASA POWER e índices
├── gold/           # Parquet/CSV consolidados y caché de pronóstico
└── models/         # bundles y metadata de 1h/3h/6h/24h/72h
reports/            # model cards y resúmenes históricos
logs/               # web y scheduler
```

Tablas principales: `station_observations` y `forecast_snapshots`.

## Docker Compose

Desarrollo/local:

```bash
cp .env.example .env
mkdir -p data reports logs
docker compose up -d --build
```

El compose de producción usa imagen por tag, límites de memoria, logs rotados y healthchecks. El runbook, CI y rollback forman parte del repositorio privado.

## Seguridad y LLM

- CSP estricta, `no-store` en APIs y cabeceras defensivas.
- La estación no se expone a Internet; la ingesta externa acepta token Bearer.
- `LLM_PROVIDER=disabled` por defecto: los avisos salen del motor determinístico.
- Si se activa llama.cpp, la salida se valida y siempre existe fallback.

## Validación

```bash
make verify
docker compose config
```

La suite cubre configuración, datos, modelos, estación, verificación, web, advisories y LLM. Los detalles de migración e infraestructura están en el repositorio privado.
