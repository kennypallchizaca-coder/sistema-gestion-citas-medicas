from datetime import timedelta

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase
from django.utils import timezone

from .models import Cita, Disponibilidad


class ValidacionIntervalosTests(SimpleTestCase):
    def test_fin_debe_ser_posterior_al_inicio(self):
        inicio = timezone.now()
        for modelo in (Cita, Disponibilidad):
            with self.subTest(modelo=modelo.__name__):
                instancia = modelo(inicio=inicio, fin=inicio - timedelta(minutes=1))
                with self.assertRaises(ValidationError):
                    instancia.clean()

    def test_intervalo_valido(self):
        inicio = timezone.now()
        for modelo in (Cita, Disponibilidad):
            with self.subTest(modelo=modelo.__name__):
                modelo(inicio=inicio, fin=inicio + timedelta(minutes=30)).clean()


from datetime import date
from django.db import IntegrityError, transaction
from django.test import TestCase
from registros.models import Medico, Paciente


class RestriccionesAgendaTests(TestCase):
    def setUp(self):
        self.inicio = timezone.now()
        self.medico = Medico.objects.create(documento='1', nombres='Médico', rol='Medico', especialidad='General', identificador_profesional='1')
        self.otro_medico = Medico.objects.create(documento='2', nombres='Otro', rol='Medico', especialidad='General', identificador_profesional='2')
        self.paciente = Paciente.objects.create(tipo_documento='CEDULA', numero_documento='1', nombres='Paciente', fecha_nacimiento=date(2000, 1, 1), contacto='')
        self.otro_paciente = Paciente.objects.create(tipo_documento='CEDULA', numero_documento='2', nombres='Otro', fecha_nacimiento=date(2000, 1, 1), contacto='')

    def crear_cita(self, **cambios):
        datos = dict(medico=self.medico, paciente=self.paciente, inicio=self.inicio,
                     fin=self.inicio + timedelta(minutes=30), duracion_minutos=30, motivo='Control')
        datos.update(cambios)
        return Cita.objects.create(**datos)

    def test_restricciones_de_solapamiento_y_cancelacion(self):
        self.crear_cita()
        for cambios in ({'paciente': self.otro_paciente}, {'medico': self.otro_medico}):
            with self.subTest(cambios=cambios), self.assertRaises(IntegrityError), transaction.atomic():
                self.crear_cita(**cambios)
        self.crear_cita(estado=Cita.Estado.CANCELADA)
        self.crear_cita(inicio=self.inicio + timedelta(minutes=30), fin=self.inicio + timedelta(minutes=60))

    def test_restricciones_de_intervalo_y_duracion(self):
        for cambios in ({'fin': self.inicio}, {'duracion_minutos': 0}, {'estado': 'INVALIDO'}):
            with self.subTest(cambios=cambios), self.assertRaises(IntegrityError), transaction.atomic():
                self.crear_cita(**cambios)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Disponibilidad.objects.create(medico=self.medico, inicio=self.inicio, fin=self.inicio, tipo=Disponibilidad.Tipo.ATENCION)
