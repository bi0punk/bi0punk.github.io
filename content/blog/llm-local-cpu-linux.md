---
title: "LLM local en Linux con CPU y 16 GB de RAM: criterios reales"
summary: "Cómo seleccionar cuantización, contexto y servidor de inferencia sin convertir el equipo en un benchmark inutilizable."
published: 2026-08-12
updated: 2026-12-11
category: "IA local"
tags: [LLM, Linux, CPU, GGUF, LM-Studio]
level: "INICIAL / INTERMEDIO"
type: "Guía práctica"
series: "IA local"
---

## Punto de partida

En un equipo CPU-only con 16 GB de RAM, el objetivo debe ser obtener una experiencia estable y útil. Un modelo que técnicamente carga, pero deja al sistema sin memoria o responde demasiado lento, no es una configuración viable.

## Tamaño y cuantización

Para empezar, los modelos entre 3B y 8B parámetros suelen entregar el mejor equilibrio. Una cuantización `Q4_K_M` es una base razonable porque reduce memoria sin degradar excesivamente la calidad.

| Modelo aproximado | Cuantización | Uso esperado |
| --- | --- | --- |
| 3B–4B | Q4/Q5 | Extracción, clasificación, asistentes rápidos |
| 7B–8B | Q4 | Chat, código ligero, RAG y análisis |
| 12B–14B | Q3/Q4 | Posible, pero con menos margen y velocidad |

El archivo del modelo no representa todo el consumo. También debes reservar memoria para KV cache, runtime, sistema operativo y la aplicación que consume el modelo.

## Contexto: más no siempre es mejor

Configurar 32K tokens porque el modelo los soporta puede duplicar o triplicar el consumo. Para un RAG local, parte con 4K u 8K y recupera fragmentos más precisos.

```text
contexto_total = instrucciones + historial + chunks_recuperados + respuesta
```

Si los chunks son redundantes o demasiado grandes, el problema está en recuperación y chunking, no en aumentar contexto.

## Configuración inicial

Una línea base sensata:

```text
Modelo:        7B–8B Instruct
Cuantización:  Q4_K_M
Contexto:      4096
Threads:       núcleos físicos disponibles
Batch:         conservador, aumentar mediante medición
Temperatura:   0.1–0.3 para extracción y RAG
```

Evita usar todos los hilos si necesitas que Flask, el navegador y la base de datos sigan respondiendo.

## Qué medir

- Tiempo hasta el primer token.
- Tokens por segundo.
- RAM máxima del proceso.
- Latencia total por tipo de tarea.
- Calidad sobre un conjunto propio de casos.
- Frecuencia de respuestas inválidas o JSON roto.

## Integración con aplicaciones Python

Mantén el servidor de inferencia separado de Flask o Django y consúmelo mediante una API compatible con OpenAI. Esto permite cambiar LM Studio, llama.cpp u otro runtime sin reescribir la lógica del negocio.

Define timeouts, reintentos limitados y un fallback determinístico. Una extracción crítica nunca debería depender solamente de que el modelo responda correctamente.

## Recomendación final

Empieza con un modelo 7B–8B Q4, contexto de 4K y un conjunto de 20 a 50 pruebas reales. Optimiza según resultados medidos, no según el tamaño máximo que el equipo consiga cargar.
