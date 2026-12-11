from __future__ import annotations

import ast
import json
import re
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass
class ValidationReport:
    score: int = 100
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    checks: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not self.errors and self.score >= 75

    def as_dict(self) -> dict:
        return {
            "score": max(0, self.score),
            "passed": self.passed,
            "errors": self.errors,
            "warnings": self.warnings,
            "checks": self.checks,
        }


FENCE_RE = re.compile(r"```([\w+-]*)\n(.*?)```", re.DOTALL)
DANGEROUS_PATTERNS = [
    re.compile(r"rm\s+-rf\s+/(?:\s|$)"),
    re.compile(r"mkfs(?:\.|\s)"),
    re.compile(r"dd\s+if=.*\s+of=/dev/"),
    re.compile(r":\(\)\s*\{\s*:\|:&\s*\}"),
]


def _validate_code(language: str, code: str, report: ValidationReport) -> None:
    language = language.lower()
    try:
        if language in {"python", "py"}:
            ast.parse(code)
            report.checks.append("python_syntax")
        elif language in {"json"}:
            json.loads(code)
            report.checks.append("json_syntax")
        elif language in {"yaml", "yml"}:
            yaml.safe_load(code)
            report.checks.append("yaml_syntax")
        elif language in {"bash", "sh", "shell"}:
            with tempfile.NamedTemporaryFile("w", suffix=".sh", delete=False) as file:
                file.write(code)
                temp_path = Path(file.name)
            try:
                result = subprocess.run(
                    ["bash", "-n", str(temp_path)],
                    capture_output=True,
                    text=True,
                    timeout=3,
                    check=False,
                )
            finally:
                temp_path.unlink(missing_ok=True)
            if result.returncode != 0:
                raise ValueError(result.stderr.strip())
            report.checks.append("bash_syntax")
    except (SyntaxError, ValueError, json.JSONDecodeError, yaml.YAMLError) as exc:
        report.errors.append(f"Bloque {language or 'sin lenguaje'} inválido: {exc}")
        report.score -= 20


def validate_post(
    metadata: dict, body: str, security_findings: list[dict] | None = None
) -> ValidationReport:
    report = ValidationReport()
    required = {"title", "summary", "published", "category", "tags", "level", "type"}
    missing = sorted(required - metadata.keys())
    if missing:
        report.errors.append(f"Metadatos faltantes: {', '.join(missing)}")
        report.score -= 8 * len(missing)

    headings = re.findall(r"^##\s+.+$", body, flags=re.MULTILINE)
    if len(headings) < 3:
        report.warnings.append("El artículo debería tener al menos tres secciones H2")
        report.score -= 12
    if len(body.split()) < 180:
        report.warnings.append("Contenido demasiado breve para una guía técnica")
        report.score -= 12
    if not metadata.get("summary") or len(str(metadata.get("summary", ""))) < 45:
        report.warnings.append("Resumen editorial demasiado corto")
        report.score -= 8
    if not FENCE_RE.search(body):
        report.warnings.append("No incluye bloques de código verificables")
        report.score -= 5

    for language, code in FENCE_RE.findall(body):
        if not language:
            report.warnings.append("Bloque de código sin lenguaje")
            report.score -= 2
        _validate_code(language, code, report)

    for pattern in DANGEROUS_PATTERNS:
        if pattern.search(body):
            report.errors.append("Se detectó un comando destructivo de alto riesgo")
            report.score -= 30
            break

    findings = security_findings or []
    critical = [item for item in findings if item.get("severity") == "critical"]
    if critical:
        report.errors.append("La fuente contenía secretos críticos y requiere revisión manual")
        report.score -= 35
    elif findings:
        report.warnings.append("La fuente contenía datos sensibles que fueron anonimizados")
        report.score -= 5

    report.checks.extend(["metadata", "structure", "security"])
    report.score = max(0, min(100, report.score))
    return report
