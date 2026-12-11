---
title: "Rain Intelligence: pronóstico de lluvia con ML, reglas físicas y estación local"
summary: "Plataforma de nowcast y pronóstico 1–72 h para Vallenar que fusiona modelos, pronóstico externo y observación local, con verificación continua."
published: 2026-12-11
updated: 2026-12-11
category: "IA aplicada"
tags: [Python, ML, Meteorología, Flask, Datos]
level: "INTERMEDIO"
type: "Case study"
series: "IA en producción"
project: "rain-intelligence"
---

## El problema

En Atacama la lluvia es esporádica y de alto impacto. Un pronóstico genérico puede acertar la tendencia regional y, aun así, fallar en la escala local: la estación, la intensidad y la ventana horaria que importan para una decisión operativa.

Rain Intelligence nace para responder tres preguntas concretas: **¿va a llover, cuándo y con qué confianza?** La plataforma combina modelos de Machine Learning, reglas físicas, pronóstico externo y observación de una estación local. No publica una probabilidad sin verificar cómo se comportó en el pasado.

## Arquitectura

```text
Estación local ─┐
Open-Meteo ─────┼─► ingesta y features ─► modelos 1/3/6/24/72 h
NASA POWER ─────┘                              │
                                               ▼
                                  ensemble ML + reglas físicas
                                               │
                         ┌─────────────────────┼─────────────────────┐
                         ▼                     ▼                     ▼
                    dashboard/API         motor de avisos       monitor JSON
                         │                     │                     │
                         └──────────► verificación vs observación ◄──┘
```

La estación se consulta cada 60 segundos. El pronóstico se recalcula cada 20 minutos; el histórico, cada 6 horas; NASA POWER, cada 24 horas. La consolidación y el entrenamiento semanal cierran el ciclo.

## Modelos y ensemble

Hay cinco horizontes entrenados: 1 h, 3 h, 6 h, 24 h y 72 h. El modelo base es `HistGradientBoosting` con calibración probabilística seleccionada por horizonte: isotónica para 1 h y Platt para 24 h. Cada bundle conserva métricas, umbral por perfil, importancia de features, drift y model card.

La salida no es una caja negra única. El sistema combina:

1. Probabilidad ML calibrada.
2. Pronóstico externo.
3. Reglas físicas por horizonte.
4. Fallback determinístico cuando falta una fuente.

El LLM está apagado por defecto. Los avisos operativos salen del motor determinístico; si se habilita un modelo local, la salida se valida y siempre existe un fallback.

## Resultados medidos

Los model cards del repositorio registran, sobre test final intacto:

| Métrica | 1 h | 24 h |
|---|---:|---:|
| ROC AUC | 0.994 | 0.844 |
| Average precision | 0.743 | 0.324 |
| Brier score | 0.0029 | 0.0317 |
| Brier Skill Score | 0.589 | 0.156 |
| F1 | 0.723 | 0.371 |
| MCC | 0.723 | 0.344 |
| Calibración | Isotónica | Platt |

El nowcast de 1 h es el horizonte más fuerte; el de 24 h es más difícil, como era esperable. La decisión binaria depende del perfil operativo y nunca reemplaza el análisis meteorológico oficial.

Los model cards corresponden a entrenamientos del **2026-11-25** (1 h) y **2026-07-14** (24 h). Se muestran como referencia del test final intacto, no como un benchmark continuo.

## Estación y verificación

La estación local se integra por HTTP, ya sea de forma directa o mediante el panel `estacion-meteo`. Cada observación se persiste y se cruza con el pronóstico correspondiente para calcular bias, MAE y contingencia de lluvia.

Ese cierre es clave: no basta con mostrar una probabilidad. El sistema guarda snapshots de pronóstico y compara contra lo observado. La verificación es parte del producto, no un reporte posterior.

## Operación

- Dashboard con ventana móvil de 48 h, tabla diaria de 7 días y panel de estación.
- API de solo lectura para dashboard, nowcast, estación, histórico y estado de modelos.
- Monitor por consola con salida JSON para cron, systemd o agentes.
- Scheduler para pronóstico, histórico, NASA POWER, consolidación, modelos y estación.
- Docker con usuario sin privilegios, filesystem de solo lectura y healthchecks.
- CSP estricta, `no-store` en APIs y estación fuera de Internet.

## Aprendizajes

1. **La verificación es parte del modelo.** Un pronóstico sin observación comparable es una opinión.
2. **El ensemble necesita explicación.** Reglas físicas y fallback hacen que el sistema siga siendo útil cuando un modelo falla.
3. **La escala local manda.** La estación aporta la señal que un pronóstico regional no puede resolver.
4. **Lo determinístico primero.** El LLM es opcional; los avisos críticos no dependen de él.

La demo y el repositorio son privados; los detalles de infraestructura y acceso se comparten bajo solicitud.
