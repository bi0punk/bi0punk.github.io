---
title: "Chile Sismos Analytics: 171.340 sismos y una plataforma FastAPI"
summary: "Pipeline unificado de sismos y clima, master SQLite verificado y plataforma web con mapa, ranking, tectónica y modelos experimentales."
published: 2026-12-11
updated: 2026-12-11
category: "Datos / ETL"
tags: [Python, FastAPI, SQLite, Pandas, XGBoost, Leaflet]
level: "INTERMEDIO"
type: "Case study"
series: "Datos en producción"
project: "chile-sismos"
---

## El problema

Los catálogos sísmicos suelen mezclar fuentes con formatos, zonas horarias y criterios de deduplicación distintos. Sin un master saneado, cualquier análisis posterior —rankings, mapas, correlaciones o modelos— hereda duplicados y huecos difíciles de detectar.

Chile Sismos Analytics nació para construir primero una base confiable y recién después agregar lógica de negocio. La regla fue explícita: no avanzar a dashboards o modelos hasta que el master y la capa de datos pasaran las verificaciones de integridad.

## Arquitectura

El flujo separa recolección, normalización, enriquecimiento y presentación:

```text
CSN / USGS
    ↓
normalización UTC + deduplicación
    ↓
master SQLite (earthquakes)
    ↓
collector unificado: CSN + DMC + ERA5
    ↓
earthquake_data_bundle (sismo + clima)
    ↓
FastAPI: dashboard, mapa, ranking, explorador, tectónica y ML
```

El collector está diseñado como un único ciclo idempotente cada cinco minutos. Si una fuente falla, el ciclo queda en estado `PARTIAL`: el sismo no se pierde y el siguiente ciclo intenta completar el clima. Cada ejecución queda registrada en `collection_cycles` con métricas y errores.

## El master

Los números verificados en la base SQLite son:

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

La auditoría de construcción dejó **171.299 eventos primarios** en la entrega base; el master actual incorporó el backfill posterior hasta **171.340 primarios**. La verificación de integridad reportó `PASS`, sin duplicados de `event_key`, coordenadas inválidas, magnitudes inválidas ni mojibake remanente.

## La plataforma web

La capa web es FastAPI + Jinja2 + SQLite, de solo lectura:

- `/` dashboard con KPIs, serie temporal, histograma de magnitud, profundidad y top de lugares.
- `/mapa` mapa Leaflet con filtros por magnitud y ventana temporal.
- `/top` ranking de sismos y grandes eventos históricos.
- `/explorador` catálogo filtrable y paginado.
- `/estadisticas` frecuencia por década, estaciones y tipos de magnitud.
- `/tectonica` placas PB2002, fosa Perú-Chile y sismicidad por placa.
- `/ml` regresión de magnitud, profundidad, pronóstico y riesgo Poisson, con caché y nota de descargo.

La API expone endpoints de solo lectura con caché en memoria. Los modelos ML son experimentales: la magnitud individual no es predecible y la regresión lo muestra de forma honesta; el pronóstico de actividad y el riesgo Poisson sí usan la tasa histórica.

## Estado del clima

La capa meteorológica está preparada pero todavía no completada: hay 171.340 bundles y **0 con clima completo**. Falta configurar las credenciales de la Dirección Meteorológica de Chile (DMC) para ejecutar el backfill histórico y el reanálisis ERA5. El sitio muestra el estado y no inventa datos: los eventos permanecen con `weather_missing` hasta que la fuente esté disponible.

## Validación y operación

La construcción aplicó controles sobre duplicados, coordenadas, magnitudes, profundidades, mojibake y eventos modernos sin UTC. El resultado fue `PASS`. En operación, el ciclo unificado mantiene un lock para evitar solapamientos y registra cada ejecución con estado, contadores y errores.

## Aprendizajes

1. **Primero el dato, después el producto.** Un dashboard sobre un catálogo sucio solo hace más visible el error.
2. **La procedencia es parte del modelo.** CSN, USGS y CSN histórico no comparten semántica; cada fuente necesita reglas propias.
3. **La ausencia de clima también es información.** Un bundle vacío con estado explícito es mejor que un valor inventado.
4. **La idempotencia simplifica la operación.** Un solo ciclo cada cinco minutos es más fácil de observar que tres timers independientes.

El siguiente hito es completar DMC/ERA5 y habilitar análisis de correlación con evidencia trazable. El repositorio es privado; los detalles de infraestructura y credenciales no se publican.
