# Operación y aceptación del backend

## RNF02 · HTTPS

En el servidor configure `DJANGO_ENV=production`, un `DJANGO_SECRET_KEY` propio de al menos 50 caracteres, `DJANGO_DEBUG=0`, `DJANGO_ALLOWED_HOSTS` con los nombres DNS autorizados y las credenciales propias de PostgreSQL. Para una base remota, configure también `POSTGRES_SSLMODE=verify-full` y `POSTGRES_SSLROOTCERT` con la ruta a la CA de confianza de PostgreSQL. Mantenga el puerto de Django en una interfaz privada. Termine TLS en un proxy inverso con un certificado válido para el nombre público y redirija HTTP a HTTPS. Si el proxy termina TLS, active `DJANGO_TRUST_HTTPS_PROXY=1` **solo** cuando ese proxy sustituya `X-Forwarded-Proto` y Django no acepte conexiones directas. No confíe en una cabecera enviada por el cliente. No active `DJANGO_HSTS_SUBDOMAINS` o `DJANGO_HSTS_PRELOAD` sin comprobar el alcance completo del dominio y el compromiso operativo de mantener HTTPS.

Compruebe desde otro equipo que HTTP redirige a HTTPS, el certificado es válido y un acceso HTTPS autorizado devuelve datos. Django redirige a HTTPS en producción y añade HSTS en respuestas seguras; la prueba local con certificado de laboratorio devolvió HTTP 301 y HTTPS 200 con HSTS. Esa evidencia no acredita un despliegue remoto.

## RNF04 · Respaldo y recuperación

Se requieren clientes PostgreSQL y OpenSSL con CMS. La clave privada se guarda separada del servidor que hace respaldos; dicho servidor solo necesita el certificado del equipo de recuperación. Los comandos usan las variables de conexión de libpq (`PGHOST`, `PGPORT`, `PGUSER`, `PGDATABASE`) y un archivo de credenciales de permisos restringidos. No escriba contraseñas en argumentos, capturas o commits.

1. Programe una ejecución diaria en infraestructura aprobada: `scripts/operacion/respaldo.sh /respaldo/ruta-nueva.dump.cms /ruta/certificado.pem`. Guarde resultado, fecha UTC y tamaño. Mantenga una copia fuera del servidor y monitorice cualquier respaldo con más de 24 horas.
2. Para comprobar restauración, cree una base vacía independiente; ejecute `PGDATABASE=consultorio_recuperacion scripts/operacion/restaurar.sh archivo.dump.cms certificado.pem clave-privada.pem`. El script comprueba el destino, autentica el archivo cifrado antes de cargarlo y aplica la restauración en una transacción.
3. Cronometre desde inicio del incidente de prueba hasta que la aplicación responda y sus conteos se verifiquen. Compare la marca del último dato recuperado con la hora de corte. Criterios: recuperación ≤ 4 h; pérdida ≤ 24 h.

Prueba de laboratorio realizada con PostgreSQL 17 y datos ficticios: se recuperó el valor de prueba esperado en 1,15 s de restauración, sin contar la atención de un incidente; el intento con clave incorrecta no creó tablas y el destino no vacío fue rechazado. Esta prueba no acredita que opere una tarea diaria o que exista evidencia de 24 horas en infraestructura real.

## RNF05 · Disponibilidad

Mida durante un mes mediante un monitor externo, dentro del horario de servicio acordado. Use un chequeo HTTP de una ruta protegida con una cuenta de monitoreo de los permisos mínimos y compare con una consulta sin credenciales para distinguir un fallo de autenticación. Registre hora, respuesta, inicio/fin de cada interrupción y denominador total. Informe `(tiempo de servicio − tiempo no disponible) / tiempo de servicio × 100`. Umbral: 99 % durante el horario. No sustituya el mes por pruebas unitarias.

## RNF06 · Usabilidad con Recepción

Use cinco personas del perfil Recepción y una instancia de demostración sin datos reales. Dé 15 minutos de inducción equivalentes a cada persona. Después, cada una registra un paciente ficticio y reserva una cita disponible sin ayuda adicional. Cronometre desde que se presenta el caso hasta la confirmación de cita válida; anote intentos, errores y ayudas. Meta: al menos cuatro de cinco completan ambas operaciones dentro de tres minutos. No se contabilizan pruebas automatizadas ni sesiones sin participantes reales.

| Participante (código) | Alta registrada | Cita confirmada | Tiempo (s) | Observación |
| --- | --- | --- | --- | --- |
| R01 | | | | |
| R02 | | | | |
| R03 | | | | |
| R04 | | | | |
| R05 | | | | |
