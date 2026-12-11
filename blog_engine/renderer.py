from __future__ import annotations

from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

TYPE_TEMPLATES = {
    "tutorial": "tutorial.md.j2",
    "runbook": "runbook.md.j2",
    "case_study": "case_study.md.j2",
    "postmortem": "postmortem.md.j2",
    "note": "note.md.j2",
}


def render_body(post_type: str, data: dict, template_dir: Path) -> str:
    environment = Environment(
        loader=FileSystemLoader(template_dir),
        undefined=StrictUndefined,
        autoescape=select_autoescape(default_for_string=False, default=False),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    template_name = TYPE_TEMPLATES.get(post_type, TYPE_TEMPLATES["tutorial"])
    return environment.get_template(template_name).render(data=data).strip()
