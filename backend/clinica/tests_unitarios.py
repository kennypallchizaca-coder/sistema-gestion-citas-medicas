"""Pruebas unitarias de clínica: sin base de datos, con mocks de repositorio, integración y auditoría."""
import doctest
from datetime import date
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from agenda.models import Cita
from clinica import integrations, services
from clinica.models import Certificate, Consultation


def load_tests(loader, tests, pattern):
    """Suma los doctest de services.py a la ejecución de unittest."""
    tests.addTests(doctest.DocTestSuite(services))
    return tests


def actor(role='DOCTOR', pk=7):
    return SimpleNamespace(
        pk=pk,
        is_authenticated=True,
        is_active=True,
        profile=SimpleNamespace(role=role),
    )


def consultation(**overrides):
    data = {
        'pk': 10,
        'doctor_id': 7,
        'patient_id': 55,
        'appointment_record_id': 101,
        'patient_record_id': 55,
        'clinician_record_id': 77,
        'status': Consultation.Status.DRAFT,
        'reason': '',
        'diagnosis': '',
        'notes': '',
        'antecedents': '',
        'findings': '',
        'plan': '',
        'closed_at': None,
        'save': MagicMock(),
    }
    data.update(overrides)
    return SimpleNamespace(**data)


CLOSE_FIELDS = {
    'reason': 'Control',
    'diagnosis': 'Sano',
    'antecedents': 'Sin antecedentes referidos',
    'findings': 'Examen normal',
    'plan': 'Reposo',
}

ITEM = {
    'medication': 'Paracetamol',
    'dose': '500 mg',
    'frequency': 'Cada 8 horas',
    'duration': '3 días',
    'administration_route': 'Oral',
    'quantity': 2,
}


class CreateConsultationTests(SimpleTestCase):
    def test_no_es_medico(self):
        with patch('clinica.services.integrations.get_appointment') as get:
            with self.assertRaisesMessage(PermissionDenied, 'Solo un médico'):
                services.create_consultation.__wrapped__(actor('ADMIN'), 101)
            get.assert_not_called()

    def test_otro_medico(self):
        appointment = SimpleNamespace(doctor_id=99, status=Cita.Estado.PENDIENTE)
        with patch('clinica.services.integrations.get_appointment', return_value=appointment):
            with self.assertRaisesMessage(PermissionDenied, 'Solo el médico tratante de la cita'):
                services.create_consultation.__wrapped__(actor(pk=7), 101)

    def test_cita_no_pendiente(self):
        appointment = SimpleNamespace(doctor_id=7, status=Cita.Estado.ATENDIDA)
        with patch('clinica.services.integrations.get_appointment', return_value=appointment), \
             patch('clinica.services.repo.consultation_by_appointment') as by_appointment:
            with self.assertRaisesMessage(services.Conflict, 'cita pendiente'):
                services.create_consultation.__wrapped__(actor(pk=7), 101)
            by_appointment.assert_not_called()

    def test_consulta_duplicada(self):
        appointment = SimpleNamespace(doctor_id=7, status=Cita.Estado.PENDIENTE)
        with patch('clinica.services.integrations.get_appointment', return_value=appointment), \
             patch('clinica.services.repo.consultation_by_appointment', return_value=SimpleNamespace(pk=3)), \
             patch('clinica.services.repo.create_consultation') as create:
            with self.assertRaises(ValidationError) as error:
                services.create_consultation.__wrapped__(actor(pk=7), 101)
            self.assertIn('appointment_id', error.exception.detail)
            create.assert_not_called()

    def test_cita_inexistente_o_error_de_integracion(self):
        for side_effect in (services.Consultation.DoesNotExist, integrations.IntegrationError('Sin cita')):
            with patch('clinica.services.integrations.get_appointment', side_effect=side_effect):
                with self.assertRaises(ValidationError) as error:
                    services.create_consultation.__wrapped__(actor(), 101)
                self.assertIn('appointment_id', error.exception.detail)

    def test_crea_consulta_vinculada_a_cita(self):
        appointment = SimpleNamespace(doctor_id=7, status=Cita.Estado.PENDIENTE, patient_id=55, clinician_id=77)
        created = object()
        with patch('clinica.services.integrations.get_appointment', return_value=appointment), \
             patch('clinica.services.repo.consultation_by_appointment', side_effect=Consultation.DoesNotExist), \
             patch('clinica.services.transaction.atomic') as atomic, \
             patch('clinica.services.repo.create_consultation', return_value=created) as create:
            result = services.create_consultation.__wrapped__(actor(pk=7), 101, reason='Dolor')
        self.assertIs(result, created)
        atomic.assert_called_once_with()
        create.assert_called_once_with(
            appointment_id=101, patient_id=55, doctor_id=7,
            appointment_record_id=101, patient_record_id=55, clinician_record_id=77,
            reason='Dolor', diagnosis='', notes='', antecedents=None, findings=None, plan=None,
        )


