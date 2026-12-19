# Verificación del módulo de clínica (G01-06 y G01-07)

Ejecución local en Windows con Python 3.12, Django 5.2.20 y PostgreSQL 17
(contenedor `clinica-pg`, puerto 5433). La salida completa de las pruebas está en
[pruebas-postgresql-clinica.txt](pruebas-postgresql-clinica.txt).

## Alcance verificado

- App `backend/clinica`: consulta, cierre, enmiendas, historia clínica (#6 / G01-06;
  RF12, RF16, RF22; RNF01, RNF07) y documentos clínicos: prescripciones, órdenes y
  certificados (#7 / G01-07; RF13–RF15).
- Comando `seed_clinica_demo` con datos ficticios e idempotentes (decisión D6A).
- Contrato OpenAPI regenerado/validado y documentos de verificación y uso de IA.

Fuera de alcance: módulos `registros`, `agenda` y `caja`, cambios en `core`, PDF
individual, SRS/SDD formales, revisión cruzada y despliegue (decisión D8A).

## Comandos ejecutados y resultados

Desde `backend/` con `POSTGRES_PORT=5433` y `POSTGRES_PASSWORD=local-only`:

```powershell
.\.venv\Scripts\python.exe manage.py migrate --noinput
.\.venv\Scripts\python.exe manage.py test --verbosity 2
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe manage.py spectacular --file docs/openapi.yaml --validate --fail-on-warn
```

Resultados reales:

- `migrate --noinput`: `Applying clinica.0002_medicalorder_indications... OK`, código 0.
- `test --verbosity 2`: `Found 60 test(s).`, `Ran 60 tests in 106.047s`, `OK`,
  `System check identified no issues (0 silenced).`, código 0. Salida completa en
  `docs/pruebas-postgresql-clinica.txt` (60 pruebas: 46 de `clinica` y 14 de `core`).
- `makemigrations --check --dry-run`: `No changes detected`, código 0.
- `spectacular --file docs/openapi.yaml --validate --fail-on-warn`: sin errores ni
  advertencias, código 0. El archivo `docs/openapi.yaml` ya estaba actualizado; no
  hubo cambios pendientes.
- Comando de datos ficticios, ejecutado dos veces con `DEMO_CLINICA_PASSWORD`
  ficticia (sin guardar el valor en el repositorio):
  `manage.py seed_clinica_demo` devolvió `Datos clínicos ficticios disponibles:
  medico.demo, admin.clinica.demo, recepcion.demo, caja.demo` en ambas ejecuciones,
  código 0, sin duplicar registros (cubierto también por
  `SeedClinicaDemoCommandTests.test_seed_command_is_idempotent`).

## Criterios de aceptación del issue #6 (G01-06) y su evidencia

| Criterio | Endpoints / pruebas concretas |
|---|---|
| Cierre autorizado cambia la cita a `ATENDIDA` y marca la consulta cerrada; no se cierra dos veces | `POST /api/clinica/consultations/`, `POST /api/clinica/consultations/{id}/close/`. `ConsultationApiTests.test_authorized_close_marks_appointment_attended_and_audits`, `test_double_close_is_rejected`, `test_rollback_when_appointment_update_fails`, `test_rollback_when_audit_fails`. |
| Borrador editable y consulta cerrada inmutable; unicidad por cita | `PATCH /api/clinica/consultations/{id}/`. `ConsultationApiTests.test_create_draft_edit_and_get`, `test_edit_closed_consultation_is_rejected`, `test_uniqueness_per_appointment`, `test_validation_errors_are_reported_per_field`; `ConsultationModelTests.test_one_consultation_per_appointment`, `test_closed_consultation_requires_reason_diagnosis_and_timestamp`. |
| Médico ajeno y recepción/caja reciben 403; sin token 401; `ADMIN` sólo lectura | Todos los endpoints `ClinicalRole`. `ConsultationApiTests.test_foreign_doctor_gets_403`, `test_reception_and_cashier_always_get_403`, `test_unauthenticated_requests_get_401`, `test_admin_is_read_only`; `AmendmentAndHistoryApiTests.test_amendment_permissions_and_missing_consultation`, `test_history_permissions`; `PrescriptionApiTests.test_permissions_by_role_and_anonymous`; `MedicalOrderApiTests.test_rejected_from_draft_foreign_missing_consultation_and_permissions`; `CertificateApiTests.test_permissions_by_role_issuer_and_anonymous`. |
| Enmienda conserva intacto el original, agrega autor/fecha y se audita | `POST /api/clinica/consultations/{id}/amendments/`. `AmendmentAndHistoryApiTests.test_authorized_amendment_preserves_original_and_audits`, `test_amendment_rejected_when_consultation_not_closed`, `test_amendment_validation_errors_are_per_field`, `test_rollback_when_amendment_audit_fails`. |
| Historia clínica aislada por paciente, orden estable y permisos | `GET /api/clinica/patients/{patient_id}/history/`. `AmendmentAndHistoryApiTests.test_history_isolated_by_patient_and_in_stable_order`, `test_history_permissions`. |

## Criterios de aceptación del issue #7 (G01-07) y su evidencia

| Criterio | Endpoints / pruebas concretas |
|---|---|
| Prescripción con ítems completos se crea; sin ítems o campos vacíos devuelve 400 por campo; auditoría y rollback | `POST /api/clinica/consultations/{id}/prescriptions/`, `GET /api/clinica/prescriptions/`, `GET /api/clinica/prescriptions/{id}/`. `PrescriptionApiTests.test_create_prescription_records_author_date_items_and_audit`, `test_validation_errors_are_per_field_and_require_items`, `test_rollback_when_prescription_audit_fails`. |
| Sólo se emite desde consulta cerrada del médico tratante; listado aislado por médico | `PrescriptionApiTests.test_only_treating_doctor_can_prescribe_from_closed_consultation`, `test_permissions_by_role_and_anonymous`, `test_listing_is_isolated_by_doctor_and_supports_consultation_filter`. |
| Orden válida desde consulta cerrada; campos faltantes 400 por campo | `POST /api/clinica/consultations/{id}/medical-orders/`, `GET /api/clinica/medical-orders/`, `GET /api/clinica/medical-orders/{id}/`. `MedicalOrderApiTests.test_create_order_records_author_date_fields_and_audit`, `test_validation_errors_are_per_field`, `test_rejected_from_draft_foreign_missing_consultation_and_permissions`, `test_listing_is_isolated_by_doctor_and_supports_consultation_filter`, `test_rollback_when_order_audit_fails`. |
| Salida imprimible muestra paciente, médico, fecha, estudios/indicaciones y respeta permisos (401/403) | `GET /api/clinica/medical-orders/{id}/print/` (HTML imprimible, decisión D5A). `MedicalOrderApiTests.test_printable_html_contains_expected_data_and_respects_permissions`. |
| Certificado con identificador único no secuencial, unicidad en base y rango de reposo válido | `POST /api/clinica/consultations/{id}/certificates/`, `GET /api/clinica/certificates/`, `GET /api/clinica/certificates/{id}/`. `CertificateApiTests.test_create_certificate_records_fields_unique_code_and_audit`, `test_invalid_rest_range_and_missing_fields_return_400`, `test_rejected_from_draft_foreign_and_missing_consultation`, `test_listing_is_isolated_by_doctor_and_supports_consultation_filter`, `test_rollback_when_certificate_audit_fails`; `CertificateModelTests.test_certificate_code_is_unique_and_not_predictable`, `test_certificate_rejects_inverted_rest_range`. |
| Anulación por el médico emisor con motivo/fecha/actor; registro conservado como `ANULADO`; sin doble anulación ni borrado | `POST /api/clinica/certificates/{id}/annul/`. `CertificateApiTests.test_annulment_preserves_record_and_rejects_second_annulment`, `test_permissions_by_role_issuer_and_anonymous`. |
| Datos ficticios mínimos e idempotentes sin secretos en código | `manage.py seed_clinica_demo` con `DEMO_CLINICA_PASSWORD`. `SeedClinicaDemoCommandTests.test_seed_command_is_idempotent`, `test_seed_command_requires_password`. |

## Decisiones aplicadas (D1–D8, opción A)

- **D1A**: `patient_id`, `doctor_id` y `appointment_id` son enteros sin FK entre apps;
  el acceso externo se concentra en `clinica/integrations.py` y las pruebas usan dobles.
- **D2A**: sólo el médico tratante opera y ve sus recursos; `ADMIN` sólo lectura;
  `RECEPTION`/`CASHIER` 403; sin token 401; los permisos se verifican en servidor.
- **D3A**: una consulta por cita, estados BORRADOR → CERRADA; cerrar exige motivo y
  diagnóstico y marca la cita `ATENDIDA` atómicamente; lo cerrado no se edita, se
  enmienda de forma aditiva; historia ordenada por paciente.
- **D4A**: prescripciones, órdenes y certificados sólo desde consulta CERRADA; campos
  e ítems obligatorios; certificado con código único no secuencial, rango de reposo
  válido y anulación conservada en estado `ANULADO`.
- **D5A**: orden con representación JSON y endpoint HTML imprimible, sin dependencias
  nuevas.
- **D6A**: comando propio `seed_clinica_demo` en `clinica/management/commands/`, sin
  modificar `core`.
- **D7A**: se avanza con los criterios del backlog documentando supuestos y marcando
  RF/RNF no verificables por ausencia de SRS/SDD.
- **D8A**: entrega con código de #6 y #7, pruebas, OpenAPI, este documento y anexo de
  IA; sin PDF individual ni actualización del backlog.

## Supuestos y RF/RNF no verificables

- La SRS T02.01 y el SDD T02.02 no están disponibles en el repositorio; RF12, RF16,
  RF22 y RF13–RF15 se verificaron únicamente contra los criterios del backlog y las
  tareas `docs/tasks/clinica/`, no contra una trazabilidad formal de requisitos.
- RNF01 y RNF07 no pueden verificarse formalmente sin las definiciones de la SRS/SDD.
  Se cubren de manera parcial con pruebas de autorización 401/403, auditoría en
  transacción y rollback ante fallos; no se ejecutaron pruebas de carga,
  rendimiento, usabilidad, accesibilidad ni compatibilidad.
- Los módulos `registros` y `agenda` aún no existen: las pruebas usan dobles y la
  cita `ATENDIDA` se verifica sobre un objeto falso. La integración real con
  `Appointment`/`Patient` queda pendiente; por ello `seed_clinica_demo` crea la
  consulta directamente con IDs ficticios (cita y paciente `9001`), coherente con el
  contrato D1A.
- No se generó el informe PDF individual ni se actualizó el backlog (fuera de D8A).

## Pendientes de integración

- Conectar `integrations.get_appointment`, `mark_appointment_attended` y
  `get_patient` con los módulos reales de Agenda y Registros cuando existan, y
  ajustar las pruebas de integración correspondientes.
- Decidir si `seed_clinica_demo` debe crear también la cita/paciente ficticios en
  Agenda/Registros al integrarse esos módulos.
- Revisión cruzada del equipo y contraste de RF/RNF con la SRS T02.01 y el SDD T02.02.
