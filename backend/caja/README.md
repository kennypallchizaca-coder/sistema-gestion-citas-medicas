# Módulo caja

Responsable: Daniel Guanga. Issues [#8](https://github.com/kennypallchizaca-coder/sistema-gestion-citas-medicas/issues/8) (G01-08) y [#9](https://github.com/kennypallchizaca-coder/sistema-gestion-citas-medicas/issues/9) (G01-09).

Plan de cuentas, reglas contables, comprobantes, movimientos, asientos, reversos, libro diario, resumen y exportación PDF. Sigue las capas de `core` y `registros`: `views.py` → `services.py` (reglas, transacción y auditoría) → `repositories.py`.

Depende del módulo `registros` (pacientes y receptores).

## Arranque

Desde `backend/`, después de `migrate` y `seed_demo`:

```powershell
python -m pip install -r requirements.txt   # incluye reportlab
python manage.py seed_caja                  # cuentas y reglas ficticias
python manage.py test caja
```

## Requisitos cubiertos

| Requisito | Qué se implementa | Pruebas |
|---|---|---|
| RF02 | Plan de cuentas y reglas contables por concepto y forma de pago | `CuentaReglaTests` |
| RF17 | Comprobante en borrador con detalle, receptor del paciente y total calculado en el servidor | `ComprobanteTests` |
| RF18, RF19 | Al confirmar se crean movimiento de caja y asiento cuadrado | `ComprobanteTests` |
| RF20 | Un reverso por comprobante; el original se conserva | `ReversoTests` |
| RF21 | Libro diario y resumen con rango inclusivo | `ReporteTests` |
| RF23 | PDF de comprobantes con filtros y total neto sin anulados | `ReporteTests` |
| RNF01 | 401 sin sesión y 403 sin permiso | `PermisoTests` |
| RNF07 | Transacciones, restricciones en la base y concurrencia | `ComprobanteTests`, `ReversoTests`, `ConcurrenciaTests` |

## Flujo

1. `POST /api/caja/comprobantes/` crea un **BORRADOR**. No tiene efecto contable.
2. `POST /api/caja/comprobantes/{id}/confirmar/` busca una regla activa por cada concepto y la forma de pago, y crea movimiento y asiento en una sola transacción. Si falta una regla no se guarda nada.
3. `POST /api/caja/comprobantes/{id}/reverso/` crea el movimiento y el asiento inverso con las mismas cuentas del original, y marca el comprobante **ANULADO**.

```json
{"clave_idempotencia": "pago-001", "paciente_id": 1, "receptor_id": 1, "forma_pago": "EFECTIVO",
 "detalles": [{"concepto": "CONSULTA", "valor": "20.00"}, {"concepto": "PROCEDIMIENTO", "valor": "15.00"}]}
```

`clave_idempotencia` evita cobrar dos veces: repetirla con los mismos datos devuelve **200** con el comprobante existente; con otros datos, **409**. Repetir la confirmación devuelve **200** sin duplicar movimientos.

## Endpoints

Todos requieren `Authorization: Token <token>`. Sin token: **401**. Sin permiso: **403**.

| Método y ruta (`/api/caja/...`) | Roles | Respuestas |
|---|---|---|
| `GET cuentas/`, `GET cuentas/{id}/` | ADMIN, CASHIER | 200 · 404 |
| `POST cuentas/`, `PATCH cuentas/{id}/` | ADMIN | 201/200 · 400 · 404 |
| `GET reglas/` | ADMIN, CASHIER | 200 |
| `POST reglas/`, `PATCH reglas/{id}/` | ADMIN | 201/200 · 400 · 404 |
| `GET comprobantes/`, `GET comprobantes/{id}/` | ADMIN, CASHIER | 200 · 400 · 404 |
| `POST comprobantes/` | ADMIN, CASHIER | 201 · 200 · 400 · 409 |
| `POST comprobantes/{id}/confirmar/` | ADMIN, CASHIER | 200 · 400 · 404 · 409 (anulado) |
| `POST comprobantes/{id}/reverso/` | ADMIN, CASHIER | 200 · 400 · 404 · 409 (borrador o ya reversado) |
| `GET movimientos/` | ADMIN, CASHIER | 200 · 400 |
| `GET libro-diario/` | ADMIN, CASHIER | 200 · 400 |
| `GET resumen/` | ADMIN, CASHIER | 200 · 400 |
| `GET comprobantes/pdf/` | ADMIN, CASHIER | 200 (PDF) · 400 |

Filtros: `desde` y `hasta` (inclusivos) en comprobantes, movimientos, libro diario, resumen y PDF; `forma_pago` en comprobantes, movimientos, resumen y PDF; `estado` y `paciente_id` en comprobantes y PDF. Las listas están paginadas.

## Integridad

- Valores `Decimal` con dos decimales. El servidor comprueba que debe = haber = total antes de guardar.
- `movimiento_unico_por_tipo` impide un segundo ingreso o un segundo reverso del mismo comprobante.
- Confirmación y reverso bloquean la fila del comprobante (`select_for_update`).
- El comprobante copia los datos del paciente y del receptor, porque `registros` permite corregirlos después.
- Las cuentas y reglas no se borran: se desactivan.
- La cuenta del haber de una regla debe ser de tipo `INGRESO`.

## Supuestos pendientes de contrastar con la SRS y la SDD

La SRS y la SDD no están en el repositorio. Estas decisiones son una propuesta basada en el plan de trabajo y el backlog:

- El receptor es obligatorio y debe pertenecer al paciente (S3 y S4).
- La anulación de un comprobante se hace solo por reverso total, con motivo (S1). No hay reversos parciales.
- Solo se registran ingresos por comprobante; no hay egresos ni comprobantes ligados a una cita (Agenda aún no existe).
- Formas de pago: efectivo, transferencia y tarjeta. Moneda única USD, sin impuestos ni descuentos.
- El cajero puede reversar. Si la SRS exige autorización de un administrador, se cambia `AccesoCaja` en esa ruta.
- El número de comprobante (`CMP-000001`) es interno, no un comprobante tributario; puede tener saltos.

## Evidencia

Registro completo de la ejecución con PostgreSQL 17 en [pruebas-caja-postgresql.txt](../docs/pruebas-caja-postgresql.txt).
