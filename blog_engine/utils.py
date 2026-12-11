from __future__ import annotations

import re
import unicodedata


def slugify(value: str, max_length: int = 90) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    ascii_value = normalized.encode("ascii", "ignore").decode("ascii").lower()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_value).strip("-")
    return slug[:max_length].rstrip("-") or "post-sin-titulo"


def normalize_tags(value: str | list[str]) -> list[str]:
    values = value if isinstance(value, list) else value.split(",")
    cleaned = []
    for item in values:
        tag = str(item).strip()
        if tag and tag.lower() not in {existing.lower() for existing in cleaned}:
            cleaned.append(tag[:32])
    return cleaned[:10]
