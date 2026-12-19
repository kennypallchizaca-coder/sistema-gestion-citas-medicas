# Módulo de agenda

Responsable: José Vanegas. Este módulo gestiona los horarios de los médicos y las citas del consultorio. Utiliza Django REST Framework y PostgreSQL, y se integra con `registros` para pacientes y médicos y con `core` para permisos, parámetros y auditoría.

## Estado del desarrollo

| Requisito | Alcance actual |
| --- | --- |
| RF07: disponibilidad | Crear, listar, modificar y eliminar intervalos de atención y bloqueo. |
| RF08: reserva | Reservar una cita con control de disponibilidad y solapamientos. |
| RF09–RF10 | Reprogramar y cancelar citas pendientes con auditoría. |
| RF11 | Consulta por cédula pendiente del siguiente bloque. |

## Datos y reglas

- **Disponibilidad:** pertenece a un médico y tiene inicio, fin y tipo `ATENCION` o `BLOQUEO`. El fin debe ser posterior al inicio.
- **Cita:** relaciona un paciente con un médico y guarda inicio, fin, duración, motivo y estado. Los estados definidos son `PENDIENTE`, `ATENDIDA` y `CANCELADA`.
- Una reserva debe quedar completamente dentro de un intervalo de atención del médico y no puede cruzar un bloqueo. El médico debe estar activo.
- La duración se obtiene del parámetro general de `core` y se copia a la cita; un cambio posterior del parámetro no modifica la duración guardada.
- PostgreSQL impide cruces entre citas no canceladas del mismo médico o paciente. Los intervalos usan el límite inicial incluido y el final excluido: una cita puede comenzar justo cuando termina otra.
- Un bloqueo nuevo o modificado no puede cruzar una cita pendiente. Las reservas y los cambios de disponibilidad usan un bloqueo transaccional común del médico para coordinar operaciones simultáneas.
- Los cambios de disponibilidad y las reservas generan eventos de auditoría dentro de la misma transacción que el cambio.

## Autenticación y permisos

Los endpoints de este módulo requieren un token de DRF y un usuario activo con perfil `ADMIN` o `RECEPTION` (también se admite un superusuario). Incluye el token en el encabezado:

```http
Authorization: Token <token>
```

Obtén el token mediante `POST /api/auth/login/`. En Swagger, disponible en `/api/docs/`, usa **Authorize** con `Token <token>`. Una petición sin autenticación recibe `401` y un perfil sin permiso recibe `403`.

## Endpoints

| Método | Ruta | Operación | Respuesta exitosa |
| --- | --- | --- | --- |
| GET | `/api/agenda/disponibilidades/` | Listar intervalos; la respuesta está paginada. | `200` |
| POST | `/api/agenda/disponibilidades/` | Crear un intervalo de atención o bloqueo. | `201` |
| PATCH | `/api/agenda/disponibilidades/{id}/` | Modificar inicio, fin o tipo. | `200` |
| DELETE | `/api/agenda/disponibilidades/{id}/` | Eliminar un intervalo. | `204` |
| POST | `/api/agenda/citas/` | Reservar una cita. | `201` |
| POST | `/api/agenda/citas/{id}/reprogramar/` | Cambiar médico y horario de una cita pendiente. | `200` |
| POST | `/api/agenda/citas/{id}/cancelar/` | Cancelar una cita pendiente con motivo. | `200` |

Un intervalo inexistente en `PATCH` o `DELETE` devuelve `404`. Los datos inválidos, la falta de cobertura y los bloqueos incompatibles devuelven `400`. Una reserva que cruza una cita no cancelada por médico o paciente devuelve `409`.

### Crear disponibilidad

```http
POST /api/agenda/disponibilidades/
Content-Type: application/json
Authorization: Token <token>
```

```json
{
  "medico": 1,
  "inicio": "2027-01-15T09:00:00-05:00",
  "fin": "2027-01-15T12:00:00-05:00",
  "tipo": "ATENCION"
}
```

