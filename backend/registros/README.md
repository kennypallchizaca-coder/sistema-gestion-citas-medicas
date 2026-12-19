# Módulo registros

Responsable: Miguel Vanegas. Issue [#3](https://github.com/kennypallchizaca-coder/sistema-gestion-citas-medicas/issues/3) (G01-03).
Relacionada y **pendiente**: issue #10 (verificación integrada); este módulo no la da por hecha.

Pacientes, receptores (facturación a terceros), colaboradores y médicos. Sigue la misma arquitectura en capas que `core`:
`views.py` (valida con serializers, aplica permisos y llama servicios) → `services.py` (reglas, transacción y auditoría) → `repositories.py` (consultas del ORM).

## Requisitos cubiertos

| Requisito | Qué se implementa | Dónde | Pruebas |
|---|---|---|---|
| RF04 Registro del paciente | Documento único por tipo, cédula válida (provincia 01–24 o 30, ecuatorianos inscritos en el exterior), fecha de nacimiento no futura, corrección auditada | `models.Paciente`, `services.guardar_paciente`, `validadores.cedula_valida` | `PacienteTests`, `CedulaValidaTests` |
| RF05 Facturación a terceros | Receptor ligado a un paciente sin modificar su identidad clínica | `models.Receptor`, `services.guardar_receptor` | `ReceptorTests` |
| RF06 Médicos y colaboradores | Alta, corrección y desactivación sin borrado físico; médico inactivo no recibe citas y sigue consultable | `models.Colaborador`, `models.Medico`, `services.medico_activo` | `ColaboradorMedicoTests` |
| RNF01 Control de acceso | Sesión y perfil verificados en servidor: 401 sin token, 403 sin permiso | `views.AccesoPacientes`, `views.AccesoColaboradores` | `PermisoTests` |
| RNF07 Integridad | Escritura y auditoría en la misma transacción; si la auditoría falla, no se guarda nada | `services._guardar` (`@transaction.atomic`) | `IntegridadTests` |

## Modelos y restricciones

Basados en la SDD (Figura 3 y Figura 7). Las longitudes no están fijadas en la SRS ni en la SDD: son una propuesta del módulo.

**Paciente**

| Campo | Tipo | Notas |
|---|---|---|
| `id` | BigAutoField | Identificador interno |
| `usuario` | OneToOne → User, opcional | `SET_NULL`; para que el paciente vea solo su identidad (RF11) |
| `tipo_documento` | CharField(16) | `CEDULA` o `PASAPORTE` |
| `numero_documento` | CharField(20) | Texto: conserva ceros iniciales (SRS 8.1) |
| `nombres` | CharField(150) | |
| `fecha_nacimiento` | DateField | No futura (validado en el servicio) |
| `contacto` | CharField(150) | Opcional en la API |

**Receptor**: `paciente` FK → Paciente (`PROTECT`), `razon_social` (200), `identificacion` (20), `direccion` (255), `contacto` (150). Un receptor pertenece a un solo paciente (supuesto S4).

**Colaborador**: `usuario` OneToOne → User opcional (`SET_NULL`), `documento` (20, único), `nombres` (150), `rol` (60, texto libre, distinto de `Profile.role`), `activo` (bool, por defecto `True`).

**Medico(Colaborador)**: herencia multitabla; `colaborador_ptr` es a la vez PK y FK hacia Colaborador (el `colaborador_id PK,FK` del ERD). Agrega `especialidad` (100) e `identificador_profesional` (50, único).

Restricciones en PostgreSQL (nombres reales, usados en `services.UNICOS` para devolver el error en el campo correcto):

| Tabla | Restricción | Tipo |
|---|---|---|
| `registros_paciente` | `paciente_documento_unico` (tipo_documento, numero_documento) | UNIQUE |
| `registros_paciente` | `registros_paciente_usuario_id_key` | UNIQUE |
| `registros_receptor` | `receptor_paciente_identificacion_unico` (paciente, identificacion) | UNIQUE |
| `registros_colaborador` | `registros_colaborador_documento_key` | UNIQUE |
| `registros_colaborador` | `registros_colaborador_usuario_id_key` | UNIQUE |
| `registros_medico` | `registros_medico_identificador_profesional_key` | UNIQUE |
| todas | `<modelo>_<campo>_no_vacio` en `paciente.numero_documento`, `paciente.nombres`, `receptor.razon_social`, `receptor.identificacion`, `colaborador.documento`, `colaborador.nombres`, `colaborador.rol`, `medico.especialidad`, `medico.identificador_profesional` | CHECK (≠ '') |

Los nombres `*_key` los asigna PostgreSQL a los campos con `unique=True`; si se renombra uno de esos campos, hay que actualizar `UNICOS`.

## Endpoints

Todos requieren `Authorization: Token <token>`. Sin token: **401**. Con token pero sin el rol: **403**.

| Método y ruta | Roles | Respuestas |
|---|---|---|
| `GET /api/pacientes/` | ADMIN, RECEPTION, DOCTOR, CASHIER | 200 (paginado) |
| `POST /api/pacientes/` | ADMIN, RECEPTION | 201 · 400 |
| `GET /api/pacientes/{id}/` | ADMIN, RECEPTION, DOCTOR, CASHIER | 200 · 404 |
| `PATCH /api/pacientes/{id}/` | ADMIN, RECEPTION | 200 · 400 · 404 |
| `GET /api/pacientes/{paciente_id}/receptores/` | ADMIN, RECEPTION, DOCTOR, CASHIER | 200 (paginado) · 404 |
| `POST /api/pacientes/{paciente_id}/receptores/` | ADMIN, RECEPTION | 201 · 400 · 404 |
| `PATCH /api/pacientes/{paciente_id}/receptores/{id}/` | ADMIN, RECEPTION | 200 · 400 · 404 (también si el receptor es de otro paciente) |
| `GET /api/colaboradores/` | ADMIN, RECEPTION | 200 (paginado; incluye médicos) |
| `POST /api/colaboradores/` | ADMIN | 201 · 400 |
| `GET /api/colaboradores/{id}/` | ADMIN, RECEPTION | 200 · 404 |
| `PATCH /api/colaboradores/{id}/` | ADMIN | 200 · 400 (también si es médico) · 404 |
| `POST /api/colaboradores/{id}/desactivar/` | ADMIN | 200 · 400 (si es médico) · 404 |
| `GET /api/medicos/` | ADMIN, RECEPTION | 200 (paginado) |
| `POST /api/medicos/` | ADMIN | 201 · 400 |
| `GET /api/medicos/{id}/` | ADMIN, RECEPTION | 200 · 404 (un médico inactivo sigue consultable) |
| `PATCH /api/medicos/{id}/` | ADMIN | 200 · 400 · 404 |
| `POST /api/medicos/{id}/desactivar/` | ADMIN | 200 · 404 |

CASHIER solo puede leer pacientes y receptores, para emitir comprobantes (RF17); no puede escribir en ellos ni ver colaboradores o médicos. Enviar `usuario_id` sin ser ADMIN devuelve **403**, aunque el rol pueda escribir en esa ruta.
Errores: validación como `{campo: [mensajes]}`; errores generales como `{"detail": "..."}`.

## Contrato para otros módulos

```python
from registros.models import Paciente, Receptor, Colaborador, Medico
from registros.services import medico_activo
from registros.validadores import cedula_valida
```

- **`medico_activo(medico_id)`** (para Agenda): devuelve el `Medico` si existe y está activo. Si no existe o está inactivo lanza `rest_framework.exceptions.ValidationError({'medico': ...})`, que DRF responde como 400. Bloquea la fila del médico (`select_for_update`): llamarla **dentro** de la transacción de la reserva para que nadie lo desactive mientras se guarda la cita.
- **`cedula_valida(numero) -> bool`** (para el 400 de RF11): función pura, sin base de datos ni Django. Nunca lanza excepciones: devuelve `False` para cualquier valor que no sea una cédula válida (incluido un valor que no sea texto).
- Una cita debe apuntar a `Medico` (no a `Colaborador`) para que nunca quede asignada a un colaborador no médico.

## Decisiones de diseño

- **`tipo_documento` sin RUC**: solo `CEDULA` y `PASAPORTE`. El RUC es de facturación y va en `Receptor.identificacion`; así una persona no queda registrada dos veces (cédula y cédula+001).
- **Cédula con módulo 10**: 10 dígitos, provincia 01–24 o 30 (ecuatorianos inscritos en el exterior, Resolución 140 de 2012 del Registro Civil), tercer dígito menor que 6 y dígito verificador. En un PATCH, `tipo_documento` y `numero_documento` se envían juntos. Pasaporte: solo no vacío y máximo 20 caracteres.
- **`usuario_id` solo ADMIN**: opcional; `null` desvincula. Id inexistente → 400; usuario ya vinculado → 400 con la clave `usuario_id`.
- **Desactivar por `POST .../desactivar/`**: no hay borrado físico (RF06). Se audita como `COLABORADOR_DESACTIVADO` o `MEDICO_DESACTIVADO` para poder filtrarlo en la bitácora (RF24).
- **Médicos solo por sus rutas**: `/api/colaboradores/{id}/` rechaza editar o desactivar un médico (400), para que siempre se audite como `MEDICO_*` y pase por sus validaciones.
- **`rol` por defecto `'Médico'`** al crear un médico, si no se envía.
- **Entrada restringida**: los serializers de entrada nunca aceptan `id`; `activo` no se acepta (para eso existe desactivar) y `paciente` en un receptor viene de la URL.
- **Auditoría** (`core.repositories.audit`, dentro de la transacción): `*_CREADO` guarda `{'campos': [...]}` sin valores, para no duplicar datos personales; `*_ACTUALIZADO` y `*_DESACTIVADO` guardan `{'cambios': {campo: {'anterior', 'nuevo'}}}`. Si no hay cambios reales, no se escribe ni se audita.
- **Diferencias con la SDD**: el ERD llama `id_profesional` al campo que aquí es `identificador_profesional`; se usa snake_case del ERD en lugar del camelCase de la Figura 3.

## Pruebas

Desde `backend/`:

```powershell
.venv/Scripts/python.exe manage.py test registros
```

```powershell
.venv/Scripts/python.exe manage.py test
```

Resultado: **33 pruebas de registros** (10 de pacientes y 3 de `cedula_valida` para RF04, 6 de RF05, 7 de RF06, 6 de permisos y 1 de integridad) y **47 en total** con las 14 de `core`, todas correctas.
Solo datos ficticios: `0102030400` es una cédula válida (conserva el cero inicial) y `0102030405` es un ejemplo inválido por dígito verificador. `3000000004` es una cédula válida con prefijo 30 (exterior); `2500000001` y `2900000007` se rechazan solo por provincia inexistente.

## Evidencia

Los criterios entre comillas están copiados de la SRS (T02.01). Las filas marcadas como *decisión del módulo* no son criterios de la SRS.
Salida completa: [pruebas-registros-postgresql.txt](../docs/pruebas-registros-postgresql.txt). Es la ejecución local de `manage.py test --verbosity 2` sobre PostgreSQL (base temporal `test_consultorio`) con el código del commit `7b4c491`: `Ran 47 tests` y `OK`, con 33 pruebas de registros y 14 de core.
GitHub Actions (`.github/workflows/ci.yml`) está configurado para ejecutar las mismas pruebas con PostgreSQL 17 en cada push y pull request. Esta tabla no se basa en ningún resultado de CI.

| Requisito | Criterio de aceptación | Prueba(s) | Resultado |
|---|---|---|---|
| RF04 | «Rechaza un documento duplicado del mismo tipo» | `PacienteTests.test_documento_duplicado_mismo_tipo` | OK |
| RF04 | «y fechas de nacimiento futuras» | `PacienteTests.test_fecha_nacimiento_futura` | OK |
| RF04 | «Permite corregir datos con auditoría» | `PacienteTests.test_correccion_auditada`, `PacienteTests.test_patch_sin_cambios_no_audita` | OK |
| RF04 | «La cédula se guarda como texto para preservar ceros iniciales» (SRS 8.1) | `PacienteTests.test_crear_conserva_ceros` | OK |
| RF04 | Cédula válida, provincia 01–24 o 30 (exterior), módulo 10 (*decisión del módulo*) | `PacienteTests.test_cedula_invalida`, `PacienteTests.test_cedula_prefijo_30_exterior`, `CedulaValidaTests.test_provincias_validas`, `CedulaValidaTests.test_provincias_inexistentes`, `CedulaValidaTests.test_digito_verificador_incorrecto` | OK |
| RF04 | Campos obligatorios y PATCH coherente (*decisión del módulo*) | `PacienteTests.test_nombres_vacios`, `PacienteTests.test_patch_tipo_y_numero_juntos`, `PacienteTests.test_paciente_inexistente_404` | OK |
| RF05 | «Permite asociar un tercero al paciente sin sustituir la identidad clínica del paciente» | `ReceptorTests.test_crear_no_modifica_paciente`, `ReceptorTests.test_paciente_en_cuerpo_se_ignora`, `ReceptorTests.test_receptor_de_otro_paciente`, `ReceptorTests.test_paciente_inexistente` | OK |
| RF05 | Receptor único por paciente (S4) y corrección auditada (*decisión del módulo*) | `ReceptorTests.test_receptor_duplicado_mismo_paciente`, `ReceptorTests.test_corregir_receptor` | OK |
| RF06 | «Un médico inactivo no recibe nuevas citas» | `ColaboradorMedicoTests.test_medico_activo_contrato` (contrato `medico_activo` para Agenda), `ColaboradorMedicoTests.test_desactivar_medico` | OK |
| RF06 | «Su historial de atención permanece consultable» (aquí: el médico desactivado sigue consultable; el historial de atención es de Clínica) | `ColaboradorMedicoTests.test_desactivar_medico` | OK |
| RF06 | Registro de colaborador y médico, documento e identificador profesional únicos, sin borrado físico | `ColaboradorMedicoTests.test_medico_sin_rol`, `ColaboradorMedicoTests.test_duplicados`, `ColaboradorMedicoTests.test_desactivar_colaborador`, `ColaboradorMedicoTests.test_medico_por_ruta_de_colaboradores`, `ColaboradorMedicoTests.test_activo_e_id_se_ignoran` | OK |
| RNF01 | «Toda petición a datos protegidos verifica sesión y perfil en servidor» (solo en las rutas de este módulo; RF11 y el acceso clínico se prueban en otros módulos) | `PermisoTests.test_sin_token_401`, `PermisoTests.test_caja_solo_lee_pacientes_y_receptores`, `PermisoTests.test_doctor_lee_pacientes`, `PermisoTests.test_recepcion_no_crea_medicos`, `PermisoTests.test_usuario_id_solo_admin`, `PermisoTests.test_usuario_ya_vinculado` | OK |
| RNF07 | «Una falla inducida antes del cierre de transacción no deja citas duplicadas ni asientos parciales». La SRS lo exige para reservas y movimientos contables; aquí se aplica el mismo principio: si la auditoría falla, no se guarda el paciente | `IntegridadTests.test_rollback_si_falla_auditoria` | OK |

## Pendientes para el grupo

- **Prefijo de rutas**: el módulo usa `/api/` como `core`; la SRS propone `/api/v1/`. Falta acordarlo para todos los módulos.
- **`LANGUAGE_CODE`**: `config/settings.py` no lo define, así que los mensajes propios de DRF (por ejemplo "This field may not be blank.") salen en inglés. Agregar `LANGUAGE_CODE='es'` es un cambio de `settings.py` que debe decidir el grupo.
- **Finales de línea**: varios archivos ya subidos (core, config, docs, README, `.github`, scripts) están guardados con CRLF en el repositorio, pero `.gitattributes` exige LF en `.py`, `.md` y `.yml`. Al clonar en Windows, git muestra unos 25 archivos como modificados sin haberlos tocado. Se resolvió solo en una copia local con `.git/info/attributes` (`* -text`). La solución definitiva es que **una sola persona** ejecute `git add --renormalize .` y suba ese commit antes de unir los módulos.
- **`docs/openapi.yaml` es generado**: cada módulo lo regenera, así que habrá conflictos al unir ramas. Quien haga el último merge debe regenerarlo una vez más con `manage.py spectacular --file docs/openapi.yaml --validate --fail-on-warn`.
- **Issue #10** (verificación integrada): pendiente.

## Uso de IA

Herramientas utilizadas:

- Claude (chat): orientación, preparación del archivo de contexto del módulo y auditoría final.
- Claude Code (app de escritorio, modelo Claude Opus 5.5): generación del código en cinco etapas (modelos, servicios, API, pruebas y documentación), en modo plan y manual, sin `git push` y con confirmación de cada commit.

Correcciones hechas tras revisar lo generado:

- `tipo_documento` sin RUC; CHECK de campos obligatorios no vacíos; receptor único por paciente.
- Desactivación auditada como `*_DESACTIVADO` (RF24); los médicos solo se editan por su propia ruta.
- `cedula_valida` como función reutilizable; `usuario_id` solo para ADMIN y clave de error `usuario_id`.
- Lectura de pacientes y receptores para CASHIER (RF17), que corrige una regla propuesta por la IA sin contrastarla con la SRS.
- Migración con finales de línea LF.
- Cédulas con prefijo 30, tras la revisión del grupo, con pruebas de rechazo por provincia que tienen el dígito verificador correcto.

Prompts, respuestas y revisión crítica completas en mi informe individual.
