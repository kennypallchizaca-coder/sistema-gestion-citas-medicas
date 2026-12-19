from datetime import date
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone
from . import integrations, repositories as repo
from .models import Certificate, Consultation


class ConsultationModelTests(TestCase):
    def test_create_and_query_consultation(self):
        created = repo.create_consultation(appointment_id=1001, patient_id=10, doctor_id=20, reason='Dolor torácico')
        found = repo.consultation_by_id(created.pk)
        self.assertEqual(found.appointment_id, 1001)
        self.assertEqual(found.patient_id, 10)
        self.assertEqual(found.doctor_id, 20)
        self.assertEqual(found.status, Consultation.Status.DRAFT)
        self.assertEqual(list(repo.patient_history(10)), [found])

    def test_one_consultation_per_appointment(self):
        repo.create_consultation(appointment_id=2001, patient_id=1, doctor_id=2)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                repo.create_consultation(appointment_id=2001, patient_id=1, doctor_id=2)

    def test_closed_consultation_requires_reason_diagnosis_and_timestamp(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Consultation.objects.create(appointment_id=3001, patient_id=1, doctor_id=2, status=Consultation.Status.CLOSED)
        closed = Consultation.objects.create(
            appointment_id=3002,
            patient_id=1,
            doctor_id=2,
            status=Consultation.Status.CLOSED,
            reason='Control',
            diagnosis='Sano',
            closed_at=timezone.now(),
        )
        self.assertEqual(repo.consultation_by_appointment(3002), closed)


class CertificateModelTests(TestCase):
    def setUp(self):
        self.doctor = get_user_model().objects.create_user(username='doctor', password='Example-password-587!')
        self.consultation = repo.create_consultation(
            appointment_id=4001,
            patient_id=5,
            doctor_id=self.doctor.pk,
            status=Consultation.Status.CLOSED,
            reason='Control',
            diagnosis='Sano',
            closed_at=timezone.now(),
        )

    def test_certificate_code_is_unique_and_not_predictable(self):
        first = Certificate.objects.create(
            consultation=self.consultation,
            description='Reposo por gripe',
            rest_start_date=date(2026, 12, 19),
            rest_end_date=date(2026, 12, 22),
            issued_by=self.doctor,
        )
        second = Certificate.objects.create(
            consultation=self.consultation,
            description='Reposo por gripe',
            rest_start_date=date(2026, 12, 19),
            rest_end_date=date(2026, 12, 22),
            issued_by=self.doctor,
        )
        self.assertNotEqual(first.code, second.code)
        self.assertNotEqual(first.code, str(first.pk))
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Certificate.objects.create(
                    consultation=self.consultation,
                    code=first.code,
                    description='Duplicado',
                    rest_start_date=date(2026, 12, 19),
                    rest_end_date=date(2026, 12, 20),
                    issued_by=self.doctor,
                )

    def test_certificate_rejects_inverted_rest_range(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Certificate.objects.create(
                    consultation=self.consultation,
                    description='Rango inválido',
                    rest_start_date=date(2026, 12, 22),
                    rest_end_date=date(2026, 12, 19),
                    issued_by=self.doctor,
                )


class IntegrationTests(TestCase):
    def test_missing_external_app_reports_clear_error(self):
        with self.assertRaisesMessage(integrations.IntegrationError, "La app 'agenda' no está instalada"):
            integrations.get_appointment(1)
