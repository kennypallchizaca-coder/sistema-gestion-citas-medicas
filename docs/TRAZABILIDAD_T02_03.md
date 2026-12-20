# Trazabilidad de requisitos y diseño | T02.03

Revisión de cierre del PR #14. La auditoría inicial se conserva en el historial (`aa9b7fe0` y `2bfbe839`). Fuentes: entregas del Grupo 01 en el AVAC, [SRS T02.01](https://avac.ups.edu.ec/grado69/mod/assign/view.php?id=26207), secciones 3.3–8.1; [SDD T02.02](https://avac.ups.edu.ec/grado69/mod/assign/view.php?id=26208), secciones 5 y 6; e [instructivo T02.03](https://avac.ups.edu.ec/grado69/mod/assign/view.php?id=26209). Las fuentes requieren acceso institucional; no se reproducen sus archivos en el repositorio público.

## Cómo leer esta revisión

**Evidencia:** implementación con prueba, inspección o protocolo citado. **Parcial:** diferencia de diseño o ámbito verificado más estrecho que el requisito. **Sin medir:** falta el entorno, el periodo o la participación requeridos. La validación de integración está en [GitHub Actions](https://github.com/kennypallchizaca-coder/sistema-gestion-citas-medicas/actions); una suite verde no sustituye las pruebas operativas.

## Requisitos funcionales

| ID | Estado | Evidencia o diferencia observada |
| --- | --- | --- |
| RF01 | Evidencia en SRS; diferencia con SDD | Alta, edición, inactivación y permisos por perfil, incluido Contabilidad. La SDD representa múltiples roles; la implementación asigna un perfil operativo por cuenta. |
| RF02 | Evidencia | Códigos únicos, reglas separadas para ingreso/egreso, cuentas activas y compatibles. No se desactiva una cuenta de regla activa ni se reclasifican cuentas con asientos registrados. |
| RF03 | Evidencia | Duración para reservas nuevas, horario general aplicado en la zona configurada y moneda única de Caja. La moneda se define antes de la primera operación; no se reinterpretan importes ni fechas históricas. |
| RF04 | Evidencia | Paciente con documento compuesto único, fecha validada y modificación auditada. |
| RF05 | Evidencia | Receptor con identificación, dirección y contacto, asociado sin sustituir al paciente. La implementación coincide con los supuestos S3/S4 de la SDD. |
| RF06 | Evidencia | Datos de colaboradores y médicos, inactivación sin borrar el registro e impedimento de nuevas reservas; las citas previas permanecen. |
| RF07 | Evidencia | Intervalos y bloqueos por médico; cuando afecta citas pendientes, exige resolverlas. |
| RF08 | Evidencia | Reserva con validación de disponibilidad y protección PostgreSQL ante cruces simultáneos. |
| RF09 | Evidencia | Reprograma sin perder la reserva original si el destino falla. Una cita con consulta iniciada conserva el médico vinculado. |
| RF10 | Evidencia | Cancelación de pendientes, motivo y auditoría; libera horario y conserva historial. |
| RF11 | Evidencia | Ruta por cédula con 401/403, lista vacía y sin notas clínicas. |
| RF12 | Evidencia | Cierre transaccional exige motivo, diagnóstico, antecedentes, hallazgos y plan y marca la cita verificada como atendida. El histórico no conciliable se conserva, sin habilitar su cierre. |
| RF13 | Evidencia | Las nuevas prescripciones exigen medicamento, dosis, frecuencia, duración y vía de administración. La migración no inventa la vía en recetas anteriores. |
| RF14 | Evidencia | Describe orden y consulta vinculada; genera una versión HTML imprimible. |
| RF15 | Evidencia | Certificado identificable, validación de fechas de reposo y anulación conservada con motivo. |
| RF16 | Evidencia | Enmiendas aditivas con autor, fecha y motivo; no se sobrescribe la consulta. |
| RF17 | Evidencia | Cantidad positiva y precio unitario calculan valor y total. La migración conserva valores anteriores como una unidad al valor original. |
| RF18 | Evidencia | Confirmación idempotente de ingresos y egresos; se verifica concurrencia del mismo egreso. |
| RF19 | Evidencia | Cada confirmación registra movimiento y asiento cuadrado en una transacción; reglas distintas por tipo y verificación de rollback. |
| RF20 | Evidencia | Reverso de ingresos y egresos mediante asiento inverso, sin borrar ni duplicar el original. |
| RF21 | Evidencia | Libro diario por rango, cuentas y asiento original; Contabilidad consulta sin permisos para confirmar o reversar. |
| RF22 | Evidencia | Línea de tiempo del paciente con consultas, enmiendas, prescripciones, órdenes y certificados. El médico ve sus atenciones verificadas; el administrador tiene acceso auditado. |
| RF23 | Evidencia | Listado y PDF comparten filtros y filas de comprobantes. Total neto excluye borradores/anulados. Se verifica acceso de Contabilidad. |
| RF24 | Evidencia | Bitácora consultable por el administrador, con cambios de dominio, consultas de historial clínico y exportación PDF sin almacenar datos sensibles del reporte. |

## Requisitos no funcionales

| ID | Estado | Evidencia o trabajo necesario |
| --- | --- | --- |
| RNF01 | Evidencia en pruebas de API | Autenticación 401/403, roles, revocación al desactivar o cambiar contraseña y aislamiento de datos clínicos. |
| RNF02 | Parcial | Contraseñas de Django, HTTPS obligatorio y secretos propios en modo producción. PostgreSQL remoto exige certificado verificable. Falta validar la instancia remota real. |
| RNF03 | Cumple en laboratorio | [Medición de cierre](evidencias/rnf03-cierre.json): 20 usuarios, 10 000 citas y 10 minutos; 99,342 % de respuestas en ≤ 2 s, sin errores. RF11: 99,177 %. Véase [guía de carga](../scripts/RNF03.md). |
| RNF04 | Demostrado en laboratorio | Se cifró/restauró una base ficticia en PostgreSQL 17; se rechazaron una clave errónea y un destino no vacío. Frecuencia diaria y pérdida real ≤ 24 h requieren operación. |
| RNF05 | Sin medir | El 99 % mensual requiere un periodo real de observación de un servicio desplegado en horario. El protocolo está documentado. |
| RNF06 | Sin medir | El objetivo de al menos 4 de 5 personas en ≤ 3 min requiere personal de Recepción tras inducción de 15 min. El guion y la hoja de registro están documentados. |
| RNF07 | Evidencia | Pruebas de solapamiento de Agenda, contabilización concurrente e idempotente y rollback de egresos en PostgreSQL. |
| RNF08 | Validación en laboratorio | [Prueba de Swagger en Google Chrome for Testing y Firefox](evidencias/rnf08.json) a 1440 × 900, diez operaciones HTTP en cada navegador con datos ficticios. No equivale a comprobar una interfaz de pacientes, que no pertenece a este backend. |

## Diseño y colaboración

- **DA1:** se conserva el monolito Django/PostgreSQL y las capas de dominio. Los serializadores validan las entradas; las vistas exponen la API.
- **DA2:** Agenda usa restricciones de exclusión y pruebas de concurrencia.
- **DA3:** confirmación y reverso de ingresos y egresos en transacciones.
- **DA4:** roles comprobados en el servidor y auditoría del acceso a historial y exportación.
- Evidencia por integrante: Alex (issues #1, #2, #11); Miguel (issues #3, #10; PR #15); José (issues #4 y #5; rama `feature/agenda-jose`); Geovanni (issues #6 y #7; PR #16); Daniel (issues #8 y #9; PR #13). Los issues documentan responsables y los commits conservan su autoría; la revisión no modificó asignaciones ni envió notificaciones.
- El análisis crítico debe incluirse en el informe individual. Conservar los prompts y respuestas reales y actualizar la evidencia del código integrado.

## Evidencia para presentar

- [Resultados de verificación](evidencias/VERIFICACION_CIERRE.md) y [guía de presentación](GUIA_DE_PRESENTACION.md): pasos de demostración y commits por integrante.
- [Operación y aceptación](OPERACION_Y_ACEPTACION.md): TLS, recuperación, disponibilidad y prueba con Recepción.
- Las pruebas o mediciones no realizadas se mantienen como tales. El proyecto corresponde al backend T02.03; no implica validación institucional o producción.
