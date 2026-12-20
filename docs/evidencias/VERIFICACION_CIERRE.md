# Evidencia de cierre · T02.03

La revisión funcional usó PostgreSQL 17 en una base vacía, con datos ficticios. El árbol probado localmente corresponde al [commit de código en GitHub](https://github.com/kennypallchizaca-coder/sistema-gestion-citas-medicas/commit/0c2bb2b446bf6e322a90725882cef6906180da42).

| Comprobación | Resultado observado |
| --- | --- |
| Migraciones | Instalación nueva completada; sin cambios de modelo pendientes. Caja y Clínica también verificaron migración desde registros ficticios previos. |
| Pruebas del backend | 208 aprobadas en PostgreSQL 17 local; [ejecución CI](https://github.com/kennypallchizaca-coder/sistema-gestion-citas-medicas/actions/runs/50563276722). |
| Contrato OpenAPI | 54 rutas, 72 operaciones; validación sin advertencias y archivo versionado idéntico al generado. |
| Carga de Agenda | [20 usuarios durante 600 s](rnf03-cierre.json), 10 000 citas iniciales, 12 000 solicitudes sin errores, 99,342 % en ≤ 2 s (p95: 1,124 s). También se conserva [la medición inicial](rnf03-base.json). |
| Navegadores | [10 operaciones correctas por navegador](rnf08.json) en Google Chrome for Testing y Firefox, a 1440 × 900. |
| HTTPS de laboratorio | HTTP 301, certificado local verificado, Swagger 200 sobre TLS y cabecera HSTS. |
| Respaldo de laboratorio | Datos ficticios restaurados; clave incorrecta y destino no vacío rechazados. |

La prueba local no acredita por sí sola una operación mensual al 99 %, un despliegue remoto ni el ejercicio con cinco personas del perfil Recepción. Los procedimientos están en [Operación y aceptación](../OPERACION_Y_ACEPTACION.md).
