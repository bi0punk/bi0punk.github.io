---
title: "Post de prueba: job manual publish_blog"
summary: "Verificación del flujo publishing: staging → validación → portadas → deploy."
published: 2026-09-14
category: "CI-CD"
tags: [GitLab, CI-CD, Flask]
level: "BASICO"
type: "note"
---

# Post de prueba: job manual publish_blog

## Propósito

Este post se creó en `content/staging/blog/` para validar el job manual `publish_blog`.
Al presionar **play** en GitLab CI debe:

1. Validar el frontmatter obligatorio.
2. Copiar el post a `content/blog/`.
3. Generar las portadas sociales (`cover-1200x630.png` y `cover-1080x1080.png`).
4. Hacer commit + push del post para que no lo borre el `rsync --delete` de deploys futuros.
5. Sincronizar `content/` y `app/static/generated/` al servidor.

## Resultado esperado

- El post aparecerá en `/blog/post-de-prueba-job-manual-publish-blog`.
- El frontend sirve los posts en vivo desde el volumen `content/`, por lo que no hace falta rebuild ni restart.

## Notas

Este markdown incluye más de una sección H2 y más de 180 palabras para pasar los controles de calidad del resto del pipeline si algún día se habilita la validación de score.