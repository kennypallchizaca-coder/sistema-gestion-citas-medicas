# Verificación de Agenda — José Vanegas

## Alcance y entorno

El 19 de diciembre de 2026 se verificó la rama `feature/agenda-jose` después de la corrección para conservar la cobertura de citas pendientes. Se utilizaron el entorno virtual del proyecto, Django 5.2.20 y PostgreSQL, con bases de pruebas aisladas y datos ficticios. La base de pruebas se creó con un nombre temporal distinto y se eliminó al terminar. No se usaron datos reales para las pruebas.

## Resultados comprobados

| Comprobación | Resultado |
| --- | --- |
| Pruebas de `agenda` | 43 ejecutadas, todas aprobadas. |
| Suite completa del proyecto | 86 ejecutadas, todas aprobadas. |
| `makemigrations --check --dry-run` | No se detectaron cambios de modelos que requieran una nueva migración. |
| OpenAPI | Regenerado y validado con `--validate --fail-on-warn`, sin advertencias. |

Las pruebas de cobertura comprueban que no se pueda borrar, reducir, desplazar o convertir la única atención que cubre una cita pendiente; permiten el cambio cuando otra disponibilidad del mismo médico cubre completamente la cita. También comprueban que no se sumen intervalos parciales, que los cambios rechazados no alteren datos ni registren auditoría, y que una reserva simultánea con la eliminación no deje una cita pendiente sin cobertura. Las pruebas existentes abarcan permisos, reserva, reprogramación, cancelación, consulta por cédula y restricciones de PostgreSQL.

Para la ejecución automatizada se utilizó un archivo temporal de configuración Django fuera del repositorio que importó `config.settings` y asignó a `DATABASES['default']['TEST']['NAME']` un nombre único mediante `uuid`. Se ejecutaron las pruebas del módulo y la suite completa con esa configuración. La comprobación de migraciones consultó la base administrativa `postgres`, sin modificar datos de aplicación. La validación de OpenAPI utilizó el comando siguiente desde `backend`:

```sh
python manage.py spectacular --file docs/openapi.yaml --validate --fail-on-warn
```

Para reproducir las pruebas, configura una base PostgreSQL de desarrollo sin datos reales, con permisos para crear una base de pruebas y la extensión `btree_gist`, activa el entorno virtual y ejecuta desde `backend`:

```sh
python manage.py test agenda
python manage.py test
python manage.py makemigrations --check --dry-run
python manage.py spectacular --file docs/openapi.yaml --validate --fail-on-warn
```

Django crea y elimina su base de pruebas; comprueba antes que el nombre configurado no coincida con una base que necesites conservar. SQLite no valida las restricciones de exclusión ni la concurrencia de PostgreSQL.

## Swagger y límites

El 19 de diciembre, antes de esta corrección, se probaron manualmente desde Swagger el inicio de sesión (`200`), la creación de disponibilidad (`201`), la reserva (`201`) y una reserva repetida (`409`) con datos ficticios en una base temporal. No se guardó una captura y no se afirma que los nuevos casos de cobertura se hayan probado manualmente en Swagger; se verificaron mediante pruebas automatizadas.

La rama y las tareas de Agenda requieren revisión del equipo. Las pruebas descritas no demuestran la integración ni el funcionamiento de los módulos de clínica o caja.
