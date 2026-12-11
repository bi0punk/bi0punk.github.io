from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from blog_engine.frontmatter import load, save

VALID_STATES = ("drafts", "review", "scheduled", "published")


@dataclass
class QuartoEntry:
    state: str
    path: Path
    metadata: dict
    body: str

    @property
    def slug(self) -> str:
        return self.path.stem


def ensure_directories(root: Path) -> None:
    for name in (*VALID_STATES, "inbox", "rendered", "logs", "_freeze"):
        (root / name).mkdir(parents=True, exist_ok=True)


def list_entries(root: Path) -> list[QuartoEntry]:
    ensure_directories(root)
    entries = []
    for state in VALID_STATES:
        for path in (root / state).glob("*.qmd"):
            metadata, body = load(path)
            entries.append(QuartoEntry(state, path, metadata, body))
    return sorted(
        entries,
        key=lambda entry: str(
            entry.metadata.get("updated_at", entry.metadata.get("published", ""))
        ),
        reverse=True,
    )


def get_entry(root: Path, state: str, slug: str) -> QuartoEntry:
    if state not in VALID_STATES or not slug.replace("-", "").isalnum():
        raise ValueError("Entrada Quarto inválida")
    path = root / state / f"{slug}.qmd"
    if not path.is_file():
        raise FileNotFoundError(path)
    metadata, body = load(path)
    return QuartoEntry(state, path, metadata, body)


def unique_path(root: Path, state: str, slug: str) -> Path:
    candidate = root / state / f"{slug}.qmd"
    if not candidate.exists():
        return candidate
    for number in range(2, 1000):
        candidate = root / state / f"{slug}-{number}.qmd"
        if not candidate.exists():
            return candidate
    raise RuntimeError("No se pudo generar un slug Quarto único")


def transition(root: Path, state: str, slug: str, destination: str) -> QuartoEntry:
    if destination not in VALID_STATES:
        raise ValueError("Estado Quarto de destino inválido")
    entry = get_entry(root, state, slug)
    destination_path = root / destination / entry.path.name
    if destination_path.exists():
        raise FileExistsError(destination_path)
    entry.metadata["status"] = destination
    save(destination_path, entry.metadata, entry.body)
    entry.path.unlink()
    return QuartoEntry(destination, destination_path, entry.metadata, entry.body)
