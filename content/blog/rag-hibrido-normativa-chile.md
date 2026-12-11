---
title: "Cómo construir un RAG híbrido para normativa técnica"
summary: "Pipeline reproducible con OCR, FTS5, búsqueda vectorial y Reciprocal Rank Fusion para responder con trazabilidad por documento y página."
published: 2026-08-28
updated: 2026-12-11
category: "IA aplicada"
tags: [Python, RAG, OCR, FTS5, ChromaDB]
level: "INTERMEDIO"
type: "Tutorial"
series: "RAG en producción"
---

## El problema que queremos resolver

Los documentos normativos suelen estar distribuidos en archivos PDF extensos, algunos escaneados y otros con estructuras internas inconsistentes. Una búsqueda exclusivamente vectorial puede recuperar fragmentos conceptualmente similares, pero perder códigos exactos como `ART-18`, artículos o números de oficio.

La solución es combinar recuperación léxica y semántica, conservando siempre documento, página, sección y versión de la fuente.

## Arquitectura del pipeline

El flujo propuesto separa procesamiento, indexación, recuperación y evaluación:

1. Descargar y versionar fuentes oficiales.
2. Aplicar OCR solo cuando la página lo necesita.
3. Extraer texto conservando la página de origen.
4. Crear chunks respetando secciones normativas.
5. Indexar en FTS5 y en un almacén vectorial.
6. Fusionar rankings con RRF.
7. Evaluar usando un conjunto estable de preguntas.

## Extracción con fallback OCR

Antes de ejecutar OCR sobre todo el documento, conviene medir cuánto texto útil contiene cada página. Esto reduce CPU, tiempo y posibles artefactos.

```python
from pathlib import Path

import fitz


def pages_requiring_ocr(pdf_path: Path, minimum_chars: int = 80) -> list[int]:
    document = fitz.open(pdf_path)
    return [
        index + 1
        for index, page in enumerate(document)
        if len(page.get_text("text").strip()) < minimum_chars
    ]
```

En producción, registra el hash del archivo, versión de OCR, idioma y páginas procesadas. Así podrás reconstruir el índice completo.

## Chunking con contexto normativo

Un chunk no debería ser solamente texto. Como mínimo debe conservar:

| Campo | Propósito |
| --- | --- |
| `document_id` | Identificar la fuente exacta |
| `page` | Permitir trazabilidad visual |
| `section` | Evitar mezclar obligaciones distintas |
| `norm_code` | Mejorar búsquedas exactas |
| `content_hash` | Detectar cambios y duplicados |

La ventana puede incluir el título de la sección y un pequeño solapamiento, pero nunca debe cruzar de forma silenciosa entre documentos.

## Fusión Reciprocal Rank Fusion

RRF combina listas de resultados sin exigir que los scores de FTS5 y del modelo vectorial estén en la misma escala.

```python
def reciprocal_rank_fusion(rankings: list[list[str]], k: int = 60) -> dict[str, float]:
    scores: dict[str, float] = {}
    for ranking in rankings:
        for position, document_id in enumerate(ranking, start=1):
            scores[document_id] = scores.get(document_id, 0.0) + 1 / (k + position)
    return dict(sorted(scores.items(), key=lambda item: item[1], reverse=True))
```

## Evaluación antes del LLM

Primero valida recuperación, sin generación. Usa métricas como Hit@K, MRR y cobertura de fuentes. Después evalúa si la respuesta cita correctamente la página recuperada y si declara cuando la evidencia es insuficiente.

## Checklist de producción

- Versionar documentos y embeddings.
- Separar índice de pruebas e índice productivo.
- Registrar consulta, candidatos y ranking final.
- Aplicar filtros por tipo de documento cuando corresponda.
- No permitir respuestas sin evidencia recuperada.
- Mantener una suite de regresión antes de reindexar.

El valor del RAG no está en conectar un PDF a un modelo, sino en construir un sistema trazable que pueda explicar de dónde obtuvo cada afirmación.

> Ejemplo genérico: los códigos, documentos y métricas de este artículo no corresponden a un cliente ni a un corpus real.
