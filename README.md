# Portfolio Flask v4.1.0

Portafolio editorial minimalista con Flask, selector de tema claro/oscuro y un laboratorio editorial híbrido Markdown + Quarto.

La interfaz v4.1 es sobria y tipográfica: papel cálido, tinta casi negra, un único acento terracota, titulares en serif y cuerpo IBM Plex Sans. Inicio en formato índice (trabajo, notas y capacidades), sin tarjetas, sombras, diagramas falsos, fondos 3D ni efectos de neón.

## Diagrama de funcionamiento

```mermaid
flowchart TD
    subgraph Usuario
        WEB[Navegación pública: inicio, proyectos y notas]
        BLOG[Notas técnicas y casos de estudio]
        ADMIN[Panel /blog/admin protegido]
    end

    WEB --> API[Flask app wsgi.py]
    BLOG --> API
    ADMIN --> API

    API --> PC[content/profile.json + projects.json]
    API --> BPOSTS[(content/blog/ posts Markdown)]
    API --> PAPI[API /api/projects JSON + /health]

    subgraph Pipeline editorial
        SRC[Fuente .md / .qmd] --> SCAN[Escaneo estático]
        SCAN -->|APROBADO| RENDER[Render Quarto/GFM]
        RENDER --> EX[Ejecución segura aprobada]
        EX --> PUB[Publicación al blog]
        LLM[LM Studio local] --> GEN[Generación de post]
        GEN --> QC[Quality score + portadas 1200x630 / 1080x1080]
        QC --> PUB
    end

    ADMIN --> SRC
    ADMIN --> SCAN
```

## Arquitectura

```text
app/
├── routes.py        # páginas, blog, /api/projects, /health
├── content.py       # perfil y proyectos (JSON)
├── admin.py         # panel protegido del blog
├── quarto_admin.py  # admin del pipeline Quarto
├── gitlab.py        # commit/push del post publicado vía API GitLab
└── quick_publish.py # publicación directa controlada
blog_engine/         # frontmatter, pipeline, renderer, sanitizer, LLM, social_card
quarto_engine/       # pipeline, runner, scanner, publisher, storage (Quarto)
deploy/ docker/      # Docker endurecido + Gunicorn
```

- Diseño público oscuro por defecto con selector de tema claro/oscuro.
- Navegación pública: trabajo seleccionado, capacidades, notas técnicas y contacto.
- Casos de estudio con contexto, arquitectura, resultados y ficha de proyecto.
- Notas técnicas Markdown con buscador en vivo, categorías, tabla de contenidos, relacionados y RSS.
- Pipeline editorial con LM Studio, fallback local, sanitización, quality score y portadas automáticas.
- Fuentes `.qmd`, código reproducible, render GFM, logs y publicación automática al blog.
- Puerta de ejecución: escaneo estático, aprobación explícita y render seguro sin código por defecto.
- Panel protegido en `/blog/admin` con edición, revisión, programación y publicación.
- `prefers-reduced-motion`, foco visible y navegación móvil accesible.
- API JSON en `/api/projects` y health check en `/health`.
- Docker endurecido, Gunicorn y tests con Pytest.

## Inicio rápido

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
flask --app wsgi run --debug
```

Abrir `http://127.0.0.1:5000`.

## Docker

```bash
cp .env.example .env
docker compose up --build -d
```

Abrir `http://127.0.0.1:8000`.

## Quarto

Para usar el CLI local instala Quarto y deja `QUARTO_RUNNER_MODE=local`. También puedes crear el renderer aislado incluido:

```bash
./scripts/build_quarto_renderer.sh
export QUARTO_RUNNER_MODE=docker
```

El contenedor corre sin red, con filesystem de solo lectura, usuario no privilegiado y límites de CPU, memoria y procesos. El panel nunca ejecuta bloques de código por defecto: primero revisa el escaneo y pulsa `APPROVE_EXECUTION`.

```bash
python blogctl.py quarto-create --source notas.md --title "Mi tutorial" --no-llm
python blogctl.py quarto-list
python blogctl.py quarto-scan review mi-tutorial
python blogctl.py quarto-render review mi-tutorial
python blogctl.py quarto-approve review mi-tutorial
python blogctl.py quarto-render review mi-tutorial --execute
python blogctl.py quarto-publish review mi-tutorial
```

## Personalización obligatoria

Antes de publicar:

1. Editar `content/profile.json` y añadir un correo público en `email` si quieres recibir consultas.
2. Revisar métricas y textos para asegurar que no expongan información confidencial.
3. Ajustar o agregar casos en `content/projects.json`.
4. Añadir el CV y enlaces públicos cuando estén disponibles.

## Publicar tutoriales

