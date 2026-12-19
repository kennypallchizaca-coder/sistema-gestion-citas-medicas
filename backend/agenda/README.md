# Módulo de agenda

Responsable: José Vanegas. Este módulo gestiona los horarios de los médicos y las citas del consultorio. Utiliza Django REST Framework y PostgreSQL, y se integra con `registros` para pacientes y médicos y con `core` para permisos, parámetros y auditoría.

## Estado del desarrollo

| Requisito | Alcance actual |
| --- | --- |
| RF07: disponibilidad | Crear, listar, modificar y eliminar intervalos de atención y bloqueo. |
| RF08: reserva | Reservar una cita con control de disponibilidad y solapamientos. |
| RF09–RF10 | Reprogramar y cancelar citas pendientes con auditoría. |
| RF11 | Consulta por cédula con control de identidad y respuesta mínima. |

## Datos y reglas

- **Disponibilidad:** pertenece a un médico y tiene inicio, fin y tipo `ATENCION` o `BLOQUEO`. El fin debe ser posterior al inicio.
- **Cita:** relaciona un paciente con un médico y guarda inicio, fin, duración, motivo y estado. Los estados definidos son `PENDIENTE`, `ATENDIDA` y `CANCELADA`.
- Una reserva debe quedar completamente dentro de un intervalo de atención del médico y no puede cruzar un bloqueo. El médico debe estar activo.
- La duración se obtiene del parámetro general de `core` y se copia a la cita; un cambio posterior del parámetro no modifica la duración guardada.
- PostgreSQL impide cruces entre citas no canceladas del mismo médico o paciente. Los intervalos usan el límite inicial incluido y el final excluido: una cita puede comenzar justo cuando termina otra.
- Un bloqueo nuevo o modificado no puede cruzar una cita pendiente. Al modificar o eliminar un intervalo de atención, no se puede dejar sin cobertura completa a una cita pendiente que dependía de él. Se admite otra disponibilidad de atención del mismo médico que cubra por completo la cita; varios intervalos parciales no se suman. Las reservas y los cambios de disponibilidad usan un bloqueo transaccional común del médico para coordinar operaciones simultáneas.
- Los cambios de disponibilidad y las reservas generan eventos de auditoría dentro de la misma transacción que el cambio.

## Autenticación y permisos

Las operaciones de gestión de agenda requieren un token de DRF y un usuario activo con perfil `ADMIN` o `RECEPTION` (también se admite un superusuario). Para la consulta por cédula también se admite al usuario vinculado al propio paciente. Incluye el token en el encabezado:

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
| GET | `/api/v1/pacientes/{cedula}/citas` | Consultar citas por cédula autorizada. | `200` |

Un intervalo inexistente en `PATCH` o `DELETE` devuelve `404`. Los datos inválidos, la falta de cobertura, los cambios que dejarían citas pendientes sin atención y los bloqueos incompatibles devuelven `400`. Una reserva que cruza una cita no cancelada por médico o paciente devuelve `409`.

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

Los resultados y límites de la última verificación están en [VERIFICACION_AGENDA.md](../docs/VERIFICACION_AGENDA.md). La cuenta de PostgreSQL necesita permisos para instalar `btree_gist` y crear la base de pruebas. Las pruebas de agenda incluyen casos simultáneos sobre PostgreSQL; SQLite no verifica las restricciones de exclusión ni sustituye esas pruebas.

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


## Consulta por cédula (RF11)

`GET /api/v1/pacientes/{cedula}/citas` devuelve una lista JSON con únicamente `id`, `inicio`, `fin`, `medico` (identificador) y `estado`. Incluye los estados de cita almacenados, sin motivo ni datos clínicos.

- `ADMIN`, `RECEPTION` y superusuarios activos pueden consultar cualquier cédula válida.
- Un usuario activo vinculado a un paciente puede consultar exclusivamente la cédula de ese paciente; las demás identidades reciben `403`. No se requiere crear un perfil de paciente.
- Sin autenticación se devuelve `401`. El permiso se comprueba antes de validar la cédula o revelar resultados. Para un usuario autorizado, una cédula ecuatoriana inválida devuelve `400`; una cédula válida sin citas devuelve `200` y `[]`, exista o no el paciente.

```http
GET /api/v1/pacientes/0102030400/citas
Authorization: Token <token>
```

El ejemplo usa una cédula ficticia.

**Compatibilidad temporal:** mientras se integra la actualización de `registros`, la consulta de Agenda acepta cédulas válidas con prefijo `30` mediante `agenda.validadores`. El registro de pacientes sigue usando el validador de `registros` y necesita esa actualización para aceptar el mismo prefijo. Tras integrar la rama de Registros, se debe retirar esta compatibilidad temporal y volver a usar directamente el validador compartido.


## Declaración de uso de inteligencia artificial

**Herramienta utilizada:** Codex de OpenAI. Se utilizó como apoyo para implementar, documentar y verificar el módulo de agenda. Las solicitudes y respuestas siguientes son fragmentos o resúmenes de las interacciones realizadas; deben revisarse antes de la entrega académica.

### Consulta 1: reservas y solapamientos

**Solicitud (fragmento real):** «BLOQUE 3 — Reserva de citas (RF08) [...] Validar médico activo, disponibilidad y duración. [...] Impedir cruces por médico y paciente. [...] Probar reservas simultáneas en PostgreSQL real.»

**Respuesta (fragmento real):** «La reserva integra los pacientes y médicos existentes, comprueba que el médico esté activo y que el horario esté cubierto por atención sin bloqueos, y conserva en la cita la duración configurada.»

**Fragmento del código apoyado por IA**, en `agenda/services.py`:

```python
except IntegrityError as exc:
    nombre = getattr(getattr(exc.__cause__, 'diag', None), 'constraint_name', None)
    if nombre in ('cita_medico_sin_solapamiento', 'cita_paciente_sin_solapamiento'):
        raise ConflictoCita() from exc
    raise
```

**Revisión crítica:** El controlador valida la entrada y delega al servicio; el servicio coordina repositorios, transacción y auditoría. El fragmento identifica las restricciones de PostgreSQL que indican solapamiento y permite responder `409`, sin ocultar errores de integridad distintos. Se ejecutaron pruebas de reservas simultáneas en PostgreSQL y una prueba manual en Swagger. Las pruebas cubren casos concretos, pero no garantizan ausencia de errores; falta la revisión del integrante responsable y la integración con los demás módulos.

### Consulta 2: error al ejecutar las pruebas

**Solicitud real:** «eso me salio», acompañada de la salida de la terminal con `connection refused` para PostgreSQL y los mensajes de que `uv` y `docker` no estaban disponibles.

**Respuesta (resumen):** La IA identificó que las dependencias de Python estaban instaladas, pero PostgreSQL no estaba en ejecución; indicó cómo instalar Docker en Manjaro e iniciar el servicio definido por el proyecto. Después se ejecutaron las migraciones y las pruebas con PostgreSQL.

**Revisión crítica:** El error ocurría antes de ejecutar las pruebas, por falta de conexión a la base de datos; no demostraba un fallo de los modelos. La solución se confirmó al iniciar el contenedor y ejecutar las pruebas realmente. `uv` no era necesario porque se había preparado el entorno virtual con `venv` y `pip`.

Cada integrante debe revisar y completar su propia declaración con las interacciones y correcciones que correspondan a su entrega.
