#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os
import sys
from datetime import date
from pathlib import Path

from werkzeug.security import generate_password_hash

from blog_engine.frontmatter import save
from blog_engine.pipeline import GenerationRequest, generate_post
from blog_engine.social_card import generate_social_cards
from blog_engine.storage import get_entry, list_entries, transition
from blog_engine.validator import validate_post
from quarto_engine.pipeline import QuartoGenerationRequest, generate_quarto_post
from quarto_engine.publisher import publish_rendered
from quarto_engine.runner import render_entry
from quarto_engine.scanner import scan_qmd
from quarto_engine.storage import get_entry as get_quarto_entry
from quarto_engine.storage import list_entries as list_quarto_entries

ROOT = Path(__file__).resolve().parent
CONTENT = ROOT / "content"
TEMPLATES = ROOT / "blog_engine" / "templates"
SOCIAL = ROOT / "app" / "static" / "generated" / "blog"
QUARTO = CONTENT / "quarto"
QUARTO_ASSETS = ROOT / "app" / "static" / "generated" / "quarto"


def _quarto_runner(entry, execute: bool):
    return render_entry(
        entry,
        QUARTO,
        execute=execute,
        executable=os.getenv("QUARTO_BIN", "quarto"),
        mode=os.getenv("QUARTO_RUNNER_MODE", "local"),
        docker_image=os.getenv("QUARTO_DOCKER_IMAGE", "portfolio-quarto-renderer:1.0"),
        timeout=int(os.getenv("QUARTO_TIMEOUT", "180")),
        memory_mb=int(os.getenv("QUARTO_MEMORY_MB", "1024")),
    )


def command_create(args: argparse.Namespace) -> int:
    source = Path(args.source).read_text(encoding="utf-8") if args.source else sys.stdin.read()
    if not source.strip():
        raise SystemExit("La fuente está vacía. Usa --source o envía contenido por stdin.")
    result = generate_post(
        GenerationRequest(
            source=source,
            post_type=args.type,
            title=args.title,
            category=args.category,
            tags=args.tags,
            level=args.level,
            series=args.series,
            use_llm=not args.no_llm,
            publish_date=args.publish_date,
        ),
        CONTENT,
        TEMPLATES,
        SOCIAL,
        os.getenv("LM_STUDIO_URL", "http://127.0.0.1:1234/v1"),
        os.getenv("LM_STUDIO_MODEL", "local-model"),
        int(os.getenv("LM_STUDIO_TIMEOUT", "120")),
    )
    print(f"Estado: {result['state']}")
    print(f"Slug: {result['slug']}")
    print(f"Calidad: {result['validation']['score']}/100")
    for error in result["validation"]["errors"]:
        print(f"ERROR: {error}")
    for warning in result["validation"]["warnings"]:
        print(f"WARN: {warning}")
    return 0 if result["state"] == "review" else 2


def command_list(_args: argparse.Namespace) -> int:
    entries = list_entries(CONTENT)
    for entry in entries:
        print(f"{entry.state:10} {entry.metadata.get('quality_score', '-'):>3}  {entry.slug}")
    return 0


def command_validate(args: argparse.Namespace) -> int:
    entry = get_entry(CONTENT, args.state, args.slug)
    report = validate_post(entry.metadata, entry.body)
    print(f"Score: {report.score}/100")
    for message in report.errors:
        print(f"ERROR: {message}")
    for message in report.warnings:
        print(f"WARN: {message}")
    return 0 if report.passed else 2


def command_publish(args: argparse.Namespace) -> int:
    entry = transition(CONTENT, args.state, args.slug, "blog")
    print(f"Publicado: {entry.slug}")
    return 0


def command_publish_due(_args: argparse.Namespace) -> int:
    published = 0
    for entry in list_entries(CONTENT):
        if entry.state != "scheduled":
            continue
        if str(entry.metadata.get("published", "9999-12-31")) <= date.today().isoformat():
            transition(CONTENT, "scheduled", entry.slug, "blog")
            print(f"Publicado: {entry.slug}")
            published += 1
    print(f"Total publicados: {published}")
    return 0


def command_ingest(args: argparse.Namespace) -> int:
    inbox = CONTENT / "inbox"
    processed = inbox / "processed"
    processed.mkdir(parents=True, exist_ok=True)
    created = 0
    for source_path in sorted([*inbox.glob("*.md"), *inbox.glob("*.txt")]):
        request = GenerationRequest(
            source=source_path.read_text(encoding="utf-8"),
            post_type=args.type,
            use_llm=not args.no_llm,
        )
        result = generate_post(
            request,
            CONTENT,
            TEMPLATES,
            SOCIAL,
            os.getenv("LM_STUDIO_URL", "http://127.0.0.1:1234/v1"),
            os.getenv("LM_STUDIO_MODEL", "local-model"),
            int(os.getenv("LM_STUDIO_TIMEOUT", "120")),
        )
        destination = processed / source_path.name
        if destination.exists():
            destination = (
                processed / f"{source_path.stem}-{date.today().isoformat()}{source_path.suffix}"
            )
        source_path.replace(destination)
        print(f"{source_path.name} -> {result['state']}/{result['slug']}")
        created += 1
    print(f"Fuentes procesadas: {created}")
    return 0


