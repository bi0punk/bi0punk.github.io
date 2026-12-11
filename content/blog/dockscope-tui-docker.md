---
title: "DockScope: TUI y CLI para operar Docker sin sustos"
summary: "Una herramienta de terminal con modo solo lectura por defecto, logs, métricas, acciones opt-in y auditoría JSONL para inspeccionar contenedores Docker."
published: 2026-12-11
updated: 2026-12-11
category: "DevOps / Tooling"
tags: [Python, Docker, Textual, TUI, Testing]
level: "INTERMEDIO"
type: "Case study"
series: "Herramientas de operación"
project: "dockscope"
---

## El problema

Docker es excelente para ejecutar contenedores, pero diagnosticar un incidente suele implicar saltar entre `docker ps`, `docker logs`, `docker stats`, `docker inspect` y comandos de acción. Cada salto agrega fricción y, peor aún, acerca el dedo al comando destructivo equivocado.

DockScope nace con una premisa distinta: **primero observar, después actuar**. La herramienta se construyó sobre `pretty-docker`, una TUI/CLI existente, y evolucionó a una versión 1.0 con logs, métricas, filtros, modo seguro y auditoría.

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

La capa `docker_ops` no usa `shell=True`: todas las operaciones pasan por el Docker SDK. La TUI (Textual + Rich) y la CLI comparten el mismo modelo de datos, de modo que el comportamiento y los filtros son consistentes.

## Modo seguro

El modo por defecto es **solo lectura**. Listar, inspeccionar, ver logs y consultar métricas no requiere permisos especiales. En cambio, `start`, `stop` y `restart` están bloqueados salvo que se pase `--allow-actions`, y además piden confirmación:

```bash
dockscope action mi-contenedor restart --allow-actions
dockscope-tui --allow-actions
```

Cada operación se registra en un JSONL append-only con permisos `0600`:

```json
{"ts":"2026-12-11T12:00:00+00:00","action":"action","target":"mi-contenedor","result":"ok","detail":{"action":"restart","state":"running"}}
```

El acceso al socket Docker equivale a privilegios de root sobre el host. DockScope no oculta ese riesgo: lo hace explícito y deja rastro.

## Logs y métricas

La CLI permite tail y follow:

```bash
dockscope logs mi-contenedor --tail 100
dockscope logs mi-contenedor --follow
dockscope stats mi-contenedor
dockscope stats mi-contenedor --json
```

La TUI muestra una tabla filtrable por nombre, imagen, estado o proyecto compose; al seleccionar un contenedor se ven sus datos, logs y métricas. Las pestañas de logs y métricas se refrescan automáticamente, y el filtro permite trabajar con muchos contenedores sin perder el contexto.

Las métricas se normalizan desde `container.stats()`: CPU, memoria usada/límite, red RX/TX, block I/O y PIDs. El parseo es tolerante a payloads incompletos y está cubierto con tests.

## Validación

DockScope v1.0.0 se validó con:

| Control | Resultado |
|---|---|
| Tests | 54 |
| Cobertura | 77% |
| LOC del paquete | 1.188 |
| LOC de tests | 770 |
| Lint | ruff |
| CI | GitHub Actions: ruff + pytest + build |
| Empaquetado | wheel + sdist |

La suite mockea el Docker SDK, así que no necesita un daemon para correr. La prueba de humo de la TUI monta la app y verifica que la tabla se pueble con contenedores simulados.

## Uso e instalación

```bash
pipx install git+https://github.com/bi0punk/dockscope.git
dockscope-tui
```

El repositorio está publicado en [github.com/bi0punk/dockscope](https://github.com/bi0punk/dockscope) con tag `v1.0.0`.

## Resultados y siguientes pasos

DockScope pasó de una idea de ficha a una herramienta real y publicada:

- TUI y CLI con el mismo modelo de datos.
- Modo solo lectura por defecto y acciones con confirmación.
- Logs y métricas sin depender del CLI de Docker.
- Auditoría JSONL y 54 tests.

El roadmap incluye agrupación por proyecto compose, eventos de Docker en vivo, búsqueda dentro de logs, exportación de métricas y un paquete en PyPI. La prioridad sigue siendo la misma: observar rápido, actuar con intención y dejar evidencia.
