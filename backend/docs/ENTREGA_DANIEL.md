# Entrega individual de Daniel Guanga

Grupo 01 · Ingeniería de Software · T02.03

Correo institucional dguangag@est.ups.edu.ec

Repositorio https://github.com/kennypallchizaca-coder/sistema-gestion-citas-medicas

Rama de trabajo feature/caja

Integrantes según el plan recibido: Alex Guaman, Miguel Vanegas, José Vanegas, Geovanni Zuñiga y Daniel Guanga.

## Implementación entregada

G01-08 (RF02, RF17–RF19, RNF07): plan de cuentas, reglas contables, comprobantes, movimientos de caja y asientos. El comprobante de ejemplo USD 20 + 15 suma 35.

G01-09 (RF20, RF21, RF23): reverso único, libro diario, resumen y exportación PDF.

El código está en backend/caja e incluye migración, datos ficticios mediante seed_caja, pruebas y documentación de endpoints. Se ejecutaron 75 pruebas del proyecto contra PostgreSQL 17, 32 de ellas del módulo caja. El registro completo está en backend/docs/pruebas-caja-postgresql.txt.

## Conclusiones de 200 palabras

El módulo de caja del Grupo 01 permite administrar un plan de cuentas, definir reglas contables y registrar los cobros del consultorio. Se construyó sobre la infraestructura, la seguridad y el módulo de registros, respetando la separación entre controladores, servicios y repositorios para mantener un proyecto coherente, ordenado y fácil de revisar.

El comprobante se crea como borrador y solo produce efectos al confirmarse. En una misma transacción se generan el movimiento de caja y un asiento cuadrado a dos decimales. La clave de idempotencia, el bloqueo de filas y las restricciones de PostgreSQL evitan cobros o movimientos duplicados, incluso ante solicitudes simultáneas. Sin una regla válida no quedan registros parciales.

El reverso conserva el comprobante original y lo compensa con un asiento inverso. El libro diario, el resumen y la exportación PDF respetan los filtros solicitados y distinguen los importes anulados del total neto.

Las pruebas automatizadas verifican permisos, validaciones, integridad, concurrencia y reportes, y los servicios quedan descritos en OpenAPI para probarlos desde Swagger. Quedan pendientes contrastar los supuestos con la SRS y la SDD originales, integrar agenda y clínica, y medir los requisitos de rendimiento. El desarrollo contó con asistencia de inteligencia artificial, declarada en el anexo.

## Anexo de uso de IA

Herramienta utilizada: Claude Code (Anthropic), modelo Claude Sonnet 5.5. Fecha: 19 de diciembre de 2026.

Parte de la tarea: G01-08 y G01-09; backend/caja, configuración, OpenAPI e informe.

Prompts (reformulados):

- Revisa el proyecto de gestión de citas médicas, compréndelo y desarrolla la parte asignada a Daniel Guanga: caja, contabilidad y reportes.
- Desarrollemos parte por parte la parte de Daniel Guanga para comprenderla.
- ¿Cómo sería el código de la validación de la regla contable?

Trabajo conjunto entre el estudiante y el asistente. La inteligencia artificial generó el código base, las pruebas, la documentación y el borrador de este informe. Después el estudiante recorrió el módulo parte por parte con su guía: incorporó la validación de la cuenta de ingreso y su prueba con el código propuesto por la IA, probó en Swagger el cobro, el reverso, el resumen y el PDF, y detectó un fallo en la descarga del PDF, que la IA corrigió.

Análisis crítico: Se respetó la separación por capas. Las entradas se validan en serializers y las reglas en servicios, respaldadas por restricciones de PostgreSQL. Se añadió la exigencia de una cuenta de ingreso en el haber, con su prueba. Al probar desde Swagger, la descarga del PDF respondía 406; se corrigió y se cubrió con otra prueba. El receptor obligatorio, el reverso total y las formas de pago son supuestos que deben contrastarse con la SRS y la SDD.

## Alcance documental

Este informe usa un formato propio porque la plantilla oficial no estaba en el repositorio. Tampoco estaban la SRS T02.01 y la SDD T02.02. No se afirma cumplimiento completo de esos documentos, integración de agenda y clínica, revisión humana cruzada, pruebas de carga, acceso docente ni envío a AVAC.

## Evidencia de las pruebas

Capturas tomadas por el estudiante al probar el módulo en su equipo y revisar el resultado en GitHub. Se ocultaron la cédula y la fecha de nacimiento.

![Validación de la cuenta de ingreso incorporada en services.py (código propuesto por la IA).](../../docs/evidencias_caja/01_validacion_cuenta_ingreso.png)

Validación de la cuenta de ingreso incorporada en services.py (código propuesto por la IA).

![Prueba de esa validación incorporada en tests.py (código propuesto por la IA).](../../docs/evidencias_caja/02_prueba_cuenta_ingreso.png)

Prueba de esa validación incorporada en tests.py (código propuesto por la IA).

![Registro del paciente de la prueba: 201.](../../docs/evidencias_caja/03_paciente_201.png)

Registro del paciente de la prueba: 201.

![Registro del receptor: 201.](../../docs/evidencias_caja/04_receptor_201.png)

Registro del receptor: 201.

![Comprobante en borrador, total 20 + 15 = 35: 201.](../../docs/evidencias_caja/05_comprobante_borrador_201.png)

Comprobante en borrador, total 20 + 15 = 35: 201.

![Reenvío con la misma clave de idempotencia: 200 y el mismo comprobante.](../../docs/evidencias_caja/06_reenvio_200.png)

Reenvío con la misma clave de idempotencia: 200 y el mismo comprobante.

![Confirmación del comprobante.](../../docs/evidencias_caja/07_confirmado_200.png)

Confirmación del comprobante.

![Libro diario con debe y haber de 35.00.](../../docs/evidencias_caja/08_libro_diario_35.png)

Libro diario con debe y haber de 35.00.

![Reverso: el comprobante queda anulado.](../../docs/evidencias_caja/09_reverso_anulado.png)

Reverso: el comprobante queda anulado.

![Libro diario con el asiento original y el inverso: 70.00.](../../docs/evidencias_caja/10_libro_diario_70.png)

Libro diario con el asiento original y el inverso: 70.00.

![Segundo reverso rechazado: 409.](../../docs/evidencias_caja/11_segundo_reverso_409.png)

Segundo reverso rechazado: 409.

![Fallo detectado al descargar el PDF, antes de la corrección: 406.](../../docs/evidencias_caja/12_pdf_error_406.png)

Fallo detectado al descargar el PDF, antes de la corrección: 406.

![Resumen: ingresos 60.50, reversos 35.00 y neto 25.50.](../../docs/evidencias_caja/13_resumen_neto.png)

Resumen: ingresos 60.50, reversos 35.00 y neto 25.50.

![PDF de comprobantes descargado después de la corrección.](../../docs/evidencias_caja/14_pdf_comprobantes.png)

PDF de comprobantes descargado después de la corrección.

![Pruebas automáticas y validación de OpenAPI correctas en GitHub Actions.](../../docs/evidencias_caja/15_github_actions.png)

Pruebas automáticas y validación de OpenAPI correctas en GitHub Actions.
