**Estado:** versión `1.1.1-phase1-sanitized`. Master sísmico con **171.547 eventos totales** y **171.340 primarios**, verificación de integridad `PASS`. La capa de clima está preparada, pero el backfill DMC/ERA5 permanece pendiente de credenciales.

El repositorio y la demo son privados; los detalles de infraestructura y acceso se comparten bajo solicitud.

## Objetivo

Construir una capa histórica y operacional confiable de **sismos + clima** antes de implementar rankings, dashboards o correlaciones. La regla fue explícita: no avanzar a lógica de negocio hasta que el master y la capa de datos pasaran las verificaciones de integridad.

## Principio operativo

Producción usa un solo ciclo idempotente cada cinco minutos:

```text
13:00:00  inicia ciclo
   |
   +-- CSN: sismos nuevos + revisiones
   +-- DMC: observaciones meteorológicas recientes
   +-- Match: sismo <-> estación DMC
   +-- ERA5: completa eventos del período estable
   +-- Bundle: arma/persiste sismo + mejor clima disponible
   +-- collection_cycles: guarda estado, métricas y errores
   |
13:00:xx  ciclo OK / PARTIAL / ERROR
```

Si DMC falla pero CSN respondió, el ciclo queda `PARTIAL`: el sismo no se pierde y el siguiente ciclo intenta completar el clima. Las observaciones DMC se deduplican por hash individual, no por envelope de 12 horas.

## Datos incluidos

| Métrica | Valor |
|---|---:|
| Eventos totales | 171.547 |
| Eventos primarios | 171.340 |
| Cobertura | 1904-03-19 → 2026-08-24 |
| CSN | 155.970 |
| USGS | 15.338 |
| CSN histórico | 32 |
| Magnitud | 1.0 – 9.5 |
| Bundles climáticos completos | 0 |

La auditoría de construcción dejó **171.299 primarios** en la entrega base; el master actual incorporó el backfill posterior hasta **171.340**. La verificación reportó `PASS` sin duplicados de `event_key`, coordenadas inválidas, magnitudes inválidas ni mojibake remanente.

Tablas principales:

- `earthquakes`: master con procedencia y control de duplicados.
- `earthquake_weather` y `earthquake_data_bundle`: clima y registro ensamblado.
- `collection_cycles`: auditoría de cada ejecución.
- `earthquake_complete_v`: vista que une el sismo con su mejor clima disponible.

## Instalación

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
```

Configura las credenciales de la Dirección Meteorológica de Chile en `.env` mediante las variables `DMC_USER` y `DMC_TOKEN`. No publiques ese archivo.

## Backfill histórico

```bash
# 1. Verificar master sísmico
python phase1/scripts/verify_master.py

# 2. Reconsultar/completar CSN
python phase1/scripts/csn_collector.py --mode backfill --from 2025-01-01 --to today

# 3. Descargar estaciones y clima histórico DMC
python phase1/scripts/dmc_weather_collector.py --mode stations
python phase1/scripts/dmc_weather_collector.py \
  --mode prepare-backfill --from 1940-01-01 --to today \
  --nearest 2 --max-distance-km 150
python phase1/scripts/dmc_weather_collector.py --mode backfill --continue-on-error
python phase1/scripts/match_dmc_weather.py --from 1940-01-01 --to 2100-01-01

# 4. Completar ERA5 y reconstruir bundles
python phase1/scripts/openmeteo_event_weather.py --model era5 --from 1940-01-01 --to stable --continue-on-error
python phase1/scripts/rebuild_all_bundles.py

# 5. Gate de datos
python phase1/scripts/data_readiness.py
```

No se comienza lógica de negocio hasta obtener `{"status": "PASS"}`.

## Operación normal

```bash
python phase1/scripts/unified_collector.py --trigger manual
./phase1/run_unified.sh
python phase1/scripts/unified_status.py
```

En servidor, el ciclo se agenda con un timer cada cinco minutos. El servicio lee las credenciales desde su archivo de entorno y registra cada ejecución en `collection_cycles`.

## Registro ensamblado

```sql
SELECT
  occurred_at_utc,
  place,
  magnitude,
  depth_km,
  temperature_c,
  humidity_pct,
  pressure_sea_hpa,
  precipitation_mm,
  wind_speed_kmh,
  primary_weather_source,
  weather_match_quality,
  bundle_status
FROM earthquake_complete_v
ORDER BY occurred_at_utc DESC
LIMIT 20;
```

Estados principales:

- `complete_observed`: clima DMC observado.
- `complete_reanalysis`: sin DMC adecuado, con ERA5.
- `pending_reanalysis`: evento reciente sin DMC ni ERA5 estable.
- `weather_missing_stable_period`: requiere saneamiento.
- `pre_1940_no_reanalysis`: fuera de cobertura ERA5.

## Plataforma web

La capa web es FastAPI + Jinja2 + SQLite, de solo lectura:

| Ruta | Contenido |
|---|---|
| `/` | Dashboard con KPIs, serie temporal, histogramas y top de lugares |
| `/mapa` | Mapa Leaflet con filtros por magnitud y ventana temporal |
| `/top` | Ranking de sismos y grandes eventos históricos |
| `/explorador` | Catálogo filtrable y paginado |
| `/estadisticas` | Frecuencia por década, estaciones y tipos de magnitud |
| `/tectonica` | Placas PB2002, fosa Perú-Chile y sismicidad por placa |
| `/ml` | Regresión, profundidad, pronóstico y riesgo Poisson experimentales |

La API expone endpoints de solo lectura con caché en memoria. Los modelos ML son experimentales: la magnitud individual no es predecible y la regresión lo muestra de forma honesta; el pronóstico de actividad y el riesgo Poisson usan la tasa histórica.

## Validación

La construcción aplicó controles sobre duplicados, coordenadas, magnitudes, profundidades, mojibake y eventos modernos sin UTC. El resultado fue `PASS`. En operación, el ciclo unificado mantiene un lock para evitar solapamientos y registra estado, contadores y errores de cada ejecución.

```bash
python -m pytest web/tests -q
pytest -q phase1/tests
```

## Criterio de cierre

Completar la capa DMC/ERA5 y habilitar análisis de correlación con evidencia trazable. El repositorio y la demo son privados; los detalles de infraestructura no se publican.
