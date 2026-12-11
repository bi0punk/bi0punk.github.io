from __future__ import annotations

import json
import urllib.error
import urllib.request


class LMStudioError(RuntimeError):
    pass


SYSTEM_PROMPT = """Eres un editor técnico senior. Convierte la fuente en un artículo
reproducible en español. No inventes métricas, resultados, comandos ni hechos. Devuelve
exclusivamente JSON válido con: title, summary, category, tags, level y sections. sections
es una lista de objetos con heading y content en Markdown. Incluye contexto, arquitectura,
implementación, validación, fallos frecuentes y producción cuando la fuente lo permita.
Preserva bloques de código. Declara explícitamente cuando falta evidencia."""


def generate_with_lm_studio(
    source: str,
    post_type: str,
    url: str,
    model: str,
    timeout: int = 120,
) -> dict:
    payload = {
        "model": model,
        "temperature": 0.15,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": f"TIPO: {post_type}\n\nFUENTE SANITIZADA:\n{source[:30000]}",
            },
        ],
    }
    request = urllib.request.Request(
        f"{url.rstrip('/')}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
        content = data["choices"][0]["message"]["content"]
        result = json.loads(content)
    except (urllib.error.URLError, TimeoutError, KeyError, IndexError, json.JSONDecodeError) as exc:
        raise LMStudioError(f"LM Studio no respondió con JSON válido: {exc}") from exc
    if not isinstance(result.get("sections"), list) or not result.get("title"):
        raise LMStudioError("La respuesta del modelo no cumple el contrato editorial")
    return result


def deterministic_draft(source: str, post_type: str, title_hint: str = "") -> dict:
    clean_lines = [line.strip("# ") for line in source.splitlines() if line.strip()]
    title = title_hint.strip() or (clean_lines[0][:110] if clean_lines else "Nueva guía técnica")
    summary_source = " ".join(clean_lines[1:5] or clean_lines[:3])
    summary = (summary_source[:260] or "Guía técnica generada desde notas operacionales.").strip()
    if len(summary) < 45:
        summary = (
            f"Flujo técnico reproducible sobre {title.lower()}, "
            "con validación y criterios de producción."
        )
    return {
        "title": title,
        "summary": summary,
        "category": "Ingeniería",
        "tags": ["Python", "Linux"],
        "level": "INTERMEDIO",
        "sections": [
            {
                "heading": "Contexto y objetivo",
                "content": (
                    "Este borrador se generó desde una fuente local. Revisa el alcance, "
                    "los nombres y la evidencia antes de publicarlo."
                ),
            },
            {"heading": "Fuente técnica normalizada", "content": source},
            {
                "heading": "Validación",
                "content": (
                    "Ejecuta los comandos en un entorno controlado y registra el resultado "
                    "esperado antes de aprobar esta publicación."
                ),
            },
            {
                "heading": "Consideraciones de producción",
                "content": (
                    "Define rollback, timeouts, observabilidad, permisos mínimos y criterios "
                    "de éxito según el sistema objetivo."
                ),
            },
        ],
        "generated_with": f"deterministic-{post_type}",
    }
