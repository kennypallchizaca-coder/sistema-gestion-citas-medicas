# Instalación local del backend

El backend utiliza Python 3.12, Django REST Framework y PostgreSQL 17. Las versiones de las dependencias están fijadas en `backend/requirements.txt`.

## Arranque en PowerShell

Abrir una terminal en la carpeta backend del repositorio.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
docker compose up -d --wait
$env:DJANGO_DEBUG="1"
$env:DEMO_ADMIN_PASSWORD="Una-clave-demo-larga-587!"
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Swagger está en http://127.0.0.1:8000/api/docs/ y OpenAPI en /api/schema/. POST /api/auth/login/ recibe username y password. En Authorize escribir `Token <token>`. Usuario inicial admin.demo. Las variables de .env.example se configuran en el entorno del proceso, Django no carga automáticamente ese archivo. Docker Compose sí lee .env. Usar el mismo POSTGRES_PASSWORD en ambos procesos.

```powershell
python manage.py test
python manage.py spectacular --file docs/openapi.yaml --validate --fail-on-warn
```

Para migrar Agenda se necesitan permisos de instalación de `btree_gist`. Las pruebas usan la base configurada y requieren permisos para crear una base de pruebas. SQLite no sustituye las pruebas de PostgreSQL.

## Contratos para el equipo

Usuarios usan IDs enteros del modelo estándar de Django. Profile enlaza user_id y define ADMIN, RECEPTION, DOCTOR, CASHIER y ACCOUNTING. Las diferencias de roles con la SRS y la SDD están documentadas en la [matriz de trazabilidad](TRAZABILIDAD_T02_03.md). ADMIN administra usuarios, parámetros y bitácora. Cada módulo debe comprobar su permiso de servidor y la relación del actor con el recurso. Ausencia de token da 401 y permiso insuficiente da 403 en rutas protegidas.

Los controladores validan entrada y llaman servicios. Los servicios coordinan reglas y transacciones. Repositories concentra consultas de entidades del módulo. La autenticación usa los componentes estándar de Django y DRF. Errores de validación usan campos con listas de mensajes y errores generales usan detail.

La duración está en Parameter con ID 1. Agenda copia `duration_minutes` a cada cita nueva y conserva el valor de las citas ya creadas cuando cambia el parámetro. La bitácora recibe actor, acción, entidad, ID y detalles sin secretos mediante repositories.audit dentro de la transacción del servicio del módulo. Solo administradores pueden consultarla, filtrando actor_id, action, entity, since y until. No hay rutas de edición o borrado.

## Límites del entorno local

Para ver qué requisitos se verificaron y cuáles siguen pendientes, consulta la [matriz de trazabilidad](TRAZABILIDAD_T02_03.md). Un arranque local no demuestra que el sistema cumpla las metas de producción.

Configuración local de desarrollo. Antes de publicar definir una clave aleatoria, HTTPS, hosts y secretos propios. No usar datos reales en la demo.
