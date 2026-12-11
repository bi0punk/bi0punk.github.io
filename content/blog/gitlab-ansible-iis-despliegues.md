---
title: "Estandarizar despliegues IIS con GitLab CI y Ansible"
summary: "Diseño de un pipeline idempotente para staging, preproducción y producción, con configuración por ambiente, respaldos y validaciones operacionales."
published: 2026-08-20
updated: 2026-12-11
category: "DevOps / SRE"
tags: [GitLab, Ansible, IIS, Windows, CI-CD]
level: "AVANZADO"
type: "Runbook"
series: "Automatización productiva"
---

## Objetivo operacional

El pipeline debe desplegar aplicaciones IIS de manera consistente en staging, preproducción y producción. Su función no es esconder el proceso, sino convertirlo en una secuencia controlada, observable y repetible.

Los principios principales son idempotencia, configuración explícita por ambiente, respaldo verificable y separación entre generación y despliegue.

## Estructura del repositorio

```text
deploy/
├── inventory.yaml
├── variables.yaml
├── defaults.yaml
├── playbooks/
│   ├── validate.yaml
│   ├── backup.yaml
│   └── deploy.yaml
└── config_files/
    ├── staging/
    ├── preproduccion/
    └── produccion/
```

No copies automáticamente secretos ni configuraciones productivas hacia ambientes inferiores. Define qué archivo pertenece a cada ambiente y valida su existencia antes de detener un application pool.

## Secuencia segura

1. Validar artefacto, host y variables.
2. Consultar estado actual del sitio y application pool.
3. Crear respaldo con identificador de pipeline.
4. Detener únicamente el componente objetivo.
5. Desplegar mediante copia controlada.
6. Aplicar configuración del ambiente.
7. Iniciar el pool y ejecutar health checks.
8. Publicar resumen y conservar evidencia.

## Tarea idempotente de respaldo

```yaml
- name: Crear directorio de respaldo
  ansible.windows.win_file:
    path: "{{ backup_root }}\\{{ ci_pipeline_id }}"
    state: directory

- name: Respaldar aplicación actual
  ansible.windows.win_robocopy:
    src: "{{ deploy_path }}"
    dest: "{{ backup_root }}\\{{ ci_pipeline_id }}"
    recurse: true
  register: backup_result
  changed_when: backup_result.rc in [1, 2, 3, 5, 6, 7]
  failed_when: backup_result.rc >= 8
```

Robocopy utiliza códigos de retorno distintos de la convención Unix. Interpretarlos incorrectamente puede marcar un respaldo exitoso como fallo o, peor aún, ignorar errores reales.

## Validaciones posteriores

Una respuesta HTTP 200 no garantiza que el despliegue esté sano. Comprueba también:

- Estado del application pool.
- Tiempo de respuesta.
- Endpoint funcional representativo.
- Errores nuevos en Event Viewer.
- Integridad de archivos críticos.
- Conectividad hacia dependencias.

## Estrategia de rollback

El rollback debe usar el respaldo asociado al mismo pipeline. Nunca selecciones “el último directorio” sin validar su manifiesto. Registra versión, commit, fecha, ambiente y hashes de los archivos principales.

## Hardening

- Cuenta de servicio con mínimo privilegio.
- Secretos fuera del repositorio y logs.
- Producción con aprobación protegida.
- `serial` para evitar detener todos los nodos simultáneamente.
- Timeouts explícitos para toda operación remota.
- Logs estructurados sin credenciales.

Un buen pipeline reduce trabajo manual, pero también reduce el número de decisiones improvisadas durante una ventana productiva.

> Este runbook es un patrón genérico: no describe una infraestructura, empresa o cliente real.