Las entradas viven en `content/blog/`. Copia `_PLANTILLA.md.example`, completa sus metadatos y escribe Markdown. Consulta `BLOG_GUIDE.md` para el flujo editorial completo.

## Motor editorial automático

```bash
python blogctl.py hash-password 'contraseña-administrativa'
python blogctl.py create --source notas.md --type tutorial --no-llm
python blogctl.py list
python blogctl.py validate review slug-del-post
python blogctl.py publish review slug-del-post
```

El panel no habilita contraseñas planas en producción. Configura `BLOG_ADMIN_PASSWORD_HASH`, `SECRET_KEY` y, si utilizarás IA local, `LM_STUDIO_URL` y `LM_STUDIO_MODEL`.

Las portadas se generan en 1200×630 y 1080×1080. El pipeline nunca publica directamente una fuente nueva: primero pasa por `drafts` o `review`.

## Rendimiento y accesibilidad

- Sin WebGL ni fondos animados: solo CSS y JavaScript mínimo.
- Fuentes locales: IBM Plex Sans (woff2) y JetBrains Mono.
- Selector claro/oscuro persistente con `localStorage` y fallback seguro si no está disponible.
- Navegación móvil con estado `aria-expanded` y cierre con Escape.
- Foco visible, enlaces semánticos y respeto por `prefers-reduced-motion`.

## Validación

```bash
pytest -q
ruff check .
```

## GitHub Pages

Esta modalidad genera HTML desde las plantillas Flask y publica la portada, los
casos de estudio, las notas técnicas con búsqueda y filtros en el navegador, el RSS y la
página 404. El panel editorial, Quarto, LM Studio y las APIs se ejecutan con Flask
en tu equipo o servidor. Para subir un artículo, publica su Markdown en
`content/blog/` y sube el commit junto con sus portadas o recursos generados.

1. Crea un repositorio público en GitHub y sube el contenido de esta carpeta a
   `main`, incluida la carpeta oculta `.github/workflows/`.
2. En **Settings → Pages → Build and deployment → Source**, selecciona **GitHub Actions**.
3. En **Actions → Publicar portafolio en GitHub Pages**, ejecuta **Run workflow**
   en `main` si el primer intento ocurrió antes de que activaras Pages.
4. Abre el enlace del entorno `github-pages` en la ejecución. Cada push a
   `main` ejecuta las pruebas, genera el sitio y despliega los archivos.

El workflow obtiene la URL automáticamente de Pages. Admite tanto un repositorio
de proyecto como el sitio de usuario y dominios personalizados configurados en GitHub.

### Probar la exportación en Linux

Con el entorno virtual activado y las dependencias instaladas:

```bash
preview_dir=$(mktemp -d)
python -m scripts.build_pages \
  --base-url http://127.0.0.1:8080/portafolio \
  --output "$preview_dir/portafolio"
python -m http.server 8080 --bind 127.0.0.1 --directory "$preview_dir"
```

Abre `http://127.0.0.1:8080/portafolio/`. Para repetir la exportación, usa un
directorio nuevo o vacío. Selecciona `http://127.0.0.1:8080` como URL base si
quieres simular un sitio publicado en la raíz.

## Producción

El contenedor ejecuta Gunicorn como usuario sin privilegios, con filesystem de solo lectura y health check. En un servidor público se recomienda ubicar Nginx o Caddy delante del puerto 8000 para TLS, compresión y caché de assets.

## Rediseño 4.1.0

La portada usa un sistema editorial de papel: tema claro inicial y selector
persistente de tema claro/oscuro. El trabajo se presenta como índice numerado,
las notas como lista con fecha y las capacidades como fichas de texto con
entregables desplegables. Las métricas de cada caso se muestran en una tabla
discreta con su fuente reportada.

Las portadas de las notas se generan con un diseño tipográfico sobrio (papel,
regla fina, título serif) desde `blog_engine/social_card.py`.

### Personalizar recursos

- En `content/projects.json`, configura `featured`, `maturity`, `visual`,
  `cover` y `gallery`. Para una captura real utiliza
  `"cover": {"src": "images/projects/slug/cover.webp", "alt": "Descripción"}`.
- Guarda imágenes en `app/static/images/`, diagramas en `app/static/diagrams/` y
  documentos públicos (CV) en `app/static/documents/`. La exportación los incluye.
  Todo archivo en estos directorios será público: elimina material sensible.
- Para mostrar el CV, configura `cv_path` en `content/profile.json` con la ruta
  relativa a static, por ejemplo `documents/cv.pdf`. Completa correo y LinkedIn
  únicamente con tus enlaces reales.
- El panel editorial y los pipelines Quarto/Markdown siguen funcionando en Flask.
  Las páginas de GitHub Pages permanecen estáticas.
