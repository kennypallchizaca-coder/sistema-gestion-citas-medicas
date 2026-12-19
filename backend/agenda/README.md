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
