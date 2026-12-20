# Verificación de la integración

La rama de integración reúne los cambios de Registros, Agenda, Clínica y Caja sin reescribir los commits de los módulos. La [matriz de trazabilidad](../../docs/TRAZABILIDAD_T02_03.md) contrasta el código y las pruebas con la SRS, la SDD y la rúbrica. El alcance de cada fila aquí es orientativo y no implica cobertura total.

| Referencia | Evidencia en el repositorio |
| --- | --- |
| RF01, RF03, RF24 | `core`: autenticación, perfiles, parámetros y bitácora. |
| RF04–RF06 | `registros`: pacientes, receptores, colaboradores y médicos. |
| RF07–RF11 | `agenda`: disponibilidad, reservas, reprogramación, cancelación y consulta. |
| RF12–RF16, RF22 | `clinica`: atención, enmiendas, historia, prescripciones, órdenes y certificados. Las pruebas de integración crean citas en la tabla de Agenda, verifican su cambio a ATENDIDA y comprueban el rollback si la cita fue cancelada. |
| RF02, RF17–RF21, RF23 | `caja`: cuentas, reglas, comprobantes, movimientos, asientos, reversos y reportes. |
| Contrato OpenAPI | Esquema generado con los módulos habilitados y validado por GitHub Actions. |

## Pendientes de confirmación

- La comparación con la SRS y la SDD ya está documentada. Queda cerrar las brechas de implementación, entre ellas egresos, campos de consulta, detalle de comprobantes y auditoría, y verificar sus casos de aceptación.
- Hay pruebas de permisos, restricciones de base de datos y transacciones. No constituyen evidencia de pruebas de carga, restauración, disponibilidad, usabilidad ni compatibilidad.
- `seed_clinica_demo` pertenece a la demostración aislada del módulo: sus identificadores ficticios no crean citas reales. Para demostrar el flujo integrado, registra al paciente y crea la cita en Agenda antes de abrir la consulta.
- El repositorio no acredita el acceso del docente ni el envío del PDF individual en AVAC.
