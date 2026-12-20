from datetime import datetime, timedelta, timezone
from django.contrib.auth import get_user_model
from django.core.management import call_command
from core.models import Profile
from registros.models import Medico
from agenda.models import Disponibilidad
from pathlib import Path
import json
import os
import secrets

from django.db import connection

if not connection.settings_dict['NAME'].endswith('_rnf08'):
    raise RuntimeError('Use exclusivamente una base desechable cuyo nombre termine en _rnf08.')

users = get_user_model()
password = secrets.token_urlsafe(32)
for user, role in [('rnf08-recepcion','RECEPTION'), ('rnf08-caja','CASHIER')]:
    record = users.objects.create_user(username=user, password=password)
    Profile.objects.create(user=record,role=role)
doctor = Medico.objects.create(documento='RNF08-01', nombres='Médico Ficticio',
                              rol='Médico', especialidad='General', identificador_profesional='RNF08')
start = datetime(2028,4,20,14,0,tzinfo=timezone.utc)
Disponibilidad.objects.create(medico=doctor,inicio=start,fin=start+timedelta(hours=4),tipo='ATENCION')
call_command('seed_caja')
Path(os.environ['RNF08_FIXTURES']).write_text(json.dumps({"doctor":doctor.pk,"password":password,"start": start.isoformat()}))