def command_social(args: argparse.Namespace) -> int:
    entry = get_entry(CONTENT, args.state, args.slug)
    outputs = generate_social_cards(entry.metadata, entry.slug, SOCIAL)
    for output in outputs:
        print(output.relative_to(ROOT))
    return 0


def command_update_metadata(args: argparse.Namespace) -> int:
    entry = get_entry(CONTENT, args.state, args.slug)
    entry.metadata[args.key] = args.value
    save(entry.path, entry.metadata, entry.body)
    print(f"Actualizado: {entry.slug} [{args.key}]")
    return 0


def command_quarto_create(args: argparse.Namespace) -> int:
    source = Path(args.source).read_text(encoding="utf-8") if args.source else sys.stdin.read()
    if not source.strip():
        raise SystemExit("La fuente está vacía. Usa --source o stdin.")
    result = generate_quarto_post(
        QuartoGenerationRequest(
            source=source,
            post_type=args.type,
            title=args.title,
            category=args.category,
            tags=args.tags,
            level=args.level,
            series=args.series,
            use_llm=not args.no_llm,
            publish_date=args.publish_date,
            kernel=args.kernel,
        ),
        QUARTO,
        TEMPLATES,
        os.getenv("LM_STUDIO_URL", "http://127.0.0.1:1234/v1"),
        os.getenv("LM_STUDIO_MODEL", "local-model"),
        int(os.getenv("LM_STUDIO_TIMEOUT", "120")),
    )
    print(f"Quarto: {result['state']}/{result['slug']}.qmd")
    print(f"Calidad: {result['validation']['score']}/100")
    print(f"Bloqueado: {result['quarto_scan']['blocked']}")
    return 0 if result["state"] == "review" else 2


def command_quarto_list(_args: argparse.Namespace) -> int:
    for entry in list_quarto_entries(QUARTO):
        print(
            f"{entry.state:10} {entry.metadata.get('render_status', 'pending'):8} "
            f"exec={'yes' if entry.metadata.get('execution_approved') else 'no ':3} {entry.slug}"
        )
    return 0


def command_quarto_scan(args: argparse.Namespace) -> int:
    entry = get_quarto_entry(QUARTO, args.state, args.slug)
    report = scan_qmd(entry.body)
    print(f"Bloques ejecutables: {report.executable_blocks}")
    for finding in report.findings:
        print(f"{finding['severity'].upper()}: {finding['kind']}")
    return 2 if report.blocked else 0


def command_quarto_approve(args: argparse.Namespace) -> int:
    entry = get_quarto_entry(QUARTO, args.state, args.slug)
    report = scan_qmd(entry.body)
    if report.blocked:
        raise SystemExit("Aprobación rechazada: existen hallazgos críticos.")
    entry.metadata["execution_approved"] = not args.revoke
    save(entry.path, entry.metadata, entry.body)
    print("Ejecución revocada." if args.revoke else "Ejecución aprobada.")
    return 0


def command_quarto_render(args: argparse.Namespace) -> int:
    entry = get_quarto_entry(QUARTO, args.state, args.slug)
    result = _quarto_runner(entry, args.execute)
    print(result.message)
    print(f"Log: {result.log.relative_to(ROOT)}")
    return 0 if result.ok else 2


def command_quarto_publish(args: argparse.Namespace) -> int:
    entry = get_quarto_entry(QUARTO, args.state, args.slug)
    output = publish_rendered(entry, QUARTO, CONTENT, QUARTO_ASSETS, SOCIAL)
    print(f"Publicado: {output.relative_to(ROOT)}")
    return 0


