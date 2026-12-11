# Security Policy

## Estado del despliegue

- **Sitio público:** https://bi0punk.github.io/ (GitHub Pages, estático).
- **Backend Flask, panel `/blog/admin`, Quarto y LM Studio:** no desplegados en este momento.
- **Repositorio:** público; no contiene secretos reales (verificado en código e historial).

## Reportar una vulnerabilidad

Usa **GitHub Security Advisories** del repositorio:

1. Ve a **Security → Advisories → Report a vulnerability**.
2. Incluye reproducción, impacto y versión/commit afectado.
3. No abras un issue público con detalles explotables.

No hay correo de seguridad público configurado en `content/profile.json`.

## Endurecimiento aplicado (GitHub Pages, 2026-12-11)

- Dependencias actualizadas por CVEs:
  - `Flask 3.1.2 → 3.1.3`
  - `bleach 6.2.0 → 6.4.0`
  - `Pillow 11.3.0 → 13.0.0`
  - `Pygments 2.19.2 → 2.21.0`
  - `pytest 8.4.2 → 9.2.0` (dev)
- `pip-audit` añadido al workflow y a `requirements-dev.txt`.
- GitHub Actions pinneadas por SHA (`checkout`, `setup-python`, `configure-pages`, `upload-pages-artifact`, `deploy-pages`).
- `timeout-minutes: 10` en los jobs de build y deploy.
- Dependabot alerts y automated security fixes activados.
- Secret scanning y push protection activos (repositorio público).

Verificación: `pytest` (24 tests), `pip-audit` sin vulnerabilidades y workflow de Pages verde.

## Backlog pendiente — Opción B (Flask + Docker en VPS)

> No aplicar hasta exponer el backend. El sitio Pages actual no tiene esta superficie.

### Altos

| ID | Hallazgo | Evidencia | Remediación |
|---|---|---|---|
| H1 | `SECRET_KEY` con fallback inseguro | `app/__init__.py:21`, `docker-compose.yml:7` | Exigir variable; abortar arranque si falta o es el valor por defecto. |
| H2 | Cookie de sesión sin `Secure` | `app/__init__.py:43`, `docker-compose.yml:12` | `SESSION_COOKIE_SECURE=true` en producción + TLS + HSTS en proxy. |
| H3 | Gate de ejecución Quarto evitable | `app/quick_publish.py:38`, `:145-148` | Quitar `execution_approved` del formulario; exigir acción separada `APPROVE_EXECUTION`. |
| H4 | Escáner Quarto evitable | `quarto_engine/scanner.py:10`, `:44-91` | Ampliar reglas (`os`, `pathlib`, `open`, `from x import y`, R/Julia) o declararlo heurístico; no es un sandbox. |

### Medios

| ID | Hallazgo | Evidencia | Remediación |
|---|---|---|---|
| M1 | Sandbox local débil y symlinks | `quarto_engine/runner.py:94`, `:136-142` | Forzar modo Docker para contenido no confiable; evitar `chmod 0777`; `copytree(symlinks=True)` + validar symlinks; no montar el socket Docker. |
| M2 | Secretos en argv SSH y `.env` 0644 | `.gitlab-ci.yml:72` | Escribir `.env` con `install -m 600`; pasar secretos por stdin/heredoc, no por argumentos; variables masked/protected. |
| M3 | Token GitLab en URL del remote | `.gitlab-ci.yml:116-126` | Usar `http.extraHeader` o credential helper; limpiar remote al final. |
| M4 | Sin CSP/HSTS | `app/__init__.py:70-78` | CSP con nonce/hash, `frame-ancestors 'none'` en admin; HSTS en Caddy/Nginx. |
| M5 | Sin `TRUSTED_HOSTS`/`ProxyFix` | `app/__init__.py` | Configurar `TRUSTED_HOSTS` y `ProxyFix(x_for=1, x_proto=1, x_host=1)`. |
| M6 | Rate limit en memoria y por worker | `app/__init__.py:13,36`, `app/admin.py:85` | Redis para Flask-Limiter; límite global razonable; `ProxyFix` para IP real. |
| M7 | Contraseña plana permitida en `testing` | `app/admin.py:70` | Eliminar o condicionar a un flag `DEV_ALLOW_PLAINTEXT` explícito. |
| M8 | Timeouts incompatibles | `Dockerfile:16`, `.env.example:5,11` | Mover render/LLM a worker/cola; alinear `gunicorn --timeout` con `QUARTO_TIMEOUT`/`LM_STUDIO_TIMEOUT`. |

### Bajos / higiene

- Admin sin `Cache-Control: no-store` ni `X-Robots-Tag: noindex`.
- `/blog/admin/` con barra final devuelve 404.
- Publicar puerto solo en `127.0.0.1`; añadir `cap_drop: [ALL]`, `pids_limit`, `cpus`.
- Pinnear imágenes base y de CI por digest.
- `preexec_fn` con Gunicorn `--threads=4` puede colgar workers; usar proceso dedicado/cola.

### Checklist de despliegue VPS

- [ ] `SECRET_KEY` fuerte (`openssl rand -hex 32`), sin fallback.
- [ ] `BLOG_ADMIN_PASSWORD_HASH` generado con `blogctl hash-password`.
- [ ] `SESSION_COOKIE_SECURE=true`; TLS obligatorio.
- [ ] `ProxyFix` + `TRUSTED_HOSTS`.
- [ ] Puerto `8000` solo en loopback; firewall.
- [ ] Caddy/Nginx delante con HSTS, compresión y caché de assets.
- [ ] `read_only`, `tmpfs /tmp`, `no-new-privileges`, `cap_drop: ALL`.
- [ ] Sin socket Docker montado en la app.
- [ ] Backups de `content/` y `app/static/generated/`.
- [ ] Alertas de intentos de login fallidos y 429.
- [ ] Revisión periódica de CVEs con Dependabot.
- [ ] Rotación de `SECRET_KEY`, token GitLab y contraseña admin.

### Quarto (diseño objetivo)

- Render en contenedor aislado (`--network none`, `--read-only`, límites, non-root).
- Sin ejecución por defecto; aprobación explícita separada.
- Ejecución en servicio/worker dedicado, nunca en el worker web.
- Validar que el output no contenga symlinks ni rutas fuera del workspace.
- Escáner ampliado + revisión humana; documentar que no es un sandbox.

### CI/CD

- [ ] `.env` remoto con permisos 600.
- [ ] Secretos fuera de argv y de logs.
- [ ] Token GitLab no persistido en `.git/config`.
- [ ] Variables masked/protected.
- [ ] Acciones e imágenes pinneadas por SHA/digest.
- [ ] `pip-audit` en el pipeline.
- [ ] Deploy a producción con aprobación manual.