class CloseConsultationTests(SimpleTestCase):
    def test_campos_vacios(self):
        with patch('clinica.services.repo.lock_consultation') as lock:
            with self.assertRaises(ValidationError) as error:
                services.close_consultation.__wrapped__(actor(), 10, ' ', '', '  ', None, '')
            self.assertEqual(set(error.exception.detail), set(CLOSE_FIELDS))
            lock.assert_not_called()

    def test_consulta_ya_cerrada(self):
        current = consultation(status=Consultation.Status.CLOSED)
        with patch('clinica.services.repo.lock_consultation', return_value=current):
            with self.assertRaisesMessage(services.Conflict, 'ya está cerrada'):
                services.close_consultation.__wrapped__(actor(), 10, **CLOSE_FIELDS)

    def test_sin_vinculo_verificado(self):
        current = consultation(appointment_record_id=None)
        with patch('clinica.services.repo.lock_consultation', return_value=current), \
             patch('clinica.services.core_repo.audit') as audit:
            with self.assertRaisesMessage(services.Conflict, 'sin vínculo verificado'):
                services.close_consultation.__wrapped__(actor(), 10, **CLOSE_FIELDS)
            current.save.assert_not_called()
            audit.assert_not_called()

    def test_error_de_integracion_al_actualizar_cita(self):
        current = consultation()
        with patch('clinica.services.repo.lock_consultation', return_value=current), \
             patch('clinica.services.core_repo.audit'), \
             patch('clinica.services.integrations.mark_appointment_attended',
                   side_effect=integrations.IntegrationError('La asignación de esta cita cambió.')):
            with self.assertRaisesMessage(services.Conflict, 'La asignación de esta cita cambió.'):
                services.close_consultation.__wrapped__(actor(), 10, **CLOSE_FIELDS)

    def test_cierra_consulta_audita_y_marca_cita_atendida(self):
        current = consultation()
        user = actor()
        with patch('clinica.services.repo.lock_consultation', return_value=current), \
             patch('clinica.services.core_repo.audit') as audit, \
             patch('clinica.services.integrations.mark_appointment_attended') as mark:
            result = services.close_consultation.__wrapped__(
                user, 10, ' Motivo ', ' Diagnóstico ', ' Antecedentes ', ' Hallazgos ', ' Plan ',
            )
        self.assertIs(result, current)
        self.assertEqual(
            (current.reason, current.diagnosis, current.antecedents, current.findings, current.plan),
            ('Motivo', 'Diagnóstico', 'Antecedentes', 'Hallazgos', 'Plan'),
        )
        self.assertEqual(current.status, Consultation.Status.CLOSED)
        self.assertIsNotNone(current.closed_at)
        current.save.assert_called_once_with()
        audit.assert_called_once_with(
            user, 'CONSULTATION_CLOSED', 'consultation', 10,
            {'appointment_id': 101, 'status': Consultation.Status.CLOSED},
        )
        mark.assert_called_once_with(101, doctor_id=7, patient_id=55, clinician_id=77)


