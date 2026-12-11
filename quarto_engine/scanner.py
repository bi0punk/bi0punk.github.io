from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field

EXECUTABLE_BLOCK_RE = re.compile(
    r"```\{(python|bash|sh)\}[^\n]*\n(.*?)```", re.DOTALL | re.IGNORECASE
)
CRITICAL_IMPORTS = {"subprocess", "socket", "paramiko", "fabric"}
NETWORK_IMPORTS = {"requests", "httpx", "urllib", "ftplib"}
RISKY_CALLS = {"eval", "exec", "compile", "__import__"}
SHELL_RISKS = [
    (re.compile(r"rm\s+-rf\s+/(?:\s|$)"), "rm_rf_root", "critical"),
    (re.compile(r"(?:curl|wget)\s+"), "network_download", "warning"),
    (re.compile(r"(?:sudo|su)\s+"), "privilege_change", "critical"),
    (re.compile(r"(?:mkfs|fdisk|parted)(?:\s|\.)"), "disk_operation", "critical"),
    (re.compile(r"dd\s+.*of=/dev/"), "raw_disk_write", "critical"),
]


@dataclass
class ScanReport:
    executable_blocks: int = 0
    findings: list[dict] = field(default_factory=list)

    @property
    def blocked(self) -> bool:
        return any(item["severity"] == "critical" for item in self.findings)

    @property
    def requires_approval(self) -> bool:
        return self.executable_blocks > 0

    def as_dict(self) -> dict:
        return {
            "executable_blocks": self.executable_blocks,
            "blocked": self.blocked,
            "requires_approval": self.requires_approval,
            "findings": self.findings,
        }


def _scan_python(code: str, report: ScanReport) -> None:
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        report.findings.append(
            {"kind": "python_syntax", "severity": "critical", "detail": str(exc)}
        )
        return
    for node in ast.walk(tree):
        if isinstance(node, ast.Import | ast.ImportFrom):
            names = (
                [alias.name.split(".")[0] for alias in node.names]
                if isinstance(node, ast.Import)
                else [(node.module or "").split(".")[0]]
            )
            for name in names:
                if name in CRITICAL_IMPORTS:
                    report.findings.append({"kind": f"import:{name}", "severity": "critical"})
                elif name in NETWORK_IMPORTS:
                    report.findings.append({"kind": f"network:{name}", "severity": "warning"})
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in RISKY_CALLS:
                report.findings.append({"kind": f"call:{node.func.id}", "severity": "critical"})
            if isinstance(node.func, ast.Attribute):
                target = node.func.value
                if isinstance(target, ast.Name) and (
                    (target.id == "os" and node.func.attr in {"system", "popen", "remove"})
                    or (target.id == "shutil" and node.func.attr == "rmtree")
                ):
                    report.findings.append(
                        {
                            "kind": f"call:{target.id}.{node.func.attr}",
                            "severity": "critical",
                        }
                    )


def scan_qmd(body: str) -> ScanReport:
    report = ScanReport()
    for language, code in EXECUTABLE_BLOCK_RE.findall(body):
        report.executable_blocks += 1
        if language.lower() == "python":
            _scan_python(code, report)
        else:
            for pattern, kind, severity in SHELL_RISKS:
                if pattern.search(code):
                    report.findings.append({"kind": kind, "severity": severity})
    return report
