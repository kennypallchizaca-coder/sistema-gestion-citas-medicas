# RNF03: prueba local reproducible

1. Cree **una base nueva** PostgreSQL 17 en `127.0.0.1` (por ejemplo, `rnf03_sintetico`), con un usuario que pueda migrar e instalar la extensión `btree_gist`. La prueba añade exclusivamente datos ficticios y se niega a operar sobre otra base.
2. En un entorno virtual Python 3.12, instale `backend/requirements.txt` y el servidor de pruebas `gunicorn==23.0.0`. Defina `POSTGRES_HOST=127.0.0.1`, `POSTGRES_DB=rnf03_sintetico` y `POSTGRES_PORT`, `POSTGRES_USER` y `POSTGRES_PASSWORD` según corresponda.
3. En la raíz del repositorio, migre desde cero con `python backend/manage.py migrate --noinput` y ejecute `python scripts/verificar_rnf03.py --salida rnf03.json`. La salida incluye resultados por operación, revisión Git y condiciones de prueba. Debe ejecutarse con permisos de escritura para el archivo y su log.
4. Elimine o conserve aparte la base sintética cuando termine. No restaure la base sobre producción ni reutilice los datos de prueba fuera de este entorno.

La ejecución nominal mantiene 20 usuarios autenticados y mide 600 segundos con 10 000 citas iniciales. Cada usuario efectúa, aproximadamente, una solicitud por segundo. La carga es 80% consulta de citas por cédula (RF11), 10% disponibilidad y 10% reserva. Se mide el tiempo desde la emisión HTTP hasta la lectura completa y validación de la respuesta. Los errores cuentan contra el umbral; la prueba requiere 0 errores y al menos 95% dentro de 2 s en cada operación.

El resultado local no acredita latencia remota ni el rendimiento de un despliegue institucional. Un ensayo de humo (por ejemplo `--usuarios 2 --citas 12 --segundos 10`) no acredita el requisito y siempre requiere su propia base limpia.
