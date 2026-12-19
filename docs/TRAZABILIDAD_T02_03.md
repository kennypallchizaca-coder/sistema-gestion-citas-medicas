# Trazabilidad de requisitos y diseño | T02.03

Base auditada: `aa9b7fe0` del PR #14. Fuentes: entregas del Grupo 01 en el AVAC, [SRS T02.01](https://avac.ups.edu.ec/grado69/mod/assign/view.php?id=26207), secciones 3.3–8.1; [SDD T02.02](https://avac.ups.edu.ec/grado69/mod/assign/view.php?id=26208), secciones 5 y 6; e [instructivo T02.03](https://avac.ups.edu.ec/grado69/mod/assign/view.php?id=26209). Las fuentes requieren acceso institucional; no se reproducen sus archivos en el repositorio público.

## Cómo leer esta revisión

**Evidencia:** se encontró implementación y prueba o inspección concordante con el criterio indicado. **Parcial:** hay una brecha funcional o de diseño. **Sin medir:** no existe evidencia del umbral de aceptación. El [CI de la base auditada](https://github.com/kennypallchizaca-coder/sistema-gestion-citas-medicas/actions/runs/50555354886) pasó 175 pruebas en PostgreSQL 17, migraciones y OpenAPI. Esto no equivale a aprobar todos los requisitos.

## Requisitos funcionales

| ID | Estado | Evidencia o diferencia observada |
| --- | --- | --- |
| RF01 | Evidencia en SRS; diferencia con SDD | Alta, desactivación y roles; aislamiento de Clínica. El modelo asigna un perfil por cuenta, mientras el ERD de la SDD representa varios. |
| RF02 | Parcial | Código de cuenta único y regla válida al confirmar; `guardar_cuenta` no impide desactivar una cuenta que forma parte de una regla activa. |
| RF03 | Parcial | La duración es configurable y no cambia citas anteriores. Horario general, moneda y zona horaria no son parámetros administrables equivalentes a los del documento. |
| RF04 | Evidencia | Paciente con documento compuesto único, fecha validada y modificación auditada. |
| RF05 | Evidencia | Receptor con identificación, dirección y contacto, asociado sin sustituir al paciente. La implementación coincide con los supuestos S3/S4 de la SDD. |
| RF06 | Evidencia | Datos de colaboradores y médicos, inactivación sin borrar el registro e impedimento de nuevas reservas; las citas previas permanecen. |
| RF07 | Evidencia | Intervalos y bloqueos por médico; cuando afecta citas pendientes, exige resolverlas. |
| RF08 | Evidencia | Reserva con validación de disponibilidad y protección PostgreSQL ante cruces simultáneos. |
| RF09 | Evidencia | Reprograma sin perder la reserva original si el destino falla; auditoría de cambios. |
| RF10 | Evidencia | Cancelación de pendientes, motivo y auditoría; libera horario y conserva historial. |
| RF11 | Evidencia | Ruta por cédula con 401/403, lista vacía y sin notas clínicas. |
| RF12 | Parcial | Cierra la consulta y marca la cita real como atendida. El cierre no exige antecedentes, hallazgos ni plan como campos separados; el enlace clínico usa IDs sin las claves foráneas del diseño. |
| RF13 | Parcial | Exige medicamento, dosis, frecuencia y duración; no hay campo obligatorio para la vía de administración. |
| RF14 | Evidencia | Describe orden y consulta vinculada; genera una versión HTML imprimible. |
| RF15 | Evidencia | Certificado identificable, validación de fechas de reposo y anulación conservada con motivo. |
| RF16 | Evidencia | Enmiendas aditivas con autor, fecha y motivo; no se sobrescribe la consulta. |
| RF17 | Parcial | Emisión con receptor y cálculo del total; el detalle guarda importe por concepto, no cantidad y precio unitario separados. |
| RF18 | Parcial | La confirmación del ingreso es idempotente; no existe un flujo de egresos. |
| RF19 | Parcial | El ingreso crea su asiento en una transacción con reglas activas; falta contabilizar egresos. |
| RF20 | Parcial | Reverso de ingresos probado, sin borrar el original ni duplicar el reverso; no cubre egresos. |
| RF21 | Parcial | El libro diario incluye rango, cuentas, debe, haber y reversos. No existe el perfil de Contabilidad previsto; el acceso actual es ADMIN/CASHIER. |
| RF22 | Parcial | La vista por paciente devuelve consultas y enmiendas. No reúne prescripciones, órdenes y certificados en el mismo historial cronológico. |
| RF23 | Parcial | Filtros y PDF con total neto; falta demostrar paridad exacta entre registros visibles y exportados para cada estado, y confirmar el perfil de Contabilidad. |
| RF24 | Parcial | Bitácora consultable por el administrador y eventos de cambios. Los accesos al historial clínico y la exportación PDF no generan el evento exigido. |

## Requisitos no funcionales

| ID | Estado | Evidencia o trabajo necesario |
| --- | --- | --- |
| RNF01 | Evidencia parcial | Casos 401/403 de consulta por cédula y denegación de Clínica a Recepción/Caja. No es una auditoría de todas las rutas. |
| RNF02 | Parcial | Gestión de contraseñas mediante Django; falta evidencia de HTTPS y configuración de un entorno remoto. |
| RNF03 | Sin medir | Ejecutar la prueba de carga de Agenda y RF11 con datos ficticios y verificar el percentil de respuesta exigido. |
| RNF04 | Sin medir | Ejecutar respaldo cifrado y restauración cronometrada; registrar pérdida máxima de datos observada. |
| RNF05 | Sin medir | Registrar disponibilidad e interrupciones durante un mes dentro del horario definido. |
| RNF06 | Sin medir | Ejecutar y registrar la prueba de usabilidad con cinco personas de Recepción. |
| RNF07 | Evidencia en los flujos existentes | PostgreSQL, pruebas de solapamiento, concurrencia y rollback de caja; no comprende egresos ausentes. |
| RNF08 | Sin medir | Verificar los flujos de registro, agenda y reportes en Chrome y Firefox con el viewport requerido. |

## Diseño y colaboración

- **DA1:** se conserva el monolito Django/PostgreSQL y las capas de dominio. Los serializadores validan las entradas; las vistas exponen la API.
- **DA2:** Agenda usa restricciones de exclusión y pruebas de concurrencia.
- **DA3:** confirmación de ingresos y reverso en transacciones; pendiente el flujo de egresos.
- **DA4:** roles comprobados en el servidor; quedan eventos de auditoría y papeles por contrastar.
- Evidencia por integrante: Alex (issues #1, #2, #11); Miguel (issues #3, #10; PR #15); José (issues #4 y #5; rama `feature/agenda-jose`); Geovanni (issues #6 y #7; PR #16); Daniel (issues #8 y #9; PR #13). Los issues documentan responsables y los commits conservan su autoría; la revisión no modificó asignaciones ni envió notificaciones.
- El análisis crítico debe incluirse en el informe individual. Conservar los prompts y respuestas reales y actualizar la evidencia del código integrado.

## Criterios para cerrar

1. Completar las brechas de Caja, Clínica, parámetros y auditoría, y repetir pruebas de aceptación ligadas a cada RF afectado.
2. Validar las diferencias de diseño y registrar las pruebas no funcionales requeridas. No marcar como medido un umbral que solo está descrito.
3. Verificar trazabilidad, acceso del docente e informe individual en versión final antes de entregar.
