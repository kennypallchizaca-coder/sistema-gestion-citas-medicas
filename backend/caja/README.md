# Caja y contabilidad

Este módulo administra el plan de cuentas, reglas, comprobantes de ingreso, egresos, movimientos, asientos y reportes. La API delega las validaciones de negocio a los servicios y el acceso a PostgreSQL a los repositorios. Los comprobantes de ingreso conservan vínculos con el paciente y su receptor en Registros.

## Puesta en marcha

Desde `backend/`, con el entorno configurado:

```shell
python manage.py migrate
python manage.py seed_caja --con-egresos
python manage.py test caja
```

La semilla genera solo cuentas y reglas de demostración. No crea cobros, egresos ni asientos.

## Operaciones

- **Ingreso:** `POST /api/caja/comprobantes/`. Envía `paciente_id`, `receptor_id`, `clave_idempotencia`, `forma_pago` y `detalles`. Un detalle usa `concepto`, `cantidad` y `precio_unitario`; el servidor calcula su importe. El formato anterior, que solo envía `valor`, se interpreta como cantidad 1.
- **Egreso:** `POST /api/caja/egresos/`. No requiere un paciente; recibe `beneficiario`, `clave_idempotencia`, `forma_pago` y `detalles`. Con las reglas de demostración se puede usar el concepto `MATERIALES` en efectivo o transferencia.
- **Confirmación:** `POST …/{id}/confirmar/`. Un borrador no tiene efecto contable. La confirmación crea el movimiento y un asiento balanceado en una transacción; repetirla no duplica el asiento. Si falta una regla activa no cambia el estado.
- **Reverso:** `POST …/{id}/reverso/` con `motivo`. Solo se permite sobre una operación confirmada. Crea un asiento inverso con las cuentas originales y conserva el original. Un segundo reverso devuelve 409.
- **Idempotencia:** al repetir una clave de creación con la misma operación y contenido, se devuelve el registro existente (200). Los cambios de contenido o tipo con la misma clave devuelven 409.

## Plan de cuentas y accesos

Una cuenta no se desactiva ni cambia de tipo si está referida por una regla activa. Tampoco cambia de tipo si ya se utilizó en un asiento. Las reglas se distinguen por tipo, concepto y forma de pago. Una regla de ingreso carga el activo y abona ingresos; una regla de egreso carga un gasto y abona el activo utilizado para pagar. No se borran cuentas ni reglas.

Todos los endpoints requieren token. `ADMIN` administra cuentas y reglas; `ADMIN` y `CASHIER` operan Caja; `ACCOUNTING` consulta sin emitir, confirmar ni reversar. Los números `CMP-…` y `EGR-…` son internos y no constituyen comprobantes tributarios.

## Reportes

- `GET /api/caja/libro-diario/`: fecha, cuentas, debe, haber y asiento original de cada reverso.
- `GET /api/caja/resumen/`: ingresos, egresos y reversos por forma de pago. Neto = ingresos − reversos de ingresos − egresos + reversos de egresos.
- `GET /api/caja/comprobantes/pdf/`: mismas filas que el listado de comprobantes de ingreso con los filtros aplicados, sin paginación. Los borradores no cuentan como emitidos; los anulados no cuentan en el total neto. El evento de exportación registra actor, filtros no identificadores y cantidad de filas.
- Consulte `/api/docs/` para el contrato de filtros por endpoint. Los rangos de fechas son inclusivos.

## Trazabilidad

Trabajo original: Daniel Guanga, [#8](https://github.com/kennypallchizaca-coder/sistema-gestion-citas-medicas/issues/8) y [#9](https://github.com/kennypallchizaca-coder/sistema-gestion-citas-medicas/issues/9). Las pruebas de aceptación actuales están en `tests.py`, y el mapeo global al enunciado se documenta en [Trazabilidad T02.03](../../docs/TRAZABILIDAD_T02_03.md).

La moneda del consultorio se configura antes de la primera operación (USD por defecto). Los totales no convierten ni reinterpretan importes históricos.
