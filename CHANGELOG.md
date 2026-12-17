# 4.1.0 — Rediseño editorial

- Nuevo sistema visual de papel: fondo cálido, tinta casi negra y acento terracota.
- Tema claro por defecto con selector persistente claro/oscuro.
- Plantillas públicas reescritas: inicio tipo índice, caso de estudio en prosa,
  notas como lista fechada y capacidades sin tarjetas.
- Se eliminan tarjetas, sombras, etiquetas decorativas, diagramas visuales y
  métricas gigantes.
- Portadas de notas regeneradas con diseño tipográfico minimalista.
- Pruebas y documentación actualizadas; exportación estática y rutas sin cambios.

## Verificación

Pytest y Ruff ejecutados, exportación estática validada.

# 4.0.0 — Visual Redesign

- Portada editorial técnica, con proyecto destacado, métricas verificables y galería.
- Tema oscuro inicial, selector claro/oscuro persistente y estilos responsivos.
- Componentes Jinja reutilizables para proyectos, visuales y artículos.
- Visuales de arquitectura basados en los metadatos existentes (no capturas reales).
- Portadas de artículos existentes visibles en portada, listado y detalle.
- Filtros por etiqueta exacta, estado accesible y filtro en URL.
- Soporte de imágenes reales, galerías, CV y nuevos directorios estáticos.
- Conservación de rutas, README integrado, RSS, administración, Quarto, Docker y CI.
- Pruebas de regresión del rediseño y exportación estática.

## Pendientes de contenido

Añadir capturas reales, CV, correo y LinkedIn bajo control del propietario. No se
inventaron datos. Los indicadores corresponden a las métricas reportadas en
`content/projects.json`; no muestran valores en vivo.

## Verificación

Pytest y Ruff ejecutados, exportación estática validada. La comprobación visual
con Chromium no se pudo ejecutar porque no está instalado y la descarga del
binario fue bloqueada. Revisar manualmente escritorio y móvil antes de publicar.
