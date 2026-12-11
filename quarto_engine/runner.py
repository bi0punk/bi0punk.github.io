from __future__ import annotations

import os
import resource
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from blog_engine.frontmatter import save

from .scanner import scan_qmd
from .storage import QuartoEntry


@dataclass
class RenderResult:
    ok: bool
    output: Path | None
    log: Path
    message: str
    executed: bool


def _limits(memory_mb: int, timeout: int):
    def apply() -> None:
        memory = memory_mb * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
        resource.setrlimit(resource.RLIMIT_CPU, (timeout, timeout + 5))
        resource.setrlimit(resource.RLIMIT_NPROC, (64, 64))
        resource.setrlimit(resource.RLIMIT_FSIZE, (100 * 1024 * 1024,) * 2)

    return apply


def render_entry(
    entry: QuartoEntry,
    root: Path,
    *,
    execute: bool = False,
    executable: str = "quarto",
    mode: str = "local",
    docker_image: str = "portfolio-quarto-renderer:1.0",
    timeout: int = 180,
    memory_mb: int = 1024,
) -> RenderResult:
    """Render one QMD in an isolated temporary workspace."""
    report = scan_qmd(entry.body)
    if report.blocked:
        raise ValueError("El escáner detectó operaciones críticas; render bloqueado")
    if execute and not entry.metadata.get("execution_approved", False):
        raise ValueError("La ejecución de código aún no fue aprobada")
    if mode not in {"local", "docker"}:
        raise ValueError("QUARTO_RUNNER_MODE debe ser local o docker")

    rendered_root = root / "rendered"
    logs_root = root / "logs"
    rendered_root.mkdir(parents=True, exist_ok=True)
    logs_root.mkdir(parents=True, exist_ok=True)
    log_path = logs_root / f"{entry.slug}.log"
    output_path = rendered_root / f"{entry.slug}.md"
    now = datetime.now(UTC).isoformat()

    with tempfile.TemporaryDirectory(prefix="portfolio-quarto-") as temporary:
        work = Path(temporary)
        source = work / entry.path.name
        source.write_text(entry.path.read_text(encoding="utf-8"), encoding="utf-8")
        output_name = f"{entry.slug}.md"
        render_args = [
            "render",
            source.name,
            "--to",
            "gfm",
            "--output",
            output_name,
            "--execute" if execute else "--no-execute",
        ]
        if mode == "local":
            if shutil.which(executable) is None and not Path(executable).is_file():
                message = f"No se encontró Quarto: {executable}"
                log_path.write_text(message + "\n", encoding="utf-8")
                _record(entry, False, execute, now, log_path, message)
                return RenderResult(False, None, log_path, message, execute)
            command = [executable, *render_args]
            preexec = _limits(memory_mb, timeout) if os.name == "posix" else None
        else:
            if shutil.which("docker") is None:
                message = "Docker no está disponible para ejecutar el renderer Quarto"
                log_path.write_text(message + "\n", encoding="utf-8")
                _record(entry, False, execute, now, log_path, message)
                return RenderResult(False, None, log_path, message, execute)
            os.chmod(work, 0o777)
            command = [
                "docker",
                "run",
                "--rm",
                "--network",
                "none",
                "--read-only",
                "--cpus",
                "1.0",
                "--memory",
                f"{memory_mb}m",
                "--pids-limit",
                "128",
                "--security-opt",
                "no-new-privileges:true",
                "--tmpfs",
                "/tmp:rw,noexec,nosuid,size=128m",
                "-v",
                f"{work}:/work:rw",
                docker_image,
                *render_args,
            ]
            preexec = None
        try:
            completed = subprocess.run(
                command,
                cwd=work,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
                preexec_fn=preexec,
            )
            log_text = (
                f"$ {' '.join(command)}\n\nSTDOUT\n{completed.stdout}\n\n"
                f"STDERR\n{completed.stderr}\n"
            )
            log_path.write_text(log_text, encoding="utf-8")
            candidate = work / output_name
            ok = completed.returncode == 0 and candidate.is_file()
            if ok:
                shutil.copy2(candidate, output_path)
                source_assets = work / f"{entry.slug}_files"
                destination_assets = rendered_root / source_assets.name
                if source_assets.is_dir():
                    if destination_assets.exists():
                        shutil.rmtree(destination_assets)
                    shutil.copytree(source_assets, destination_assets)
                message = "Render Quarto completado"
            else:
                message = f"Quarto terminó con código {completed.returncode}"
        except subprocess.TimeoutExpired as exc:
            log_path.write_text(f"Timeout después de {timeout}s\n{exc}\n", encoding="utf-8")
            ok = False
            message = f"Render cancelado por timeout de {timeout}s"

    _record(entry, ok, execute, now, log_path, message)
    return RenderResult(ok, output_path if ok else None, log_path, message, execute)


def _record(
    entry: QuartoEntry,
    ok: bool,
    executed: bool,
    now: str,
    log_path: Path,
    message: str,
) -> None:
    entry.metadata["render_status"] = "success" if ok else "failed"
    entry.metadata["last_render_executed"] = executed
    entry.metadata["last_render_at"] = now
    entry.metadata["last_render_log"] = str(log_path)
    entry.metadata["render_message"] = message
    entry.metadata["updated_at"] = now
    save(entry.path, entry.metadata, entry.body)
