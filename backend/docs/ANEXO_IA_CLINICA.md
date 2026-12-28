# Anexo de uso de IA — módulo de clínica (G01-06 y G01-07)

Herramienta: agente de codificación OpenCode (subagente `dev` sobre el modelo
DeepSeek V4.1 Flash 1214, proveedor `opencode-go`), trabajando en la rama
`feature/clinica` del repositorio.

El módulo se planificó y ejecutó con asistencia de IA, con revisión mediante
pruebas automatizadas contra PostgreSQL y validación de migraciones y OpenAPI.

## Prompts ejecutados (resumidos)

1. **Planificación de tareas y decisiones** (sesión previa; resultado reflejado en
   `docs/tasks/clinica.md` y `docs/tasks/clinica/01-...` a `07-...`): definir el
   alcance de los issues #6 y #7 en `backend/clinica`, la separación en tareas
   CLIN-01 a CLIN-07, los criterios de aceptación y las decisiones D1–D8
   (acoplamiento con Registros/Agenda, permisos por rol, reglas de consulta y
   documentos, impresión, datos sintéticos, requisitos ausentes y alcance de la
   entrega). Se aprobó la opción A de D1–D8.
2. **Ejecución por tareas** (sesiones sucesivas al subagente `dev`): implementar
   CLIN-01 (base de la app, modelos y migraciones), CLIN-02 (consulta y cierre),
   CLIN-03 (enmiendas e historia), CLIN-04 (prescripciones), CLIN-05 (órdenes e
   impresión) y CLIN-06 (certificados), cada una con sus pruebas y OpenAPI
   regenerado, ejecutando la suite contra PostgreSQL en el puerto 5433.
3. **Cierre CLIN-07** (esta ejecución): crear `seed_clinica_demo` idempotente con
   contraseña desde `DEMO_CLINICA_PASSWORD` y una prueba de idempotencia; generar
   `backend/docs/VERIFICACION_CLINICA.md`, `backend/docs/pruebas-postgresql-clinica.txt`
   y este anexo con las salidas reales; regenerar/validar OpenAPI y confirmar la
   suite en verde (60 pruebas, `makemigrations --check` y
   `spectacular --validate --fail-on-warn`).

## Archivos producidos con asistencia de IA

- `backend/clinica/__init__.py`, `models.py`, `repositories.py`, `services.py`,
  `serializers.py`, `views.py`, `urls.py`, `tests.py`, `integrations.py`,
  `migrations/`, `templates/clinica/medical_order_print.html` y
  `management/commands/seed_clinica_demo.py`.
- Registro de la app en `backend/config/settings.py` y `backend/config/urls.py`.
- `backend/docs/openapi.yaml`, `backend/docs/VERIFICACION_CLINICA.md`,
  `backend/docs/pruebas-postgresql-clinica.txt` y este anexo.

## Análisis crítico y límites

- La revisión se apoyó en pruebas automatizadas (60 en total, ejecutadas contra
  PostgreSQL 17) que cubren permisos 401/403 por rol y relación médico–recurso,
  validación por campo, atomicidad con rollback ante fallos de auditoría o de la
  cita, no sobrescritura de consultas cerradas, aislamiento de historia por
  paciente, unicidad de códigos de certificado, anulación conservada y
  idempotencia del comando de datos ficticios.
- No hay SRS T02.01 ni SDD T02.02 en el repositorio, por lo que los RF/RNF sólo se
  contrastaron con los criterios del backlog; no se verificaron pruebas de carga,
  rendimiento, usabilidad ni compatibilidad.
- Los módulos Registros y Agenda aún no existen: la integración se validó con
  dobles en pruebas y el adaptador `clinica/integrations.py`; la cita `ATENDIDA`
  real y la verificación de identidad del paciente quedan pendientes de integración.
- El código generado con IA requiere la revisión cruzada del equipo y el contraste
  con la SRS/SDD antes de considerarse validado formalmente. No se actualizó el
  backlog (decisión D8A). El informe PDF individual se generó posteriormente con la
  plantilla oficial en `docs/T02_03_Grupo01_ZunigaGeovanni.pdf`.

## T02.04 — Pruebas unitarias

- **Herramienta:** agente de codificación OpenCode, modelo DeepSeek V4.1 Flash 1214
  (proveedor `opencode-go`), en la rama `feature/clinica`.
- **Prompt:** «Revisa el plan T02.04 e implementa todo lo de Geovanni: pruebas
  unitarias de clínica con mocks y doctest, y ejecuta los checks contra PostgreSQL».
- **Respuesta:** generó `backend/clinica/tests_unitarios.py` con 36 pruebas unitarias
  y el doctest de `_prescription_fields` (también añadido en `services.py`). Las
  pruebas cubren permisos, validaciones, estados, fechas, anulación, historia clínica
  y la actualización de la cita, sustituyendo repositorio, integración y auditoría
  por mocks. Verificación real: `manage.py test` (265 pruebas OK), `pytest clinica`
  (92 pruebas OK) y cobertura de 295/300 métodos (98.3 %; clínica 82/83, 98.8 %).
- **Revisión crítica (78 palabras):** revisé cada prueba y ajusté los dobles para que
  no tocaran la base ni la auditoría real. Las 36 pruebas verifican permisos,
  validaciones, estados, fechas, anulación y llamadas exactas al repositorio; añadí
  el doctest de `_prescription_fields`. Comprobé que `manage.py test` y
  `pytest clinica` pasan contra PostgreSQL 17. La IA acertó en los casos pedidos,
  pero sus pruebas iniciales dependían de detalles internos; quedó pendiente la
  revisión cruzada del equipo y la integración real con la base de producción.