def command_quarto_publish_due(_args: argparse.Namespace) -> int:
    published = 0
    for entry in list_quarto_entries(QUARTO):
        if entry.state != "scheduled":
            continue
        if str(entry.metadata.get("published", "9999-12-31")) > date.today().isoformat():
            continue
        execute = bool(entry.metadata.get("execution_approved"))
        result = _quarto_runner(entry, execute)
        if not result.ok:
            print(f"SKIP {entry.slug}: {result.message}")
            continue
        publish_rendered(entry, QUARTO, CONTENT, QUARTO_ASSETS, SOCIAL)
        print(f"Publicado: {entry.slug}")
        published += 1
    print(f"Total Quarto publicados: {published}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Pipeline editorial del portafolio")
    commands = parser.add_subparsers(dest="command", required=True)

    create = commands.add_parser("create", help="Generar un borrador")
    create.add_argument("--source", help="Archivo fuente; sin valor usa stdin")
    create.add_argument(
        "--type",
        choices=["tutorial", "runbook", "case_study", "postmortem", "note"],
        default="tutorial",
    )
    create.add_argument("--title", default="")
    create.add_argument("--category", default="")
    create.add_argument("--tags", default="")
    create.add_argument("--level", default="INTERMEDIO")
    create.add_argument("--series", default="")
    create.add_argument("--publish-date", default="")
    create.add_argument("--no-llm", action="store_true")
    create.set_defaults(handler=command_create)

    listing = commands.add_parser("list", help="Listar entradas editoriales")
    listing.set_defaults(handler=command_list)

    validate = commands.add_parser("validate", help="Validar una entrada")
    validate.add_argument("state", choices=["drafts", "review", "scheduled", "blog"])
    validate.add_argument("slug")
    validate.set_defaults(handler=command_validate)

    publish = commands.add_parser("publish", help="Publicar una entrada aprobada")
    publish.add_argument("state", choices=["drafts", "review", "scheduled"])
    publish.add_argument("slug")
    publish.set_defaults(handler=command_publish)

    due = commands.add_parser("publish-due", help="Publicar entradas programadas vencidas")
    due.set_defaults(handler=command_publish_due)

    ingest = commands.add_parser("ingest", help="Procesar archivos nuevos desde content/inbox")
    ingest.add_argument(
        "--type",
        choices=["tutorial", "runbook", "case_study", "postmortem", "note"],
        default="tutorial",
    )
    ingest.add_argument("--no-llm", action="store_true")
    ingest.set_defaults(handler=command_ingest)

    social = commands.add_parser("social", help="Regenerar portadas")
    social.add_argument("state", choices=["drafts", "review", "scheduled", "blog"])
    social.add_argument("slug")
    social.set_defaults(handler=command_social)

    metadata = commands.add_parser("set", help="Actualizar un metadato")
    metadata.add_argument("state", choices=["drafts", "review", "scheduled", "blog"])
    metadata.add_argument("slug")
    metadata.add_argument("key")
    metadata.add_argument("value")
    metadata.set_defaults(handler=command_update_metadata)

    password = commands.add_parser("hash-password", help="Generar hash para el panel")
    password.add_argument("password")
    password.set_defaults(handler=lambda args: print(generate_password_hash(args.password)) or 0)

    quarto_create = commands.add_parser("quarto-create", help="Generar una fuente QMD")
    quarto_create.add_argument("--source", help="Archivo fuente; sin valor usa stdin")
    quarto_create.add_argument(
        "--type",
        choices=["tutorial", "runbook", "case_study", "postmortem", "note"],
        default="tutorial",
    )
    quarto_create.add_argument("--title", default="")
    quarto_create.add_argument("--category", default="")
    quarto_create.add_argument("--tags", default="")
    quarto_create.add_argument("--level", default="INTERMEDIO")
    quarto_create.add_argument("--series", default="")
    quarto_create.add_argument("--publish-date", default="")
    quarto_create.add_argument("--kernel", default="python3")
    quarto_create.add_argument("--no-llm", action="store_true")
    quarto_create.set_defaults(handler=command_quarto_create)

    quarto_list = commands.add_parser("quarto-list", help="Listar fuentes Quarto")
    quarto_list.set_defaults(handler=command_quarto_list)

    quarto_scan = commands.add_parser("quarto-scan", help="Escanear bloques ejecutables")
    quarto_scan.add_argument("state", choices=["drafts", "review", "scheduled", "published"])
    quarto_scan.add_argument("slug")
    quarto_scan.set_defaults(handler=command_quarto_scan)

    quarto_approve = commands.add_parser("quarto-approve", help="Aprobar ejecución de código")
    quarto_approve.add_argument("state", choices=["drafts", "review", "scheduled", "published"])
    quarto_approve.add_argument("slug")
    quarto_approve.add_argument("--revoke", action="store_true")
    quarto_approve.set_defaults(handler=command_quarto_approve)

    quarto_render = commands.add_parser("quarto-render", help="Renderizar una fuente QMD")
    quarto_render.add_argument("state", choices=["drafts", "review", "scheduled", "published"])
    quarto_render.add_argument("slug")
    quarto_render.add_argument("--execute", action="store_true")
    quarto_render.set_defaults(handler=command_quarto_render)

    quarto_publish = commands.add_parser("quarto-publish", help="Publicar el último render")
    quarto_publish.add_argument("state", choices=["review", "scheduled"])
    quarto_publish.add_argument("slug")
    quarto_publish.set_defaults(handler=command_quarto_publish)

    quarto_due = commands.add_parser(
        "quarto-publish-due", help="Renderizar y publicar fuentes QMD vencidas"
    )
    quarto_due.set_defaults(handler=command_quarto_publish_due)
    return parser


if __name__ == "__main__":
    arguments = build_parser().parse_args()
    raise SystemExit(arguments.handler(arguments))
