# Cierre técnico · T02.03

**Objetivo:** cerrar las brechas del análisis T02.03 sin modificar los commits originales de los integrantes.
**Base:** [matriz auditada](TRAZABILIDAD_T02_03.md) y fuentes institucionales enlazadas allí.
**Estrategia:** mantener Django REST Framework y PostgreSQL, agregar migraciones hacia adelante, conservar compatibilidad de lectura y ejecutar pruebas sobre datos ficticios. Integrar mediante un merge commit, sin squash, una vez lista la rama.

## Verificación
- Núcleo (RF01, RF03): comprobar cambios de parámetros y permisos, incluidos usuarios de Contabilidad.
- Clínica (RF12, RF13, RF22 y RF24): probar cierre, prescripción, historial y auditoría autorizada.
- Caja (RF02, RF17–RF21, RF23 y RF24): probar cuentas activas, detalle de comprobante, egresos, asientos, reversos, reportes abiertos/exportados y permisos.
- Integración: comprobar instalación limpia, migraciones, pruebas PostgreSQL y generación OpenAPI sin advertencias.
- Separar la evidencia reproducible de las pruebas de operación real: observación mensual, personas usuarias y despliegue institucional no se dan por realizados.
