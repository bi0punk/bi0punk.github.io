from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path

from flask import Flask
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_wtf.csrf import CSRFProtect

csrf = CSRFProtect()
limiter = Limiter(key_func=get_remote_address, default_limits=[])


def create_app(test_config: dict | None = None) -> Flask:
    """Application factory used by Gunicorn, tests and the development server."""
    env = os.environ if test_config is None else {}
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=env.get("SECRET_KEY", "dev-only-change-me"),
        CONTENT_DIR=Path(app.root_path).parent / "content",
        BLOG_SOCIAL_DIR=Path(app.static_folder) / "generated" / "blog",
        QUARTO_ROOT=Path(app.root_path).parent / "content" / "quarto",
        QUARTO_ARTIFACT_DIR=Path(app.static_folder) / "generated" / "quarto",
        QUARTO_BIN=env.get("QUARTO_BIN", "quarto"),
        QUARTO_RUNNER_MODE=env.get("QUARTO_RUNNER_MODE", "local"),
        QUARTO_DOCKER_IMAGE=env.get("QUARTO_DOCKER_IMAGE", "portfolio-quarto-renderer:1.0"),
        QUARTO_TIMEOUT=int(env.get("QUARTO_TIMEOUT", "180")),
        QUARTO_MEMORY_MB=int(env.get("QUARTO_MEMORY_MB", "1024")),
        BLOG_ADMIN_PASSWORD=env.get("BLOG_ADMIN_PASSWORD", ""),
        BLOG_ADMIN_PASSWORD_HASH=env.get("BLOG_ADMIN_PASSWORD_HASH", ""),
        LM_STUDIO_URL=env.get("LM_STUDIO_URL", "http://127.0.0.1:1234/v1"),
        LM_STUDIO_MODEL=env.get("LM_STUDIO_MODEL", "local-model"),
        LM_STUDIO_TIMEOUT=int(env.get("LM_STUDIO_TIMEOUT", "120")),
        RATELIMIT_STORAGE_URI=env.get("RATELIMIT_STORAGE_URI", "memory://"),
        GITLAB_API_URL=env.get("GITLAB_API_URL", ""),
        GITLAB_PROJECT_ID=env.get("GITLAB_PROJECT_ID", ""),
        GITLAB_BRANCH=env.get("GITLAB_BRANCH", "main"),
        GITLAB_PUSH_TOKEN=env.get("GITLAB_PUSH_TOKEN", ""),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=env.get("SESSION_COOKIE_SECURE", "false").lower() == "true",
        PERMANENT_SESSION_LIFETIME=timedelta(hours=2),
        MAX_CONTENT_LENGTH=64 * 1024,
    )

    if test_config:
        app.config.update(test_config)

    csrf.init_app(app)
    limiter.init_app(app)

    from .routes import bp

    app.register_blueprint(bp)

    from .admin import bp as admin_bp

    app.register_blueprint(admin_bp)

    from .quarto_admin import bp as quarto_admin_bp

    app.register_blueprint(quarto_admin_bp)

    from .quick_publish import bp as quick_publish_bp

    app.register_blueprint(quick_publish_bp)

    @app.after_request
    def security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
        )
        return response

    return app
