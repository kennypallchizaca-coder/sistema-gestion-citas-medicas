import os
from datetime import date

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from core.models import Profile
from clinica.models import (
    Certificate,
    Consultation,
    ConsultationAmendment,
    MedicalOrder,
    Prescription,
    PrescriptionItem,
)

DEMO_USERS = (
    ('medico.demo', 'DOCTOR', 'Elena', 'Ficticia'),
    ('admin.clinica.demo', 'ADMIN', 'Admin', 'Clínica'),
    ('recepcion.demo', 'RECEPTION', 'Rosa', 'Ficticia'),
    ('caja.demo', 'CASHIER', 'Carlos', 'Ficticio'),
)


class Command(BaseCommand):
    help = 'Crea datos clínicos ficticios e idempotentes sin guardar contraseñas en el código.'

    def handle(self, *args, **options):
        password = os.environ.get('DEMO_CLINICA_PASSWORD')
        if not password:
            raise CommandError('Defina DEMO_CLINICA_PASSWORD.')
        self.seed(password)
        self.stdout.write(
            'Datos clínicos ficticios disponibles: medico.demo, admin.clinica.demo, recepcion.demo, caja.demo'
        )

    @staticmethod
    @transaction.atomic
    def seed(password):
        user_model = get_user_model()
        users = {}
        for username, role, first_name, last_name in DEMO_USERS:
            user, created = user_model.objects.get_or_create(
                username=username,
                defaults={'first_name': first_name, 'last_name': last_name},
            )
            if created:
                validate_password(password, user)
                user.set_password(password)
                user.save()
            Profile.objects.update_or_create(user=user, defaults={'role': role})
            users[role] = user
        doctor = users['DOCTOR']

        consultation, _ = Consultation.objects.get_or_create(
            appointment_id=9001,
            defaults={
                'patient_id': 9001,
                'doctor_id': doctor.pk,
                'status': Consultation.Status.CLOSED,
                'reason': 'Control ficticio de seguimiento',
                'diagnosis': 'Cuadro gripal leve (dato ficticio)',
                'notes': 'Registro de demostración, no corresponde a un paciente real.',
                'closed_at': timezone.now(),
            },
        )
        ConsultationAmendment.objects.get_or_create(
            consultation=consultation,
            reason='Aclaración ficticia',
            text='Enmienda de ejemplo sin modificar la consulta original.',
            defaults={'author': doctor},
        )
        prescription, _ = Prescription.objects.get_or_create(consultation=consultation)
        PrescriptionItem.objects.get_or_create(
            prescription=prescription,
            medication='Paracetamol (ejemplo ficticio)',
            defaults={'dose': '500 mg', 'frequency': 'Cada 8 horas', 'duration': '3 días', 'quantity': 3},
        )
        MedicalOrder.objects.get_or_create(
            consultation=consultation,
            order_type='LABORATORIO',
            defaults={
                'description': 'Hemograma completo (ejemplo ficticio)',
                'studies': 'Hemograma y proteína C reactiva',
                'indications': 'Ayuno no requerido',
            },
        )
        Certificate.objects.get_or_create(
            consultation=consultation,
            description='Reposo por cuadro gripal (ejemplo ficticio)',
            defaults={
                'rest_start_date': date(2026, 12, 19),
                'rest_end_date': date(2026, 12, 22),
                'issued_by': doctor,
            },
        )
