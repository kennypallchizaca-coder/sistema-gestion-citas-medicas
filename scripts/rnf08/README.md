# Compatibilidad de Swagger (RNF08)

Prueba de aceptación para el backend en Chromium y Firefox, con ventana de
1440 × 900. Usa datos ficticios y una base PostgreSQL desechable. No representa
prueba de usabilidad con personas ni de un frontend separado.

## Reproducción

Desde la raíz del repositorio, con el entorno Python del backend activo,
PostgreSQL en ejecución, curl y `pdftotext` instalados:

```bash
python -m pip install playwright drf-spectacular-sidecar
python -m playwright install --with-deps chromium firefox
export POSTGRES_DB=consultorio_rnf08
# Cree consultorio_rnf08 vacía con createdb o con su gestor de PostgreSQL.
# Configure POSTGRES_{HOST,PORT,USER,PASSWORD} según el entorno de pruebas.
scripts/rnf08/ejecutar.sh
```

`RNF08_CHROMIUM` acepta alternativamente una ruta a un binario Chromium
headless shell compatible; Firefox usa el navegador instalado por Playwright.
`RNF08_OUTPUT` selecciona la carpeta del informe y capturas (predeterminada:
una carpeta temporal nueva). Los recursos de Swagger UI se cargan desde el
paquete sidecar local, sin cambiar los endpoints ni simular sus respuestas.

Valida inicio de sesión de Recepción y Caja, registro de paciente y receptor,
reserva y consulta por cédula, emisión y confirmación de comprobante, consulta
de resumen filtrado y exportación de un PDF cuyo texto incluye el comprobante
emitido. El JSON registra el commit comprobado, las versiones de navegador,
el tamaño de ventana medido y los resultados HTTP.
