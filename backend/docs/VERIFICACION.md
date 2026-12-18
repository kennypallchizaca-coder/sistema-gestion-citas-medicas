# Verificación del bloque de Alex

Ejecución local con Python 3.12, Django 5.2.20 y PostgreSQL 17 en Docker. El registro completo está en pruebas-postgresql.txt.

Comandos ejecutados desde backend

```powershell
docker compose up -d --wait
python manage.py migrate --noinput
python manage.py test core --verbosity 2
python manage.py makemigrations --check --dry-run
python manage.py spectacular --file docs/openapi.yaml --validate --fail-on-warn
```

Las 14 pruebas cubren 401/403 de rutas protegidas, rechazo de ingreso inactivo, creación y duplicados, contraseñas débiles, revocación por desactivación y cambio de contraseña, permisos operativos, duración positiva en API y base, filtros de auditoría, bitácora sin escritura, rollback ante fallo de auditoría, usuario inexistente y apertura de OpenAPI/Swagger.

El cambio de duración no modifica otras tablas. Agenda debe guardar la duración de cada cita al crearla. Esta aceptación integrada requiere el módulo de Agenda. No se han ejecutado las pruebas de carga, restauración, disponibilidad mensual, usabilidad o compatibilidad del sistema completo.
