import os
from django.core.management.base import BaseCommand,CommandError
from django.contrib.auth import get_user_model
from django.db import transaction
from core.models import Profile,Parameter
class Command(BaseCommand):
    help='Crea administrador ficticio sin guardar contraseÃ±as en el cÃ³digo.'
    def handle(self,*args,**kwargs):
        password=os.environ.get('DEMO_ADMIN_PASSWORD')
        if not password: raise CommandError('Defina DEMO_ADMIN_PASSWORD.')
        self.seed(password)
        self.stdout.write('Administrador ficticio disponible: admin.demo')
    @staticmethod
    @transaction.atomic
    def seed(password):
        user,created=get_user_model().objects.get_or_create(username='admin.demo')
        if created:
            from django.contrib.auth.password_validation import validate_password
            validate_password(password,user)
            user.set_password(password); user.save()
        Profile.objects.update_or_create(user=user,defaults={'role':'ADMIN'})
        Parameter.objects.get_or_create(pk=1)
