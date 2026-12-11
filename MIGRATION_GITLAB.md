# Migración a GitLab

## Objetivo
Migrar el portfolio terminal Flask a un repositorio GitLab, reemplazando las métricas obsoletas y estableciendo el control de versiones profesional.

## Pasos

### 1. Preparar el repositorio local
```bash
# Inicializar git
git init

# Agregar archivos al staging
git add .

# Commit inicial
git commit -m "Initial portfolio setup"

# Renombrar rama principal a main
git branch -M main
```

### 2. Crear repositorio en GitLab
1. Ir a GitLab y crear nuevo proyecto portfolio-terminal-flask
2. Seleccionar "Initialize with a README" o "Push an existing folder"
3. Copiar la URL del repositorio

### 3. Vincular y push
```bash
# Agregar remote de GitLab
git remote add origin git@gitlab.com:username/portfolio-terminal-flask.git

# Push inicial
git push -u origin main
```

### 4. Migrar contenido del portfolio
- `content/profile.json`: Datos del perfil (ahora sin métricas artificiales)
- `content/projects.json`: Proyectos del portafolio
- `content/blog/`: Entradas de blog
- `app/`: Código fuente de la aplicación Flask
- `docker/`: Configuración Docker
- `deploy/`: Scripts de despliegue

### 5. Actualizar CI/CD en GitLab
Crear archivo `.gitlab-ci.yml` para integración continua:
```yaml
stages:
  - test
  - lint
  - deploy

test:
  stage: test
  script:
    - python -m pytest tests/

lint:
  stage: lint
  script:
    - ruff check .
    - ruff format --check .

deploy:
  stage: deploy
  script:
    - echo "Deploy to production"
  only:
    - main
```

### 6. Configurar variables de entorno en GitLab
- `SECRET_KEY`
- `BLOG_ADMIN_PASSWORD`
- `QUARTO_BIN`
- `LM_STUDIO_URL`
- Variables sensibles en CI/CD settings

### 7. Desactivar métricas removidas
Las siguientes métricas fueron removidas de `content/profile.json`:
- ✅ "100+ repositorios y proyectos"
- ✅ "50+ servidores administrados"  
- ✅ "3 ambientes productivos"

Estas fueron reemplazadas por datos reales del repositorio GitLab unido al portafolio.

### 8. Verificación
```bash
# Verificar que la app sigue funcionando
cd portfolio_terminal_flask
python -c "from app import create_app; app = create_app(); print('App OK')"

# Verificar que las métricas ya no aparecen
grep -c "100\|50\|ambientes" content/profile.json
# Debería retornar 0
```
### Configuración de instancias privadas

Define `GITLAB_API_URL` y `GITLAB_PROJECT_ID` en el entorno local para sincronizar
publicaciones. En CI se usan por defecto `CI_API_V4_URL` y `CI_PROJECT_ID`.
Define `STAGING_URL` y `PRODUCTION_URL` para mostrar los enlaces de ambos
entornos, y `COLLECTOR_URL` si usas el recolector de fallos.
