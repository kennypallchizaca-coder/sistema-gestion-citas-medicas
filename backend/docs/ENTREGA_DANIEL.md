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

Este informe es individual: soy Daniel Guanga (dguangag@est.ups.edu.ec) y mi parte es el módulo de caja, contabilidad y reportes (tareas G01-08 y G01-09, issues #8 y #9; RF02, RF17 a RF21, RF23 y RNF07). Escribí los apellidos y nombres como constan en el plan de trabajo del grupo.

## 8. Código Fuente

https://github.com/kennypallchizaca-coder/sistema-gestion-citas-medicas.git

Rama principal: main. El módulo está en backend/caja; Swagger documenta los endpoints en /api/docs/ y el contrato está en backend/docs/openapi.yaml.

### Mi participación en el repositorio

- Mis tareas: #8 (G01-08, caja y contabilidad) y #9 (G01-09, caja y reportes).
- Trabajé en la rama feature/caja. Mis commits, con mi nombre y mi correo institucional: 13b6e3e (módulo caja) y 4b3f647, e5a3f85 y 06396c7 (informe y evidencias).
- El módulo llegó a main con el PR #14 (merge commit) y mi autoría sigue en el historial.
- Después, Alex Guaman siguió trabajando sobre el mismo módulo: 60a1e74 (egresos, reglas contables y reportes auditados), 4d368db (moneda configurada), 9e01339 (clasificación histórica de cuentas) y 806f4dd (reportes sobre una sola lectura contable). Este informe cuenta mi entrega y lo que se conserva de ella; esas ampliaciones son de Alex.

### Correspondencia con la Figura 1

| Capa de la Figura 1 | Archivo del módulo caja |
|---|---|
| Modelo | backend/caja/models.py: CuentaContable, ReglaContable, Comprobante, DetalleComprobante, Movimiento, Asiento, LineaAsiento |
| Repositorio | backend/caja/repositories.py: consultas y escrituras con el ORM de Django |
| Servicio | backend/caja/services.py: reglas de negocio, transacciones, idempotencia, auditoría y reportes |
| Controlador | backend/caja/views.py, serializers.py y urls.py: endpoints bajo /api/caja/, validación de entradas y permisos |

### Verificación

El 21 de diciembre de 2026 se ejecutaron las pruebas del proyecto sobre main (commit 7a1b5e3) con PostgreSQL 17: 208 pruebas aprobadas, y migraciones y OpenAPI sin avisos. Caja tiene 48, que cubren permisos 401 y 403, validaciones, restricciones de base de datos, idempotencia, reverso único y tres pruebas de concurrencia con hilos. Mi registro anterior, del 19 de diciembre y antes de integrar (75 pruebas), está en backend/docs/pruebas-caja-postgresql.txt.

Además probé el flujo completo en Swagger con datos ficticios; las capturas están en el Anexo B. La matriz docs/TRAZABILIDAD_T02_03.md compara RF02, RF17 a RF21 y RF23 con la SRS y la SDD.

## 9. Conclusiones

Con esta tarea construí el módulo de caja del consultorio: el plan de cuentas, las reglas contables, los cobros y los reportes. Se apoya en lo que hicieron mis compañeros en seguridad y registros, y ya está en la rama principal junto con agenda y clínica. Lo más útil fue separar controladores, servicios y repositorios, porque así sé dónde está cada regla y dónde corregir cuando algo falla en un cobro.

Un comprobante empieza como borrador y no cambia nada hasta confirmarlo. Al confirmar, el movimiento de caja y el asiento cuadrado se guardan juntos en una transacción. La clave de idempotencia, el bloqueo de filas y las restricciones de PostgreSQL evitan cobros duplicados aunque lleguen solicitudes simultáneas. El reverso no borra el original: lo compensa con un asiento inverso, y los reportes separan lo anulado del neto.

Después de mi entrega, Alex amplió el módulo con egresos, moneda configurada y reportes auditados. Las pruebas automáticas revisan permisos, validaciones, integridad y concurrencia, y Swagger permite probar los servicios. Eso no demuestra rendimiento, disponibilidad ni uso real. La inteligencia artificial escribió el código base; yo lo recorrí y lo probé paso a paso en Swagger, y lo declaro en el anexo.

## Anexo: Declaración de uso de Inteligencia Artificial (IA)

Herramienta utilizada: Claude Code (Anthropic), modelo Claude Sonnet 5.5.

Usé IA durante todo el desarrollo del módulo. La IA escribió el código base, las pruebas, la documentación y los borradores de este informe, incluida esta versión, redactada el 21 de diciembre de 2026 a partir del estado del repositorio. Yo recorrí el módulo parte por parte, lo probé en Swagger, incorporé con su prueba la validación de la cuenta de ingreso, encontré el fallo 406 del PDF y revisé las conclusiones. Cada interacción indica la herramienta, el prompt, la respuesta y mi revisión crítica, de máximo 100 palabras. Los prompts están reformulados.

### Interacción 1

**Herramienta utilizada:** Claude Code (Anthropic), modelo Claude Sonnet 5.5

**Prompt:** "Revisa el proyecto de gestión de citas médicas, compréndelo y desarrolla la parte asignada a Daniel Guanga: caja, contabilidad y reportes."

**Respuesta obtenida:** La IA generó el módulo backend/caja completo: modelos, repositorios, servicios, vistas, serializadores, migración, semilla y pruebas. El fragmento que analizo es la confirmación del comprobante, tal como quedó en el commit 13b6e3e de backend/caja/services.py.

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

**Revisión crítica:** Sí respeta las capas: la vista valida y autoriza, el servicio aplica las reglas dentro de una transacción y solo el repositorio toca el ORM. También maneja errores: 409 si el comprobante está anulado, 400 si falta una regla y rechazo de asientos descuadrados; confirmar dos veces no duplica nada. La función no necesitó cambios, pero una prueba generada con ella sí: fallaba al usar force_authenticate(None) y se reemplazó. Más adelante Alex la generalizó para egresos.

### Interacción 2

**Herramienta utilizada:** Claude Code (Anthropic), modelo Claude Sonnet 5.5

**Prompt:** "Desarrollemos parte por parte la parte de Daniel Guanga para comprenderla."

**Respuesta obtenida:** Una guía en cuatro partes: cuentas y reglas, comprobantes y confirmación, reverso, y reportes con PDF. Cada parte traía el código, qué probar en Swagger y qué resultado esperar. Aquí no hay un fragmento nuevo.

**Revisión crítica:** Probé cada parte en Swagger con datos ficticios: paciente 201, comprobante 201, reenvío 200, confirmación, reverso, segundo reverso 409, resumen y PDF. Antes de cada paso predije el resultado y me equivoqué en dos: tras el reverso el libro diario suma 70.00, porque guarda el asiento original y el inverso, y el neto es 25.50 y no 0, porque queda otro cobro confirmado.

### Interacción 3

**Herramienta utilizada:** Claude Code (Anthropic), modelo Claude Sonnet 5.5

**Prompt:** "¿Cómo sería el código de la validación de la regla contable?"

**Respuesta obtenida:** La IA propuso exigir que la cuenta del haber de una regla sea de tipo INGRESO, junto con una prueba. Incorporé yo mismo ambos fragmentos al proyecto.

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

**Revisión crítica:** Está en el servicio, no en la vista, y responde 400 indicando el campo con el problema. La prueba cubre el caso rechazado. Esta primera versión solo controlaba el haber; Alex la generalizó después a debe y haber, para ingresos y egresos, en la función _validar_pareja_contable.

### Interacción 4

**Herramienta utilizada:** Claude Code (Anthropic), modelo Claude Sonnet 5.5

**Prompt:** "Swagger me devuelve 406 al descargar GET /api/caja/comprobantes/pdf/ (adjunté la captura del error)."

**Respuesta obtenida:** La IA explicó que Django REST Framework negociaba el formato con la cabecera Accept: application/pdf que envía Swagger, y propuso forzar la negociación en la vista, con una prueba que envía esa cabecera.

```python
# backend/caja/views.py, en ComprobantesPDF
def perform_content_negotiation(self,request,force=False):
    return super().perform_content_negotiation(request,force=True)
```

**Revisión crítica:** Encontré el fallo al probar en Swagger. La corrección está en la vista, no mezcla capas y tiene su prueba. Como fuerza la negociación, la cabecera Accept ya no filtra; los errores siguen en JSON. Solo la comprobé con el cliente de pruebas de Django y con Swagger, no con otros clientes.

## Anexo B: Evidencia de las pruebas

Capturas que tomé al probar el módulo en mi equipo (19 de diciembre de 2026) y al revisar el resultado en GitHub. Se ocultaron la cédula y la fecha de nacimiento.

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

Este informe no afirma el cumplimiento completo de la SRS y la SDD, ni pruebas de carga, disponibilidad mensual, acceso docente o envío a AVAC: eso no se comprobó con el código del repositorio.

