# Backend del Grupo 01 · Alex Guaman

Implementación local de G01-01 y G01-02 a partir del plan disponible. Python 3.12, Django, DRF y PostgreSQL. Las versiones están fijadas en requirements.txt.

## Arranque en PowerShell

Abrir una terminal en la carpeta backend del repositorio.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
docker compose up -d
$env:DJANGO_DEBUG="1"
$env:DEMO_ADMIN_PASSWORD="Una-clave-demo-larga-587!"
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Swagger está en http://127.0.0.1:8000/api/docs/ y OpenAPI en /api/schema/. POST /api/auth/login/ recibe username y password. En Authorize escribir `Token <token>`. Usuario inicial admin.demo. Las variables de .env.example se configuran en el entorno del proceso, Django no carga automáticamente ese archivo. Docker Compose sí lee .env. Usar el mismo POSTGRES_PASSWORD en ambos procesos.

```powershell
python manage.py test
python manage.py spectacular --file docs/openapi.yaml --validate
```

Las pruebas usan la base configurada y requieren permiso para crear una base de pruebas. Para una comprobación auxiliar con SQLite usar `$env:TEST_SQLITE="1"`. Esto no valida PostgreSQL.

## Contratos para el equipo

Usuarios usan IDs enteros del modelo estándar de Django. Profile enlaza user_id y define ADMIN, RECEPTION, DOCTOR, CASHIER. Son roles propuestos pendientes de comparar con SRS/SDD. ADMIN administra usuarios, parámetros y bitácora. Cada módulo debe comprobar su permiso de servidor y la relación del actor con el recurso. Ausencia de token da 401 y permiso insuficiente da 403 en rutas protegidas.

Los controladores validan entrada y llaman servicios. Los servicios coordinan reglas y transacciones. Repositories concentra consultas de entidades del módulo. La autenticación usa los componentes estándar de Django y DRF. Errores de validación usan campos con listas de mensajes y errores generales usan detail.

La duración está en Parameter con ID 1. Agenda debe copiar duration_minutes a cada cita nueva y conservar ese valor al cambiar el parámetro. Este módulo no modifica citas existentes. Esa integración requiere el módulo de José. La bitácora recibe actor, acción, entidad, ID y detalles sin secretos mediante repositories.audit dentro de la transacción del servicio del módulo. Solo administradores pueden consultarla, filtrando actor_id, action, entity, since y until. No hay rutas de edición o borrado.

## Alcance pendiente

No se encontraron SRS T02.01, SDD T02.02 ni plantilla oficial. Repositorio asignado https://github.com/kennypallchizaca-coder/sistema-gestion-citas-medicas. DA1–DA4 y S1–S4 necesitan contrastarse con esos documentos. Los permisos del docente y módulos de los demás integrantes requieren sus recursos correspondientes. No se ha enviado nada a AVAC. La integración completa G01-11 depende de esos módulos. btree_gist y restricciones de solapamiento corresponden a Agenda y deben incorporarse con su migración.

Configuración local de desarrollo. Antes de publicar definir una clave aleatoria, HTTPS, hosts y secretos propios. No usar datos reales en la demo.
