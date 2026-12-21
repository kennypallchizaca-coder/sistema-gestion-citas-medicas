# Entrega individual de Daniel Guanga

Grupo 01 · Ingeniería de Software · Tarea T02.03 · Construcción de aplicación de software

## 1. Fecha

21 de diciembre de 2026.

## 2. Grupo base

Grupo 01.

## 3. Integrantes

| Apellidos y Nombres |
|---|
| Guaman Alex |
| Vanegas Miguel |
| Vanegas José |
| Zuñiga Geovanni |
| Guanga Daniel |

Este informe es individual y corresponde a Guanga Daniel, correo institucional dguangag@est.ups.edu.ec. Su parte es el módulo de caja, contabilidad y reportes (tareas G01-08 y G01-09, issues #8 y #9; RF02, RF17 a RF21, RF23 y RNF07). Los apellidos y nombres se tomaron del plan de trabajo del grupo.

## 8. Código Fuente

https://github.com/kennypallchizaca-coder/sistema-gestion-citas-medicas.git

Rama principal: main. El módulo está en backend/caja; la documentación de los endpoints se publica con Swagger en /api/docs/ y el contrato en backend/docs/openapi.yaml.

### Participación de Daniel Guanga en el repositorio

- Tareas: #8 (G01-08, caja y contabilidad) y #9 (G01-09, caja y reportes).
- Rama de trabajo: feature/caja. Commits propios, con su nombre y correo institucional: 13b6e3e (módulo caja), 4b3f647, e5a3f85 y 06396c7 (informe y evidencias).
- Integración: el módulo llegó a main mediante el PR #14 (merge commit) y conserva su autoría en el historial.
- Trabajo posterior de otro integrante (Alex Guaman) sobre el mismo módulo: commits 60a1e74 (egresos, reglas contables y reportes auditados), 4d368db (moneda configurada), 9e01339 (clasificación histórica de cuentas) y 806f4dd (reportes sobre una sola lectura contable). Este informe describe la entrega de Daniel y lo que se conserva de ella; no atribuye a Daniel esas ampliaciones.

### Correspondencia con la Figura 1

| Capa de la Figura 1 | Archivo del módulo caja |
|---|---|
| Modelo | backend/caja/models.py: CuentaContable, ReglaContable, Comprobante, DetalleComprobante, Movimiento, Asiento, LineaAsiento |
| Repositorio | backend/caja/repositories.py: consultas y escrituras con el ORM de Django |
| Servicio | backend/caja/services.py: reglas de negocio, transacciones, idempotencia, auditoría y reportes |
| Controlador | backend/caja/views.py, serializers.py y urls.py: endpoints bajo /api/caja/, validación de entradas y permisos |

### Verificación

El 21 de diciembre de 2026 se ejecutaron sobre main (commit 7a1b5e3) las pruebas del proyecto con PostgreSQL 17: 208 pruebas, todas aprobadas; makemigrations --check sin cambios y spectacular --validate --fail-on-warn sin advertencias. El módulo caja tiene 48 pruebas, entre ellas permisos 401 y 403, validaciones, restricciones de base de datos, idempotencia, reverso único y tres pruebas de concurrencia con hilos. Los registros anteriores de Daniel (75 pruebas el 19 de diciembre, antes de la integración) están en backend/docs/pruebas-caja-postgresql.txt.

Daniel probó además el flujo completo en Swagger con datos ficticios; las capturas están en el Anexo B. La matriz docs/TRAZABILIDAD_T02_03.md contrasta RF02, RF17 a RF21 y RF23 con la SRS y la SDD.

## 9. Conclusiones

El módulo de caja del Grupo 01 permite administrar el plan de cuentas, definir reglas contables, registrar cobros y emitir reportes. Se apoya en la seguridad, la auditoría y los registros de pacientes y receptores, y quedó integrado en la rama principal junto con agenda y clínica. Mantiene la separación entre controladores, servicios y repositorios, de modo que cada regla tiene un lugar identificable.

El comprobante nace como borrador y solo produce efectos al confirmarse. En una misma transacción se registran el movimiento de caja y un asiento cuadrado. La clave de idempotencia, el bloqueo de filas y las restricciones de PostgreSQL evitan duplicados ante solicitudes simultáneas. El reverso conserva el original y lo compensa con un asiento inverso; el libro diario, el resumen y el PDF respetan los filtros y separan los importes anulados del neto.

Después de esta primera entrega, otro integrante amplió el módulo con egresos, moneda configurada y reportes auditados, y las pruebas se actualizaron. Las pruebas automatizadas verifican permisos, validaciones, integridad y concurrencia, y Swagger permite explorar los servicios. Estos resultados no demuestran rendimiento, disponibilidad ni uso real. Además, la inteligencia artificial generó el código base; se revisó críticamente y se declara en el anexo.

## Anexo: Declaración de uso de Inteligencia Artificial (IA)

Herramienta utilizada: Claude Code (Anthropic), modelo Claude Sonnet 5.5.

Se utilizó IA en todo el desarrollo del módulo caja. La IA escribió el código base, las pruebas, la documentación y los borradores de este informe, incluida esta versión, redactada el 21 de diciembre de 2026 a partir del estado del repositorio. Daniel Guanga recorrió el módulo parte por parte, lo probó en Swagger, incorporó con su prueba la validación de la cuenta de ingreso, detectó el fallo 406 del PDF y revisó las conclusiones. Cada interacción siguiente declara la herramienta, el prompt, la respuesta y su revisión crítica de máximo 100 palabras. Los prompts están reformulados.

### Interacción 1

**Herramienta utilizada:** Claude Code (Anthropic), modelo Claude Sonnet 5.5

**Prompt:** "Revisa el proyecto de gestión de citas médicas, compréndelo y desarrolla la parte asignada a Daniel Guanga: caja, contabilidad y reportes."

**Respuesta obtenida:** La IA generó el módulo backend/caja (modelos, repositorios, servicios, vistas, serializadores, migración, semilla y pruebas). Fragmento generado: la confirmación del comprobante, tal como quedó en el commit 13b6e3e de backend/caja/services.py.

```python
@transaction.atomic
def confirmar_comprobante(actor,pk):
    comprobante=_bloqueado(pk)
    if comprobante.estado==Comprobante.Estado.CONFIRMADO: return obtener_comprobante(pk)
    if comprobante.estado==Comprobante.Estado.ANULADO: raise Conflicto('El comprobante está anulado.')
    detalles=repo.detalles(comprobante)
    reglas=repo.reglas_vigentes(comprobante.forma_pago,[d.concepto for d in detalles])
    faltan=sorted({d.concepto for d in detalles}-set(reglas))
    if faltan:
        raise ValidationError({'regla':f"No hay regla contable válida para {comprobante.forma_pago}: {', '.join(faltan)}."})
    lineas=[]
    for d in detalles:
        lineas.append({'cuenta':reglas[d.concepto].cuenta_debe,'debe':d.valor,'haber':CERO})
        lineas.append({'cuenta':reglas[d.concepto].cuenta_haber,'debe':CERO,'haber':d.valor})
    comprobante.estado=Comprobante.Estado.CONFIRMADO
    comprobante.fecha=timezone.localdate()
    comprobante.save(update_fields=['estado','fecha'])
    _registrar(actor,comprobante,Movimiento.Tipo.INGRESO,comprobante.fecha,f'Ingreso {comprobante.numero}',lineas)
    core_repo.audit(actor,'COMPROBANTE_CONFIRMADO','comprobante',comprobante.pk,{'total':str(comprobante.total)})
    return obtener_comprobante(pk)
```

**Revisión crítica:** Respeta las capas: la vista valida y autoriza, el servicio aplica reglas y transacción, el repositorio consulta el ORM. Maneja errores: 409 si el comprobante está anulado, 400 si falta una regla, rechazo de asientos descuadrados y repetición idempotente, con bloqueo de fila. La función no requirió cambios, pero una prueba sí: usaba force_authenticate(None) y fallaba sin la app de sesiones; se reemplazó. Alex la generalizó después para egresos. Los supuestos, como receptor obligatorio y reverso total, deben contrastarse con la SRS.

### Interacción 2

**Herramienta utilizada:** Claude Code (Anthropic), modelo Claude Sonnet 5.5

**Prompt:** "Desarrollemos parte por parte la parte de Daniel Guanga para comprenderla."

**Respuesta obtenida:** Una guía en cuatro partes: cuentas y reglas, comprobantes y confirmación, reverso, y reportes con PDF. Cada parte indicaba el código, qué probar en Swagger y el resultado esperado. No se cita un fragmento nuevo.

**Revisión crítica:** Cada parte se probó en Swagger con datos ficticios: paciente 201, comprobante 201, reenvío 200, confirmación, reverso, segundo reverso 409, resumen y PDF. Al comparar las predicciones con los resultados se corrigieron dos errores de comprensión: tras el reverso el libro diario suma 70.00, porque conserva el asiento original y el inverso, y el neto es 25.50, no 0, porque queda otro cobro confirmado.

### Interacción 3

**Herramienta utilizada:** Claude Code (Anthropic), modelo Claude Sonnet 5.5

**Prompt:** "¿Cómo sería el código de la validación de la regla contable?"

**Respuesta obtenida:** La IA propuso exigir que la cuenta del haber de una regla sea de tipo INGRESO y una prueba que la comprueba. El estudiante incorporó ambos fragmentos.

```python
# backend/caja/services.py, en guardar_regla
if regla.cuenta_haber.tipo!='INGRESO':
    raise ValidationError({'cuenta_haber_id':'La cuenta del haber debe ser de tipo INGRESO.'})

# backend/caja/tests.py
def test_haber_debe_ser_de_ingreso(self):
    self.client.force_authenticate(self.admin)
    debe=CuentaContable.objects.get(codigo='1.1.01')
    haber=CuentaContable.objects.get(codigo='1.1.02')
    response=self.client.post('/api/caja/reglas/',{'concepto':'OTRO','forma_pago':'EFECTIVO','descripcion':'x',
        'cuenta_debe_id':debe.pk,'cuenta_haber_id':haber.pk},format='json')
    self.assertEqual(response.status_code,400)
    self.assertIn('cuenta_haber_id',response.data)
```

**Revisión crítica:** Está en el servicio, no en la vista, y devuelve 400 con el campo afectado. La prueba cubre el caso rechazado. La primera versión solo controlaba el haber; Alex la generalizó después a debe y haber, para ingresos y egresos, en la función _validar_pareja_contable.

### Interacción 4

**Herramienta utilizada:** Claude Code (Anthropic), modelo Claude Sonnet 5.5

**Prompt:** "Swagger devuelve 406 al descargar GET /api/caja/comprobantes/pdf/ (se pegó la captura del error)."

**Respuesta obtenida:** La IA indicó que DRF negociaba el formato con la cabecera Accept: application/pdf de Swagger y propuso forzar la negociación en la vista, con una prueba que envía esa cabecera.

```python
# backend/caja/views.py, en ComprobantesPDF
def perform_content_negotiation(self,request,force=False):
    return super().perform_content_negotiation(request,force=True)
```

**Revisión crítica:** El fallo se detectó probando en Swagger. La corrección está en la vista, no mezcla capas y tiene su prueba. Fuerza la negociación, así que la cabecera Accept deja de filtrar; los errores siguen en JSON. Solo se comprobó con el cliente de pruebas de Django y con Swagger, no con otros clientes.

## Anexo B: Evidencia de las pruebas

Capturas tomadas por el estudiante al probar el módulo en su equipo (19 de diciembre de 2026) y al revisar el resultado en GitHub. Se ocultaron la cédula y la fecha de nacimiento.

1. Validación de la cuenta de ingreso incorporada en services.py (código propuesto por la IA).

![Validación de la cuenta de ingreso incorporada en services.py (código propuesto por la IA).](../../docs/evidencias_caja/01_validacion_cuenta_ingreso.png)

2. Prueba de esa validación incorporada en tests.py (código propuesto por la IA).

![Prueba de esa validación incorporada en tests.py (código propuesto por la IA).](../../docs/evidencias_caja/02_prueba_cuenta_ingreso.png)

3. Registro del paciente de la prueba: 201.

![Registro del paciente de la prueba: 201.](../../docs/evidencias_caja/03_paciente_201.png)

4. Registro del receptor: 201.

![Registro del receptor: 201.](../../docs/evidencias_caja/04_receptor_201.png)

5. Comprobante en borrador, total 20 + 15 = 35: 201.

![Comprobante en borrador, total 20 + 15 = 35: 201.](../../docs/evidencias_caja/05_comprobante_borrador_201.png)

6. Reenvío con la misma clave de idempotencia: 200 y el mismo comprobante.

![Reenvío con la misma clave de idempotencia: 200 y el mismo comprobante.](../../docs/evidencias_caja/06_reenvio_200.png)

7. Confirmación del comprobante.

![Confirmación del comprobante.](../../docs/evidencias_caja/07_confirmado_200.png)

8. Libro diario con debe y haber de 35.00.

![Libro diario con debe y haber de 35.00.](../../docs/evidencias_caja/08_libro_diario_35.png)

9. Reverso: el comprobante queda anulado.

![Reverso: el comprobante queda anulado.](../../docs/evidencias_caja/09_reverso_anulado.png)

10. Libro diario con el asiento original y el inverso: 70.00.

![Libro diario con el asiento original y el inverso: 70.00.](../../docs/evidencias_caja/10_libro_diario_70.png)

11. Segundo reverso rechazado: 409.

![Segundo reverso rechazado: 409.](../../docs/evidencias_caja/11_segundo_reverso_409.png)

12. Fallo detectado al descargar el PDF, antes de la corrección: 406.

![Fallo detectado al descargar el PDF, antes de la corrección: 406.](../../docs/evidencias_caja/12_pdf_error_406.png)

13. Resumen: ingresos 60.50, reversos 35.00 y neto 25.50.

![Resumen: ingresos 60.50, reversos 35.00 y neto 25.50.](../../docs/evidencias_caja/13_resumen_neto.png)

14. PDF de comprobantes descargado después de la corrección.

![PDF de comprobantes descargado después de la corrección.](../../docs/evidencias_caja/14_pdf_comprobantes.png)

15. Pruebas automáticas y validación de OpenAPI correctas en GitHub Actions.

![Pruebas automáticas y validación de OpenAPI correctas en GitHub Actions.](../../docs/evidencias_caja/15_github_actions.png)

## Alcance

Este informe no afirma cumplimiento completo de la SRS y la SDD, pruebas de carga, disponibilidad mensual, acceso docente ni envío a AVAC. Esas comprobaciones no se hicieron con el código del repositorio.

