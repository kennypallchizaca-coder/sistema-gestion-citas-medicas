import os
from datetime import date, datetime, timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from agenda.models import Cita
from core.models import Profile
from registros.models import Medico, Paciente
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

        patient, _ = Paciente.objects.get_or_create(
            tipo_documento=Paciente.TipoDocumento.PASAPORTE,
            numero_documento='DEMO-CLINICA',
            defaults={'nombres': 'Paciente ficticio', 'fecha_nacimiento': date(1990, 1, 1)},
        )
        clinician, _ = Medico.objects.get_or_create(
            usuario=doctor,
            defaults={
                'documento': 'DEMO-CLINICA-MEDICO', 'nombres': 'Médico ficticio', 'rol': 'Médico',
                'especialidad': 'General', 'identificador_profesional': 'DEMO-CLINICA',
            },
        )
        start = timezone.make_aware(datetime(2026, 12, 19, 8))
        cita, _ = Cita.objects.get_or_create(
            paciente=patient, medico=clinician, inicio=start, motivo='Control de demostración',
            defaults={'fin': start + timedelta(minutes=30), 'duracion_minutos': 30,
                      'estado': Cita.Estado.ATENDIDA},
        )
        consultation, _ = Consultation.objects.get_or_create(
            appointment_record=cita,
            defaults={
                'appointment_id': cita.pk,
                'patient_id': patient.pk,
                'doctor_id': doctor.pk,
                'patient_record': patient,
                'clinician_record': clinician,
                'status': Consultation.Status.CLOSED,
                'reason': 'Control ficticio de seguimiento',
                'diagnosis': 'Diagnóstico ficticio',
                'notes': 'Registro de demostración, no corresponde a un paciente real.',
                'antecedents': 'Antecedentes ficticios',
                'findings': 'Hallazgos ficticios',
                'plan': 'Plan ficticio de seguimiento',
                'closed_at': start + timedelta(minutes=30),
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
            defaults={'dose': '500 mg', 'frequency': 'Cada 8 horas', 'duration': '3 días', 'administration_route': 'Oral (ficticia)', 'quantity': 3},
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
