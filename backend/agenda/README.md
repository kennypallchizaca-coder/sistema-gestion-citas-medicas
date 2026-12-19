# Módulo agenda

Responsable: José Vanegas. Modelos iniciales de disponibilidad y citas para RF07–RF11.

`Disponibilidad` registra intervalos de atención o bloqueo por médico. `Cita` relaciona paciente y médico, conserva la duración reservada y distingue los estados pendiente, atendida y cancelada. PostgreSQL instala `btree_gist` en la migración y rechaza intervalos de cita superpuestos para el mismo médico o paciente, salvo citas canceladas; se permiten intervalos consecutivos. Las operaciones de negocio y sus endpoints se incorporarán en los siguientes bloques.

Ejecutar desde `backend`, con PostgreSQL configurado y permisos para crear la extensión y una base de pruebas:

```sh
python manage.py migrate
python manage.py test agenda
python manage.py makemigrations --check --dry-run
```

La prueba con SQLite no verifica las restricciones de exclusión de PostgreSQL.

## Disponibilidad y bloqueos (RF07)

Las rutas requieren token y perfil `ADMIN` o `RECEPTION`. Sin autenticación responden 401; otros perfiles reciben 403. La lista está paginada según la configuración global.

- `GET /api/agenda/disponibilidades/`: lista los intervalos.
- `POST /api/agenda/disponibilidades/`: crea un intervalo y devuelve 201.
- `PATCH /api/agenda/disponibilidades/{id}/`: modifica `inicio`, `fin` o `tipo` y devuelve 200. El médico no se modifica; para otro médico se crea otro intervalo.
- `DELETE /api/agenda/disponibilidades/{id}/`: elimina el intervalo y devuelve 204.

Ejemplo de creación:

```json
{"medico": 1, "inicio": "2027-01-15T09:00:00-05:00", "fin": "2027-01-15T10:00:00-05:00", "tipo": "BLOQUEO"}
```

`tipo` admite `ATENCION` y `BLOQUEO`. El fin debe ser posterior al inicio. La creación o modificación de un bloqueo que cruce una cita pendiente del médico devuelve 400; los intervalos consecutivos se permiten. Las modificaciones exitosas generan auditoría en la misma transacción. Un ID de intervalo inexistente devuelve 404. Las reglas de reserva se incorporarán en el bloque siguiente y deberán usar el mismo bloqueo del médico para coordinarse con estas operaciones.
