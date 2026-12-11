# Guía para publicar en Notas técnicas

Notas técnicas lee archivos Markdown desde `content/blog/`. No necesitas modificar Python, rutas ni plantillas para publicar.

## Crear una entrada

1. Copia `content/blog/_PLANTILLA.md.example`.
2. Renómbrala usando un slug estable, por ejemplo `automatizar-backups-postgresql.md`.
3. Completa el frontmatter YAML.
4. Escribe el contenido en Markdown.
5. Ejecuta las pruebas y reinicia la aplicación.

```bash
cp content/blog/_PLANTILLA.md.example content/blog/automatizar-backups-postgresql.md
pytest -q
```

## Campos obligatorios

| Campo | Ejemplo | Uso |
| --- | --- | --- |
| `title` | `Backups PostgreSQL verificables` | Título y SEO |
| `summary` | Resumen concreto | Listado, metadescripción y RSS |
| `published` | `2026-09-01` | Orden cronológico |
| `category` | `Bases de datos` | Filtro principal |
| `tags` | `[PostgreSQL, Linux]` | Búsqueda y relacionados |
| `level` | `INTERMEDIO` | Expectativa técnica |

`type` y `series` son opcionales, pero recomendados.

## Estructura editorial recomendada

1. Problema y alcance.
2. Arquitectura o flujo.
3. Implementación reproducible.
4. Validación.
5. Fallos frecuentes.
6. Hardening y producción.

El sistema calcula el tiempo de lectura, genera tabla de contenidos desde encabezados `##` y `###`, sanitiza HTML, relaciona artículos por categoría/etiquetas y actualiza el feed RSS.

## Generación automática

### Panel web

1. Genera el hash de la contraseña:

```bash
python blogctl.py hash-password 'una-frase-segura-y-larga'
```

2. Guarda el resultado en `.env` como `BLOG_ADMIN_PASSWORD_HASH`.
3. Abre `/blog/admin/login`.
4. Pega una fuente, selecciona el tipo y genera el borrador.
5. Revisa el puntaje, edita, programa o publica.

### Línea de comandos

```bash
python blogctl.py create \
  --source notas/runbook.md \
  --type runbook \
  --category "DevOps / SRE" \
  --tags "Ansible,Linux" \
  --no-llm
```

Quita `--no-llm` para usar la API local de LM Studio.

### Bandeja automática

Copia archivos `.md` o `.txt` en `content/inbox/` y ejecuta:

```bash
python blogctl.py ingest
python blogctl.py publish-due
```

Las fuentes procesadas se conservan en `content/inbox/processed/`.

## Estados

| Directorio | Estado |
| --- | --- |
| `content/drafts` | Falló calidad o seguridad |
| `content/review` | Listo para revisión humana |
| `content/scheduled` | Aprobado con fecha futura |
| `content/blog` | Publicado |

## Automatización con systemd

Se incluyen una unidad y un timer en `deploy/systemd/`. Antes de habilitarlos, ajusta usuario y ruta `/opt/portfolio` según el servidor.

```bash
sudo cp deploy/systemd/portfolio-blog-publisher.* /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now portfolio-blog-publisher.timer
```

Comprueba su ejecución:

```bash
systemctl list-timers portfolio-blog-publisher.timer
journalctl -u portfolio-blog-publisher.service
```

## Código y tablas

Usa bloques cercados con el lenguaje:

````markdown
```python
print("listo")
```
````

No publiques credenciales, nombres internos, IP privadas, datos de clientes ni información que permita identificar infraestructura productiva.

## Publicaciones reproducibles con Quarto

Selecciona **Quarto reproducible** al generar una entrada en el panel. La fuente se guarda en `content/quarto/` y pasa por esta secuencia:

1. Generación y sanitización.
2. Escaneo estático de bloques `{python}`, `{bash}` y `{sh}`.
3. `RENDER_SAFE`, que produce GFM sin ejecutar código.
4. Aprobación humana opcional de ejecución.
5. Render, revisión y publicación en `content/blog/`.

Guardar un QMD revoca la aprobación anterior. Los imports de procesos, sockets y SSH, las llamadas dinámicas y comandos destructivos producen un bloqueo crítico. Las librerías de red generan advertencias.

### Renderer local

Instala Quarto en el host y configura:

```dotenv
QUARTO_BIN=quarto
QUARTO_RUNNER_MODE=local
```

El modo local aplica timeout y límites de memoria, CPU, procesos y tamaño de archivo, pero **no aísla el filesystem ni la red**. Úsalo únicamente con código propio y revisado.

### Renderer Docker recomendado

```bash
./scripts/build_quarto_renderer.sh
export QUARTO_RUNNER_MODE=docker
```

Este modo desactiva red, usa usuario no privilegiado, filesystem raíz de solo lectura, `no-new-privileges` y límites de recursos. Si Flask corre dentro de Docker, no montes el socket Docker en el servidor web; ejecuta los renders desde el CLI o un worker dedicado.

### Comandos

```bash
python blogctl.py quarto-create --source tutorial.qmd --no-llm
python blogctl.py quarto-list
python blogctl.py quarto-scan review slug-del-post
python blogctl.py quarto-render review slug-del-post
python blogctl.py quarto-approve review slug-del-post
python blogctl.py quarto-render review slug-del-post --execute
python blogctl.py quarto-publish review slug-del-post
```

El timer también ejecuta `quarto-publish-due`: vuelve a renderizar las entradas programadas y solo publica si el render termina correctamente.
