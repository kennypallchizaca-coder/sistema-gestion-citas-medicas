# Sistema de gestión de citas médicas

API REST para un consultorio ambulatorio de una sola sede. Gestiona pacientes, médicos y citas, y reúne en un mismo backend la atención clínica y las operaciones de caja. Este repositorio contiene el servidor y su contrato OpenAPI; no incluye una aplicación web para pacientes.

## Funcionalidades

| Módulo | Alcance |
| --- | --- |
| Administración | Autenticación por token, usuarios, perfiles, parámetros y auditoría. |
| Registros | Pacientes, receptores de comprobantes, colaboradores y médicos. |
| Agenda | Disponibilidad, bloqueos, reserva, reprogramación, cancelación y consulta de citas. |
| Clínica | Consultas, historia clínica, enmiendas, prescripciones, órdenes imprimibles y certificados. |
| Caja | Cuentas, reglas contables, comprobantes, movimientos, asientos, reversos y reportes. |

## Puesta en marcha

Requiere Python 3.12 y PostgreSQL 17, que puede iniciarse con Docker Compose. Ejecuta los comandos desde la raíz del repositorio:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
docker compose up -d --wait
python manage.py migrate --noinput
python manage.py runserver
```

En PowerShell, activa el entorno con `.\.venv\Scripts\Activate.ps1`. En una base local vacía, las migraciones necesitan un usuario que pueda instalar la extensión `btree_gist`. Si usas una base externa, configura `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER` y `POSTGRES_PASSWORD` antes de iniciar Django.

- **Swagger UI:** [http://127.0.0.1:8000/api/docs/](http://127.0.0.1:8000/api/docs/)
- **Contrato OpenAPI:** [backend/docs/openapi.yaml](backend/docs/openapi.yaml)
- **Autenticación:** `POST /api/auth/login/` devuelve el token. En Swagger, usa **Authorize** con `Token <token>`. Para crear un administrador de demostración, define `DEMO_ADMIN_PASSWORD` en tu entorno y ejecuta `python manage.py seed_demo`. Usa solo datos ficticios.

## Arquitectura y verificación

El backend es un monolito modular con Django REST Framework. Las vistas reciben las solicitudes, los serializadores validan los datos, los servicios aplican las reglas de negocio y los repositorios consultan PostgreSQL. Las dependencias están fijadas en [requirements.txt](backend/requirements.txt).

Desde `backend/`, con PostgreSQL en ejecución:

```bash
python manage.py makemigrations --check --dry-run
python manage.py test
python manage.py spectacular --file docs/openapi.yaml --validate --fail-on-warn
```

El usuario de desarrollo requiere permisos para crear la base de pruebas. GitHub Actions ejecuta la verificación sobre PostgreSQL. SQLite no sustituye estas pruebas porque no aplica las restricciones de solapamiento de Agenda.

## Documentación y contribuciones

- [Registros](backend/registros/README.md) · [Agenda](backend/agenda/README.md) · [Clínica](backend/docs/VERIFICACION_CLINICA.md) · [Caja](backend/caja/README.md)
- [Guía de contribución](docs/CONTRIBUIR.md) · [Flujo de pruebas en GitHub Actions](.github/workflows/ci.yml)
- [Trazabilidad](docs/TRAZABILIDAD_T02_03.md) · [Operación y aceptación](docs/OPERACION_Y_ACEPTACION.md) · [Guía de presentación](docs/GUIA_DE_PRESENTACION.md)

Abre una rama por cambio y presenta un pull request. Integra mediante **merge commit** para conservar el historial y la autoría de los commits. La configuración de arranque es para desarrollo local; no uses datos clínicos reales ni las credenciales de demostración en producción.
