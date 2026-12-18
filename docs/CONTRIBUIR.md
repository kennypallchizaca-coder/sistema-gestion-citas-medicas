# Trabajo del equipo

## Inicio

Clonar el repositorio y seguir [la guía de instalación](INSTALACION.md) para instalar Python 3.12, dependencias y PostgreSQL. Ejecutar los comandos desde backend. La documentación de servicios está en /api/docs/.

```powershell
git clone https://github.com/kennypallchizaca-coder/sistema-gestion-citas-medicas.git
cd sistema-gestion-citas-medicas
git switch -c feature/nombre-modulo
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
docker compose up -d --wait
python manage.py migrate
```

Para crear el usuario ficticio y arrancar el servidor seguir [la guía de instalación](INSTALACION.md). Cada persona utiliza una rama propia y vincula su PR con la tarea correspondiente.

## Reparto y dependencias

| Responsable | Carpeta propuesta | Tareas en GitHub | Dependencias |
|---|---|---|---|
| Alex Guaman | backend/core | #1, #2, #11 | Infraestructura, seguridad e integración |
| Miguel Vanegas | backend/registros | #3, #10 | Seguridad; pacientes, receptores y médicos |
| José Vanegas | backend/agenda | #4, #5 | Seguridad y registros |
| Geovanni Zuñiga | backend/clinica | #6, #7 | Seguridad, registros y agenda |
| Daniel Guanga | backend/caja | #8, #9 | Seguridad y registros |
| Cada integrante | Su informe individual | #12 | Evidencia y revisión de su módulo |

Consultar los criterios completos en las issues y en 02_Backlog_editable.csv. Las carpetas propuestas contienen instrucciones de incorporación. Todavía no contienen implementación de los módulos.

## Incorporación de un módulo

Crear models.py, repositories.py, services.py, serializers.py, views.py, urls.py y tests.py en la carpeta del módulo. Añadir __init__.py y migrations/__init__.py. Registrar la app en INSTALLED_APPS dentro de config/settings.py y sus rutas mediante include en config/urls.py. Crear migraciones con `python manage.py makemigrations nombre_modulo` y aplicarlas con `python manage.py migrate`. Revisar con el equipo las relaciones antes de crear migraciones que dependan de otra app.

Los controladores validan entradas y llaman servicios. Los servicios aplican reglas y transacciones. Los repositorios concentran consultas de modelos. Usar settings.AUTH_USER_MODEL para relaciones con usuarios. El perfil y los permisos de infraestructura están en core. Consultar el contrato de duración y auditoría en [la guía de instalación](INSTALACION.md). Los perfiles de cada módulo deben comprobarse en el servidor y también debe verificarse la relación del actor con el recurso.

## Antes de abrir un PR

Ejecutar desde backend

```powershell
python manage.py test
python manage.py makemigrations --check --dry-run
python manage.py spectacular --file docs/openapi.yaml --validate --fail-on-warn
```

Incluir código, migraciones, datos ficticios, pruebas de validación y permisos, documentación de endpoints y registro real de IA. Abrir el PR hacia main, indicar la issue y solicitar revisión cruzada. Un requisito solo se considera verificado cuando existe evidencia de su caso de aceptación. GitHub Actions ejecuta las pruebas con PostgreSQL.

## Documentos del proyecto

El plan de trabajo, el backlog y las indicaciones están en docs. El código está en backend. La documentación técnica está en backend/docs. El PDF individual de Alex está en docs. Los demás integrantes deben conservar sus propios informes. La SRS, la SDD y la plantilla oficial deben incorporarse cuando el equipo disponga de ellas con autorización.