Para registrar una ausencia o interrupción, envía otro intervalo con tipo `BLOQUEO`. En una modificación se pueden enviar `inicio`, `fin` y `tipo`; el médico no se puede cambiar. Para otro médico se crea un intervalo nuevo.

### Reservar una cita

```http
POST /api/agenda/citas/
Content-Type: application/json
Authorization: Token <token>
```

```json
{
  "paciente": 1,
  "medico": 1,
  "inicio": "2027-01-15T09:00:00-05:00",
  "motivo": "Control"
}
```

El servidor calcula `fin` a partir de la duración configurada y devuelve la cita con su identificador, paciente, médico, inicio, fin, duración, motivo y estado. Los identificadores del ejemplo deben corresponder a registros existentes. Las fechas de los ejemplos son ilustrativas y expresan la zona horaria de Ecuador continental (`-05:00`).

## Ejecución y pruebas

Desde `backend`, inicia PostgreSQL conforme a [la guía de instalación](../../docs/INSTALACION.md), activa el entorno virtual y ejecuta:

```sh
python manage.py migrate
python manage.py test agenda
python manage.py makemigrations --check --dry-run
```

Para ejecutar todas las pruebas y validar OpenAPI:

```sh
python manage.py test
python manage.py spectacular --file /tmp/agenda-openapi.yaml --validate --fail-on-warn
```

La cuenta de PostgreSQL necesita permisos para instalar `btree_gist` y crear la base de pruebas. Las pruebas de agenda incluyen casos simultáneos sobre PostgreSQL; SQLite no verifica las restricciones de exclusión ni sustituye esas pruebas.

### Verificación manual en Swagger

El 19 de diciembre de 2026 se inició el servidor Django y se probaron las siguientes operaciones desde `/api/docs/`, con PostgreSQL y datos ficticios en una base temporal:

| Caso | Resultado observado |
| --- | --- |
| Inicio de sesión | `200`; se obtuvo un token. |
| Crear disponibilidad de atención | `201`; se registró el intervalo. |
| Reservar dentro de la disponibilidad | `201`; se creó una cita pendiente con duración de 30 minutos. |
| Repetir la reserva para el mismo horario | `409`; se rechazó el cruce de horario. |

Al finalizar se detuvo el servidor y se eliminó la base temporal. Los demás casos se verifican mediante las pruebas automatizadas.


## Reprogramación y cancelación (RF09–RF10)

Ambas operaciones requieren token y perfil `ADMIN` o `RECEPTION`, y solo admiten citas en estado `PENDIENTE`. Las citas `ATENDIDA` y `CANCELADA` no se pueden modificar con estas operaciones.

Para reprogramar, envía el médico de destino, el nuevo inicio y el motivo:

```http
POST /api/agenda/citas/1/reprogramar/
Authorization: Token <token>
Content-Type: application/json
```

```json
{"medico": 1, "inicio": "2027-01-15T10:00:00-05:00", "motivo": "Cambio de horario"}
```

La operación conserva el identificador y la duración original, incluso si cambió el parámetro general. Comprueba que el médico esté activo, que el nuevo intervalo esté cubierto por atención y libre de bloqueos, y que no cruce otras citas no canceladas del médico o paciente. Si falla, la cita conserva su horario original. Un cruce devuelve `409`.

Para cancelar, envía un motivo no vacío:

```http
POST /api/agenda/citas/1/cancelar/
Authorization: Token <token>
Content-Type: application/json
```

```json
{"motivo": "El paciente no puede asistir"}
```

La cita se conserva con estado `CANCELADA` y su motivo de cancelación; el horario queda libre para futuras reservas. Ambas operaciones guardan un evento de auditoría en la misma transacción; la reprogramación registra los horarios anterior y nuevo. Devuelven `400` ante una validación o estado inválido, `401` sin autenticación, `403` sin permiso y `404` si la cita no existe. Ambas respuestas exitosas incluyen la cita actualizada.