class CreateAmendmentTests(SimpleTestCase):
    def test_campos_vacios(self):
        with patch('clinica.services.repo.lock_consultation') as lock:
            with self.assertRaises(ValidationError) as error:
                services.create_amendment.__wrapped__(actor(), 10, '   ', '')
            self.assertEqual(set(error.exception.detail), {'reason', 'text'})
            lock.assert_not_called()

    def test_consulta_abierta_no_admite_enmienda(self):
        current = consultation(status=Consultation.Status.DRAFT)
        with patch('clinica.services.repo.lock_consultation', return_value=current), \
             patch('clinica.services.repo.create_amendment') as create:
            with self.assertRaisesMessage(services.Conflict, 'consulta cerrada'):
                services.create_amendment.__wrapped__(actor(), 10, 'Motivo', 'Texto')
            create.assert_not_called()

    def test_otro_medico_no_puede_enmendar(self):
        current = consultation(doctor_id=99, status=Consultation.Status.CLOSED)
        with patch('clinica.services.repo.lock_consultation', return_value=current):
            with self.assertRaisesMessage(PermissionDenied, 'Solo el médico tratante'):
                services.create_amendment.__wrapped__(actor(pk=7), 10, 'Motivo', 'Texto')

    def test_crea_enmienda_y_audita(self):
        current = consultation(status=Consultation.Status.CLOSED)
        amendment = SimpleNamespace(pk=33)
        user = actor()
        with patch('clinica.services.repo.lock_consultation', return_value=current), \
             patch('clinica.services.repo.create_amendment', return_value=amendment) as create, \
             patch('clinica.services.core_repo.audit') as audit:
            result = services.create_amendment.__wrapped__(user, 10, ' Motivo ', ' Texto ')
        self.assertIs(result, amendment)
        create.assert_called_once_with(consultation=current, author=user, reason='Motivo', text='Texto')
        audit.assert_called_once_with(
            user, 'CONSULTATION_AMENDED', 'consultation_amendment', 33,
            {'consultation_id': 10, 'patient_id': 55},
        )


class PrescriptionFieldsTests(SimpleTestCase):
    def test_item_valido_normaliza_textos_y_cantidad(self):
        fields = services._prescription_fields({
            **ITEM,
            'medication': ' Paracetamol ',
            'quantity': '2',
        })
        self.assertEqual(fields, {**ITEM, 'medication': 'Paracetamol', 'quantity': 2})

    def test_texto_vacio_por_campo(self):
        fields = services._prescription_fields({
            'medication': '  ', 'dose': '', 'frequency': None,
            'duration': '3 días', 'administration_route': 5, 'quantity': 1,
        })
        for field in ('medication', 'dose', 'frequency', 'administration_route'):
            self.assertEqual(fields[field], ['Este campo no puede estar vacío.'])
        self.assertEqual(fields['duration'], '3 días')
        self.assertEqual(fields['quantity'], 1)

    def test_cantidad_cero_o_invalida(self):
        for quantity in (0, -1, 'abc', None):
            fields = services._prescription_fields({**ITEM, 'quantity': quantity})
            self.assertEqual(fields['quantity'], ['Debe ser un entero mayor o igual a 1.'])


class CreatePrescriptionTests(SimpleTestCase):
    def test_sin_items(self):
        with patch('clinica.services.repo.lock_consultation') as lock:
            for items in ([], None):
                with self.assertRaises(ValidationError) as error:
                    services.create_prescription.__wrapped__(actor(), 10, items)
                self.assertIn('items', error.exception.detail)
            lock.assert_not_called()

    def test_cantidad_cero_por_item(self):
        with patch('clinica.services.repo.lock_consultation') as lock:
            with self.assertRaises(ValidationError) as error:
                services.create_prescription.__wrapped__(actor(), 10, [{**ITEM, 'quantity': 0}])
            self.assertIn('quantity', error.exception.detail['items'][0])
            lock.assert_not_called()

    def test_texto_vacio_por_item(self):
        with patch('clinica.services.repo.lock_consultation') as lock:
            with self.assertRaises(ValidationError) as error:
                services.create_prescription.__wrapped__(
                    actor(), 10, [{**ITEM, 'medication': ' ', 'administration_route': ''}],
                )
            fields = error.exception.detail['items'][0]
            self.assertIn('medication', fields)
            self.assertIn('administration_route', fields)
            lock.assert_not_called()

    def test_crea_prescripcion_con_items_y_audita(self):
        current = consultation(status=Consultation.Status.CLOSED)
        prescription = SimpleNamespace(pk=44)
        final = object()
        user = actor()
        with patch('clinica.services.repo.lock_consultation', return_value=current), \
             patch('clinica.services.repo.create_prescription', return_value=prescription) as create, \
             patch('clinica.services.repo.create_prescription_item') as create_item, \
             patch('clinica.services.repo.prescription_by_id', return_value=final) as by_id, \
             patch('clinica.services.core_repo.audit') as audit:
            result = services.create_prescription.__wrapped__(user, 10, [ITEM])
        self.assertIs(result, final)
        create.assert_called_once_with(consultation=current)
        create_item.assert_called_once_with(prescription=prescription, **ITEM)
        by_id.assert_called_once_with(44)
        audit.assert_called_once_with(
            user, 'PRESCRIPTION_CREATED', 'prescription', 44,
            {'consultation_id': 10, 'patient_id': 55, 'item_count': 1},
        )


