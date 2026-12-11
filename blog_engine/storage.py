from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .frontmatter import load, save

VALID_STATES = ("drafts", "review", "scheduled", "blog")


@dataclass
class Entry:
    state: str
    path: Path
    metadata: dict
    body: str

    @property
    def slug(self) -> str:
        return self.path.stem


def ensure_directories(content_dir: Path) -> None:
    for state in (*VALID_STATES, "inbox"):
        (content_dir / state).mkdir(parents=True, exist_ok=True)


def list_entries(content_dir: Path) -> list[Entry]:
    ensure_directories(content_dir)
    entries = []
    for state in VALID_STATES:
        for path in (content_dir / state).glob("*.md"):
            metadata, body = load(path)
            entries.append(Entry(state, path, metadata, body))
    return sorted(
        entries,
        key=lambda item: str(item.metadata.get("updated_at", item.metadata.get("published", ""))),
        reverse=True,
    )


def get_entry(content_dir: Path, state: str, slug: str) -> Entry:
    if state not in VALID_STATES or not slug.replace("-", "").isalnum():
        raise ValueError("Entrada inválida")
    path = content_dir / state / f"{slug}.md"
    if not path.is_file():
        raise FileNotFoundError(path)
    metadata, body = load(path)
    return Entry(state, path, metadata, body)


def unique_path(content_dir: Path, state: str, slug: str) -> Path:
    base = content_dir / state / f"{slug}.md"
    if not base.exists():
        return base
    for number in range(2, 1000):
        candidate = content_dir / state / f"{slug}-{number}.md"
        if not candidate.exists():
            return candidate
    raise RuntimeError("No se pudo generar un slug único")


def transition(content_dir: Path, state: str, slug: str, destination: str) -> Entry:
    if destination not in VALID_STATES:
        raise ValueError("Estado de destino inválido")
    entry = get_entry(content_dir, state, slug)
    destination_path = content_dir / destination / entry.path.name
    if destination_path.exists():
        raise FileExistsError(destination_path)
    entry.metadata["status"] = "published" if destination == "blog" else destination
    save(destination_path, entry.metadata, entry.body)
    entry.path.unlink()
    return Entry(destination, destination_path, entry.metadata, entry.body)
