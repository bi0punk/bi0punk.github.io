from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass, field


@dataclass
class SanitizationResult:
    text: str
    findings: list[dict] = field(default_factory=list)

    @property
    def blocked(self) -> bool:
        return any(item["severity"] == "critical" for item in self.findings)


PATTERNS = [
    (
        "private_key",
        re.compile(
            r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----",
            re.DOTALL,
        ),
        "[PRIVATE_KEY_REMOVED]",
        "critical",
    ),
    (
        "bearer_token",
        re.compile(r"(?i)bearer\s+[a-z0-9._~+\-/]+=*"),
        "Bearer [TOKEN_REMOVED]",
        "critical",
    ),
    (
        "api_key",
        re.compile(r"\b(?:sk|ghp|glpat)-[A-Za-z0-9_-]{16,}\b"),
        "[API_KEY_REMOVED]",
        "critical",
    ),
    (
        "password_assignment",
        re.compile(
            r"(?im)\b(password|passwd|pwd|secret)\s*[:=]\s*([^\s'\"`]{4,}|['\"][^'\"]+['\"])",
        ),
        r"\1=[SECRET_REMOVED]",
        "critical",
    ),
    (
        "email",
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
        "[EMAIL_REMOVED]",
        "warning",
    ),
]


def _replace_private_ips(text: str, findings: list[dict]) -> str:
    ipv4 = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])")

    def replace(match: re.Match) -> str:
        try:
            address = ipaddress.ip_address(match.group(0))
        except ValueError:
            return match.group(0)
        if address.is_private and not address.is_loopback:
            findings.append({"kind": "private_ip", "severity": "warning"})
            return "[INTERNAL_IP]"
        return match.group(0)

    return ipv4.sub(replace, text)


def sanitize(text: str) -> SanitizationResult:
    sanitized = text
    findings: list[dict] = []
    for kind, pattern, replacement, severity in PATTERNS:
        matches = pattern.findall(sanitized)
        if matches:
            findings.append({"kind": kind, "severity": severity, "count": len(matches)})
            sanitized = pattern.sub(replacement, sanitized)
    sanitized = _replace_private_ips(sanitized, findings)
    return SanitizationResult(text=sanitized, findings=findings)