class CertificateTests(SimpleTestCase):
    def test_descripcion_vacia_y_fechas_al_reves(self):
        with patch('clinica.services.repo.lock_consultation') as lock:
            with self.assertRaises(ValidationError) as error:
                services.create_certificate.__wrapped__(
                    actor(), 10, '  ', date(2026, 12, 22), date(2026, 12, 19),
                )
            self.assertIn('description', error.exception.detail)
            self.assertIn('rest_end_date', error.exception.detail)
            with self.assertRaises(ValidationError) as error:
                services.create_certificate.__wrapped__(
                    actor(), 10, 'Reposo', date(2026, 12, 19), date(2026, 12, 19),
                )
            self.assertIn('rest_end_date', error.exception.detail)
            lock.assert_not_called()

    def test_crea_certificado_y_audita(self):
        current = consultation(status=Consultation.Status.CLOSED)
        certificate = SimpleNamespace(pk=51, code='codigo-ficticio')
        final = object()
        user = actor()
        start, end = date(2026, 12, 19), date(2026, 12, 22)
        with patch('clinica.services.repo.lock_consultation', return_value=current), \
             patch('clinica.services.repo.create_certificate', return_value=certificate) as create, \
             patch('clinica.services.repo.certificate_by_id', return_value=final) as by_id, \
             patch('clinica.services.core_repo.audit') as audit:
            result = services.create_certificate.__wrapped__(user, 10, ' Reposo ', start, end)
        self.assertIs(result, final)
        create.assert_called_once_with(
            consultation=current, description='Reposo', rest_start_date=start, rest_end_date=end,
            issued_by=user,
        )
        by_id.assert_called_once_with(51)
        audit.assert_called_once_with(
            user, 'CERTIFICATE_ISSUED', 'certificate', 51,
            {'consultation_id': 10, 'patient_id': 55, 'code': 'codigo-ficticio'},
        )

    def test_anular_sin_motivo_o_inexistente(self):
        with patch('clinica.services.repo.lock_certificate') as lock:
            with self.assertRaises(ValidationError) as error:
                services.annul_certificate.__wrapped__(actor(), 51, '  ')
            self.assertIn('reason', error.exception.detail)
            lock.assert_not_called()
        with patch('clinica.services.repo.lock_certificate', side_effect=Certificate.DoesNotExist):
            with self.assertRaisesMessage(NotFound, 'Certificado inexistente'):
                services.annul_certificate.__wrapped__(actor(), 999, 'Motivo')

    def test_otro_emisor_no_puede_anular(self):
        certificate = SimpleNamespace(
            pk=51, issued_by_id=99, status=Certificate.Status.ISSUED, save=MagicMock(),
        )
        with patch('clinica.services.repo.lock_certificate', return_value=certificate), \
             patch('clinica.services.core_repo.audit') as audit:
            with self.assertRaisesMessage(PermissionDenied, 'Solo el médico emisor'):
                services.annul_certificate.__wrapped__(actor(pk=7), 51, 'Motivo')
            certificate.save.assert_not_called()
            audit.assert_not_called()

    def test_certificado_ya_anulado(self):
        certificate = SimpleNamespace(
            pk=51, issued_by_id=7, status=Certificate.Status.VOIDED, save=MagicMock(),
        )
        with patch('clinica.services.repo.lock_certificate', return_value=certificate), \
             patch('clinica.services.core_repo.audit') as audit:
            with self.assertRaisesMessage(services.Conflict, 'ya está anulado'):
                services.annul_certificate.__wrapped__(actor(pk=7), 51, 'Motivo')
            certificate.save.assert_not_called()
            audit.assert_not_called()

    def test_anula_certificado_y_audita(self):
        certificate = SimpleNamespace(
            pk=51, issued_by_id=7, status=Certificate.Status.ISSUED, consultation_id=10,
            code='codigo-ficticio', consultation=SimpleNamespace(patient_id=55),
            annulled_by=None, annulled_at=None, annulment_reason='', save=MagicMock(),
        )
        user = actor(pk=7)
        with patch('clinica.services.repo.lock_certificate', return_value=certificate), \
             patch('clinica.services.core_repo.audit') as audit:
            result = services.annul_certificate.__wrapped__(user, 51, ' Error de datos ')
        self.assertIs(result, certificate)
        self.assertEqual(certificate.status, Certificate.Status.VOIDED)
        self.assertIs(certificate.annulled_by, user)
        self.assertIsNotNone(certificate.annulled_at)
        self.assertEqual(certificate.annulment_reason, 'Error de datos')
        certificate.save.assert_called_once_with(
            update_fields=['status', 'annulled_by', 'annulled_at', 'annulment_reason'],
        )
        audit.assert_called_once_with(
            user, 'CERTIFICATE_VOIDED', 'certificate', 51,
            {'consultation_id': 10, 'patient_id': 55, 'code': 'codigo-ficticio'},
        )


