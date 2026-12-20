# Clínica

API de atención y documentación clínica para médicos, con acceso de lectura para administradores. No se permiten operaciones clínicas a Recepción ni a Caja.

## Flujo

1. Reserva una cita en Agenda para un paciente y un médico asociado a su cuenta.
2. Con el token del médico tratante, envía `appointment_id` a `POST /api/clinica/consultations/`. Se vinculan la cita, el paciente y el registro del médico. No aceptes esos dos últimos identificadores desde el cliente.
3. En `POST /api/clinica/consultations/{id}/close/` envía `reason`, `diagnosis`, `antecedents`, `findings` y `plan`. Si no se reportan antecedentes, el médico debe dejarlo indicado explícitamente. El cierre y el cambio de la cita a `ATENDIDA` se guardan juntos.
4. Una vez cerrada, puedes generar documentos o agregar una enmienda sin sustituir el registro original. Cada ítem de una prescripción exige `administration_route`, además de medicamento, dosis, frecuencia, duración y cantidad.
5. `GET /api/clinica/patients/{id}/history/` agrupa las consultas y sus enmiendas. `GET /api/clinica/patients/{id}/history/timeline/` reúne consultas cerradas, enmiendas, prescripciones, órdenes y certificados en orden de evento. Ambos accesos se registran en la bitácora sin incluir diagnósticos ni contenido clínico.

## Migración y demostración

La migración enlaza registros existentes solo cuando coinciden la cita, el paciente y la cuenta del médico. Las referencias históricas no verificables se conservan sin incorporarlas a la historia por paciente ni permitir cerrar citas a partir de ellas. Los campos añadidos permanecen nulos en registros históricos sin evidencia; no se inventan datos clínicos.

En una base de demostración, configura `DEMO_CLINICA_PASSWORD`, ejecuta `python manage.py seed_clinica_demo` desde `backend/` y autentícate con `medico.demo`. El comando genera un paciente, un médico y una cita ficticios vinculados entre sí. No ejecutes la demostración con datos reales.
