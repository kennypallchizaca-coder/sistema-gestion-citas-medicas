#!/usr/bin/env python3
"""Prueba local RNF03. Solo crea datos ficticios en una BD PostgreSQL desechable."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
import http.client
import json
import math
import os
from pathlib import Path
import platform
import signal
import socket
import subprocess
import sys
from threading import Barrier
import time


def seed(backend, users, baseline_count):
    sys.path.insert(0, str(backend))
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
    import django
    django.setup()
    from django.contrib.auth import get_user_model
    from django.db import connection, transaction
    from rest_framework.authtoken.models import Token
    from agenda.models import Cita, Disponibilidad
    from core.models import Parameter, Profile
    from registros.models import Medico, Paciente

    if (connection.vendor != 'postgresql'
            or not connection.settings_dict['NAME'].startswith('rnf03_sintetico')
            or connection.settings_dict['HOST'] != '127.0.0.1'):
        raise RuntimeError('Se requiere PostgreSQL local y una BD desechable rnf03_sintetico*.')
    with transaction.atomic():
        if any(model.objects.exists() for model in [Cita, Paciente, Medico, get_user_model()]):
            raise RuntimeError('Use una BD recién migrada. La prueba no elimina datos existentes.')
        initial = datetime(2026, 1, 5, 14, tzinfo=timezone.utc)
        live = datetime(2030, 1, 7, 14, tzinfo=timezone.utc)
        Parameter.objects.get_or_create(pk=1, defaults={'duration_minutes': 30})
        fixture = []
        appointments = []
        for i in range(users):
            first = f'01000{1000+i:04}'
            terms = [int(digit) * (2 if j % 2 == 0 else 1) for j, digit in enumerate(first)]
            identity = first + str((-sum(n if n < 10 else n - 9 for n in terms)) % 10)
            patient = Paciente.objects.create(tipo_documento='CEDULA', numero_documento=identity,
                        nombres=f'Sintético {i+1}', fecha_nacimiento=date(1990, 1, 1), contacto='')
            doctor = Medico.objects.create(documento=f'rnf03-doctor-{i}', nombres=f'Médico ficticio {i+1}', rol='MEDICO',
                        especialidad='General', identificador_profesional=f'rnf03-doctor-{i}')
            operator = get_user_model().objects.create_user(username=f'rnf03-recepcion-{i}')
            Profile.objects.create(user=operator, role='RECEPTION')
            token = Token.objects.create(user=operator).key
            for j in range(30):
                day = live + timedelta(days=j)
                Disponibilidad.objects.create(medico=doctor, inicio=day, fin=day+timedelta(hours=3),
                                               tipo=Disponibilidad.Tipo.ATENCION)
            quantity = baseline_count // users + (i < baseline_count % users)
            for j in range(quantity):
                starts = initial + timedelta(minutes=60*j)
                appointments.append(Cita(medico=doctor, paciente=patient, inicio=starts,
                    fin=starts+timedelta(minutes=30), duracion_minutos=30, motivo='Dato sintético RNF03'))
            fixture.append((patient.pk, doctor.pk, identity, token, live, quantity))
        Cita.objects.bulk_create(appointments, batch_size=1000)
        if Cita.objects.count() != baseline_count:
            raise RuntimeError('La cantidad inicial de citas no coincide con la solicitada.')
        version = connection.pg_version
    return fixture, version


def issue(port, name, method, path, token, body, expected_status, verify):
    start = time.monotonic()
    conn = http.client.HTTPConnection('127.0.0.1', port, timeout=8)
    try:
        conn.request(method, path, json.dumps(body) if body is not None else None,
                     {'Authorization': 'Token '+token, 'Content-Type': 'application/json'})
        response = conn.getresponse()
        data = response.read()
        status = str(response.status)
        ok = response.status == expected_status and verify(json.loads(data))
        return name, time.monotonic()-start, ok, status if ok or response.status != expected_status else 'contenido inesperado'
    except (OSError, http.client.HTTPException, ValueError) as exc:
        return name, time.monotonic()-start, False, type(exc).__name__
    finally:
        conn.close()


def worker(port, user, duration, barrier):
    patient, doctor, identity, token, date0, quantity = user
    barrier.wait(timeout=30)
    started = time.monotonic()
    samples = []
    iteration = bookings = 0
    while time.monotonic()-started < duration:
        action = iteration % 10
        if action == 0 and bookings < 180:
            starts = date0 + timedelta(days=bookings//6, minutes=(bookings%6)*30)
            body = {'medico': doctor, 'paciente': patient, 'inicio': starts.isoformat(),
                    'motivo': 'Reserva sintética RNF03'}
            sample = issue(port, 'reserva', 'POST', '/api/agenda/citas/', token, body, 201,
                           lambda result: isinstance(result, dict) and result.get('paciente') == patient)
            bookings += 1
        elif action == 5:
            sample = issue(port, 'disponibilidad', 'GET', '/api/agenda/disponibilidades/', token, None, 200,
                           lambda result: isinstance(result, dict) and result.get('count', 0) > 0)
        else:
            sample = issue(port, 'consulta_RF11', 'GET', f'/api/v1/pacientes/{identity}/citas', token, None, 200,
                           lambda result: isinstance(result, list) and len(result) >= quantity)
        samples.append(sample)
        iteration += 1
        time.sleep(max(0, min(started+duration, started+iteration) - time.monotonic()))
    return samples, time.monotonic()-started


def aggregate(samples):
    elapsed = sorted(row[1] for row in samples)
    ok_fast = sum(row[2] and row[1] <= 2 for row in samples)
    errors = sum(not row[2] for row in samples)
    return {'solicitudes':len(samples), 'errores':errors,
            'respuestas_validas_hasta_2s':ok_fast,
            'porcentaje_hasta_2s':round(100*ok_fast/len(samples), 3) if samples else None,
            'p95_ms':round(elapsed[math.ceil(.95*len(elapsed))-1]*1000, 1) if elapsed else None,
            'max_ms':round(elapsed[-1]*1000, 1) if elapsed else None,
            'estados':dict(Counter(row[3] for row in samples))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--usuarios', type=int, default=20)
    parser.add_argument('--citas', type=int, default=10000)
    parser.add_argument('--segundos', type=int, default=600)
    parser.add_argument('--puerto', type=int, default=58038)
    parser.add_argument('--salida', type=Path, required=True, help='Archivo de evidencia JSON (sin credenciales).')
    args = parser.parse_args()
    if not 1 <= args.usuarios <= 20 or args.citas < args.usuarios or not 1 <= args.segundos <= 1800:
        parser.error('Rango: 1–20 usuarios, citas >= usuarios y 1–1800 segundos.')
    repo = Path(__file__).resolve().parent.parent
    backend = repo/'backend'
    fixture, db_version = seed(backend, args.usuarios, args.citas)
    log = args.salida.with_suffix('.servidor.log')
    with log.open('wb') as output:
        server = subprocess.Popen([sys.executable, '-m', 'gunicorn', '--bind', f'127.0.0.1:{args.puerto}',
                                   '--workers', '4', '--threads', '8', '--timeout', '15',
                                   'config.wsgi:application'], cwd=backend, stdout=output, stderr=output)
        try:
            for _ in range(100):
                if server.poll() is not None:
                    raise RuntimeError(f'Gunicorn no inició. Consulte {log}.')
                try:
                    with socket.create_connection(('127.0.0.1', args.puerto), timeout=.2):
                        break
                except OSError:
                    time.sleep(.2)
            else:
                raise RuntimeError(f'No se abrió el puerto local. Consulte {log}.')
            print(f'Iniciando {args.usuarios} sesiones / {args.citas} citas / {args.segundos} s', flush=True)
            run_started = datetime.now(timezone.utc)
            barrier = Barrier(args.usuarios)
            with ThreadPoolExecutor(args.usuarios) as pool:
                measurements = list(pool.map(lambda user: worker(args.puerto, user, args.segundos, barrier), fixture))
        finally:
            if server.poll() is None:
                server.send_signal(signal.SIGTERM)
                try:
                    server.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait()
    from agenda.models import Cita
    samples = [row for rows, _ in measurements for row in rows]
    by_route = {key: aggregate([row for row in samples if row[0] == key])
                for key in ('consulta_RF11', 'disponibilidad', 'reserva')}
    criterion = (args.usuarios >= 20 and args.citas >= 10000 and args.segundos >= 600
                 and all(stats['solicitudes'] and stats['errores'] == 0
                         and stats['respuestas_validas_hasta_2s'] / stats['solicitudes'] >= .95
                         for stats in by_route.values()))
    evidence = {
        'requisito':'RNF03', 'commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip(),
        'inicio_utc':run_started.isoformat(),
        'fin_utc':datetime.now(timezone.utc).isoformat(),
        'entorno':{'servidor':'Gunicorn 4 procesos × 8 hilos (loopback)','postgresql_version_num':db_version,
                   'python':platform.python_version(),'sistema':platform.platform()},
        'usuarios_concurrentes':args.usuarios,'citas_iniciales':args.citas,'citas_finales':Cita.objects.count(),
        'segundos_objetivo':args.segundos,
        'segundos_medidos_minimo':round(min(elapsed for _, elapsed in measurements),3),
        'carga':'1 solicitud/s por sesión, bucle cerrado; 80% RF11, 10% disponibilidad, 10% reservas.',
        'total':aggregate(samples), 'por_operacion':by_route, 'cumple_criterio_local':criterion,
        'alcance':'Aplicación y carga en la misma máquina, datos ficticios, sin red externa o infraestructura institucional.',
    }
    args.salida.write_text(json.dumps(evidence, ensure_ascii=False, indent=2)+'\n')
    print(json.dumps(evidence, ensure_ascii=False), flush=True)
    return 1 if ((args.usuarios, args.citas, args.segundos)==(20,10000,600) and not criterion
                 or any(not row[2] for row in samples)) else 0


if __name__ == '__main__':
    sys.exit(main())