class PatientHistoryTests(SimpleTestCase):
    def test_rol_sin_permiso_o_sin_autenticar(self):
        anonymous = SimpleNamespace(pk=None, is_authenticated=False, is_active=True, profile=None)
        with patch('clinica.services.repo.doctor_has_patient') as has_patient, \
             patch('clinica.services.repo.patient_history') as history, \
             patch('clinica.services.core_repo.audit') as audit:
            for user in (actor('RECEPTION'), actor('CASHIER'), anonymous):
                with self.assertRaisesMessage(PermissionDenied, 'No tiene permiso'):
                    services.get_patient_history(user, 55)
            has_patient.assert_not_called()
            history.assert_not_called()
            audit.assert_not_called()

    def test_medico_sin_relacion_clinica(self):
        with patch('clinica.services.repo.doctor_has_patient', return_value=False) as has_patient, \
             patch('clinica.services.repo.patient_history') as history, \
             patch('clinica.services.core_repo.audit') as audit:
            with self.assertRaisesMessage(PermissionDenied, 'No tiene relación clínica'):
                services.get_patient_history(actor(), 55)
            has_patient.assert_called_once_with(7, 55)
            history.assert_not_called()
            audit.assert_not_called()

    def test_admin_ve_historia_completa_y_audita(self):
        user = actor('ADMIN', pk=2)
        history = object()
        with patch('clinica.services.repo.patient_history', return_value=history), \
             patch('clinica.services.core_repo.audit') as audit:
            self.assertIs(services.get_patient_history(user, 55), history)
        audit.assert_called_once_with(user, 'CLINICAL_HISTORY_ACCESSED', 'patient', 55)

    def test_medico_ve_historia_visible_y_audita(self):
        user = actor()
        history, visible = object(), object()
        with patch('clinica.services.repo.doctor_has_patient', return_value=True), \
             patch('clinica.services.repo.patient_history', return_value=history), \
             patch('clinica.services.repo.visible_patient_history', return_value=visible) as filter_history, \
             patch('clinica.services.core_repo.audit') as audit:
            self.assertIs(services.get_patient_history(user, 55), visible)
        filter_history.assert_called_once_with(history, 7)
        audit.assert_called_once_with(user, 'CLINICAL_HISTORY_ACCESSED', 'patient', 55)


class MarkAppointmentAttendedTests(SimpleTestCase):
    def appointment(self, **overrides):
        data = {
            'doctor_id': 7, 'patient_id': 55, 'clinician_id': 77,
            'status': Cita.Estado.PENDIENTE, 'save_status': MagicMock(),
        }
        data.update(overrides)
        return SimpleNamespace(**data)

    def test_asignacion_cambiada_es_error(self):
        appointment = self.appointment(doctor_id=99)
        with patch('clinica.integrations.get_appointment', return_value=appointment):
            with self.assertRaisesMessage(integrations.IntegrationError, 'La asignación de esta cita cambió.'):
                integrations.mark_appointment_attended(101, doctor_id=7, patient_id=55, clinician_id=77)
        appointment.save_status.assert_not_called()
        self.assertEqual(appointment.status, Cita.Estado.PENDIENTE)

    def test_cita_no_pendiente_es_error(self):
        appointment = self.appointment(status=Cita.Estado.ATENDIDA)
        with patch('clinica.integrations.get_appointment', return_value=appointment):
            with self.assertRaisesMessage(integrations.IntegrationError, 'cita pendiente'):
                integrations.mark_appointment_attended(101, doctor_id=7, patient_id=55, clinician_id=77)
        appointment.save_status.assert_not_called()

    def test_marca_cita_atendida(self):
        appointment = self.appointment()
        with patch('clinica.integrations.get_appointment', return_value=appointment):
            result = integrations.mark_appointment_attended(
                101, doctor_id=7, patient_id=55, clinician_id=77,
            )
        self.assertIs(result, appointment)
        self.assertEqual(appointment.status, Cita.Estado.ATENDIDA)
        appointment.save_status.assert_called_once_with()
