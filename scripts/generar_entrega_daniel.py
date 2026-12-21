"""Genera el informe individual de Daniel Guanga (T02.03) con la estructura de la plantilla oficial.

Uso, desde la raíz del repositorio:
  python scripts/generar_entrega_daniel.py
      Escribe backend/docs/ENTREGA_DANIEL.md y docs/T02_03_Grupo01_GuangaDaniel.pdf con las secciones
      redactadas por el estudiante. No reproduce la plantilla del docente, porque el repositorio es público.
  python scripts/generar_entrega_daniel.py --plantilla RUTA_PLANTILLA.pdf --avac SALIDA.pdf
      Genera además el PDF para el AVAC: portada de la plantilla, enunciado (secciones 4 a 7), Figura 1 y rúbrica.
      Ese archivo no debe subirse al repositorio.
"""
import argparse, re
from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, Image, KeepTogether, Table, TableStyle, Preformatted
from reportlab.lib.utils import ImageReader
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors

root=Path(__file__).resolve().parent.parent
repo='https://github.com/kennypallchizaca-coder/sistema-gestion-citas-medicas'
NAVY='#0b1a45'

# ---------------------------------------------------------------- datos verificados el 21-dic-2026 sobre main (7a1b5e3)
PRUEBAS_TOTAL=208
PRUEBAS_CAJA=48

integrantes=['Guaman Alex','Vanegas Miguel','Vanegas José','Zuñiga Geovanni','Guanga Daniel']

conclusion='''El módulo de caja del Grupo 01 permite administrar el plan de cuentas, definir reglas contables, registrar cobros y emitir reportes. Se apoya en la seguridad, la auditoría y los registros de pacientes y receptores, y quedó integrado en la rama principal junto con agenda y clínica. Mantiene la separación entre controladores, servicios y repositorios, de modo que cada regla tiene un lugar identificable.

El comprobante nace como borrador y solo produce efectos al confirmarse. En una misma transacción se registran el movimiento de caja y un asiento cuadrado. La clave de idempotencia, el bloqueo de filas y las restricciones de PostgreSQL evitan duplicados ante solicitudes simultáneas. El reverso conserva el original y lo compensa con un asiento inverso; el libro diario, el resumen y el PDF respetan los filtros y separan los importes anulados del neto.

Después de esta primera entrega, otro integrante amplió el módulo con egresos, moneda configurada y reportes auditados, y las pruebas se actualizaron. Las pruebas automatizadas verifican permisos, validaciones, integridad y concurrencia, y Swagger permite explorar los servicios. Estos resultados no demuestran rendimiento, disponibilidad ni uso real. Además, la inteligencia artificial generó el código base; se revisó críticamente y se declara en el anexo.'''
assert len(conclusion.split())==200, f'Conclusiones: {len(conclusion.split())} palabras'

# ---------------------------------------------------------------- anexo de IA
HERRAMIENTA='Claude Code (Anthropic), modelo Claude Sonnet 5.5'
codigo_confirmar='''@transaction.atomic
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
    return obtener_comprobante(pk)'''
codigo_regla='''# backend/caja/services.py, en guardar_regla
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
    self.assertIn('cuenta_haber_id',response.data)'''
codigo_pdf='''# backend/caja/views.py, en ComprobantesPDF
def perform_content_negotiation(self,request,force=False):
    return super().perform_content_negotiation(request,force=True)'''

interacciones=[
 dict(prompt='Revisa el proyecto de gestión de citas médicas, compréndelo y desarrolla la parte asignada a Daniel Guanga: caja, contabilidad y reportes.',
  respuesta='La IA generó el módulo backend/caja (modelos, repositorios, servicios, vistas, serializadores, migración, semilla y pruebas). Fragmento generado: la confirmación del comprobante, tal como quedó en el commit 13b6e3e de backend/caja/services.py.',
  codigo=codigo_confirmar,
  revision='Respeta las capas: la vista valida y autoriza, el servicio aplica reglas y transacción, el repositorio consulta el ORM. Maneja errores: 409 si el comprobante está anulado, 400 si falta una regla, rechazo de asientos descuadrados y repetición idempotente, con bloqueo de fila. La función no requirió cambios, pero una prueba sí: usaba force_authenticate(None) y fallaba sin la app de sesiones; se reemplazó. Alex la generalizó después para egresos. Los supuestos, como receptor obligatorio y reverso total, deben contrastarse con la SRS.'),
 dict(prompt='Desarrollemos parte por parte la parte de Daniel Guanga para comprenderla.',
  respuesta='Una guía en cuatro partes: cuentas y reglas, comprobantes y confirmación, reverso, y reportes con PDF. Cada parte indicaba el código, qué probar en Swagger y el resultado esperado. No se cita un fragmento nuevo.',
  codigo=None,
  revision='Cada parte se probó en Swagger con datos ficticios: paciente 201, comprobante 201, reenvío 200, confirmación, reverso, segundo reverso 409, resumen y PDF. Al comparar las predicciones con los resultados se corrigieron dos errores de comprensión: tras el reverso el libro diario suma 70.00, porque conserva el asiento original y el inverso, y el neto es 25.50, no 0, porque queda otro cobro confirmado.'),
 dict(prompt='¿Cómo sería el código de la validación de la regla contable?',
  respuesta='La IA propuso exigir que la cuenta del haber de una regla sea de tipo INGRESO y una prueba que la comprueba. El estudiante incorporó ambos fragmentos.',
  codigo=codigo_regla,
  revision='Está en el servicio, no en la vista, y devuelve 400 con el campo afectado. La prueba cubre el caso rechazado. La primera versión solo controlaba el haber; Alex la generalizó después a debe y haber, para ingresos y egresos, en la función _validar_pareja_contable.'),
 dict(prompt='Swagger devuelve 406 al descargar GET /api/caja/comprobantes/pdf/ (se pegó la captura del error).',
  respuesta='La IA indicó que DRF negociaba el formato con la cabecera Accept: application/pdf de Swagger y propuso forzar la negociación en la vista, con una prueba que envía esa cabecera.',
  codigo=codigo_pdf,
  revision='El fallo se detectó probando en Swagger. La corrección está en la vista, no mezcla capas y tiene su prueba. Fuerza la negociación, así que la cabecera Accept deja de filtrar; los errores siguen en JSON. Solo se comprobó con el cliente de pruebas de Django y con Swagger, no con otros clientes.'),
]
for i,x in enumerate(interacciones,1):
    assert len(x['revision'].split())<=100, f'Revisión {i}: {len(x["revision"].split())} palabras'

evidencias=[
    ('01_validacion_cuenta_ingreso','Validación de la cuenta de ingreso incorporada en services.py (código propuesto por la IA).'),
    ('02_prueba_cuenta_ingreso','Prueba de esa validación incorporada en tests.py (código propuesto por la IA).'),
    ('03_paciente_201','Registro del paciente de la prueba: 201.'),
    ('04_receptor_201','Registro del receptor: 201.'),
    ('05_comprobante_borrador_201','Comprobante en borrador, total 20 + 15 = 35: 201.'),
    ('06_reenvio_200','Reenvío con la misma clave de idempotencia: 200 y el mismo comprobante.'),
    ('07_confirmado_200','Confirmación del comprobante.'),
    ('08_libro_diario_35','Libro diario con debe y haber de 35.00.'),
    ('09_reverso_anulado','Reverso: el comprobante queda anulado.'),
    ('10_libro_diario_70','Libro diario con el asiento original y el inverso: 70.00.'),
    ('11_segundo_reverso_409','Segundo reverso rechazado: 409.'),
    ('12_pdf_error_406','Fallo detectado al descargar el PDF, antes de la corrección: 406.'),
    ('13_resumen_neto','Resumen: ingresos 60.50, reversos 35.00 y neto 25.50.'),
    ('14_pdf_comprobantes','PDF de comprobantes descargado después de la corrección.'),
    ('15_github_actions','Pruebas automáticas y validación de OpenAPI correctas en GitHub Actions.'),
]
nota_evidencia='Capturas tomadas por el estudiante al probar el módulo en su equipo (19 de diciembre de 2026) y al revisar el resultado en GitHub. Se ocultaron la cédula y la fecha de nacimiento.'
carpeta=root/'docs/evidencias_caja'

capas=[['Capa de la Figura 1','Archivo del módulo caja'],
       ['Modelo','backend/caja/models.py: CuentaContable, ReglaContable, Comprobante, DetalleComprobante, Movimiento, Asiento, LineaAsiento'],
       ['Repositorio','backend/caja/repositories.py: consultas y escrituras con el ORM de Django'],
       ['Servicio','backend/caja/services.py: reglas de negocio, transacciones, idempotencia, auditoría y reportes'],
       ['Controlador','backend/caja/views.py, serializers.py y urls.py: endpoints bajo /api/caja/, validación de entradas y permisos']]

# ---------------------------------------------------------------- contenido (bloques)
def secciones(avac):
    b=[]
    b+=[('h1','1. Fecha'),('p','21 de diciembre de 2026.')]
    b+=[('h1','2. Grupo base'),('p','Grupo 01.')]
    b+=[('h1','3. Integrantes'),('tabla',[['Apellidos y Nombres']+[]]+[[n] for n in integrantes],'integrantes'),
        ('p','Este informe es individual y corresponde a Guanga Daniel, correo institucional dguangag@est.ups.edu.ec. Su parte es el módulo de caja, contabilidad y reportes (tareas G01-08 y G01-09, issues #8 y #9; RF02, RF17 a RF21, RF23 y RNF07). Los apellidos y nombres se tomaron del plan de trabajo del grupo.')]
    if avac: b+=[('plantilla','4-7')]
    b+=[('h1','8. Código Fuente'),
        ('p',f'{repo}.git'),
        ('p','Rama principal: main. El módulo está en backend/caja; la documentación de los endpoints se publica con Swagger en /api/docs/ y el contrato en backend/docs/openapi.yaml.'),
        ('h2','Participación de Daniel Guanga en el repositorio'),
        ('bullets',['Tareas: #8 (G01-08, caja y contabilidad) y #9 (G01-09, caja y reportes).',
          'Rama de trabajo: feature/caja. Commits propios, con su nombre y correo institucional: 13b6e3e (módulo caja), 4b3f647, e5a3f85 y 06396c7 (informe y evidencias).',
          'Integración: el módulo llegó a main mediante el PR #14 (merge commit) y conserva su autoría en el historial.',
          'Trabajo posterior de otro integrante (Alex Guaman) sobre el mismo módulo: commits 60a1e74 (egresos, reglas contables y reportes auditados), 4d368db (moneda configurada), 9e01339 (clasificación histórica de cuentas) y 806f4dd (reportes sobre una sola lectura contable). Este informe describe la entrega de Daniel y lo que se conserva de ella; no atribuye a Daniel esas ampliaciones.']),
        ('h2','Correspondencia con la Figura 1'),
        ('tabla',capas,'capas'),
        ('h2','Verificación'),
        ('p',f'El 21 de diciembre de 2026 se ejecutaron sobre main (commit 7a1b5e3) las pruebas del proyecto con PostgreSQL 17: 208 pruebas, todas aprobadas; makemigrations --check sin cambios y spectacular --validate --fail-on-warn sin advertencias. El módulo caja tiene {PRUEBAS_CAJA} pruebas, entre ellas permisos 401 y 403, validaciones, restricciones de base de datos, idempotencia, reverso único y tres pruebas de concurrencia con hilos. Los registros anteriores de Daniel (75 pruebas el 19 de diciembre, antes de la integración) están en backend/docs/pruebas-caja-postgresql.txt.'),
        ('p','Daniel probó además el flujo completo en Swagger con datos ficticios; las capturas están en el Anexo B. La matriz docs/TRAZABILIDAD_T02_03.md contrasta RF02, RF17 a RF21 y RF23 con la SRS y la SDD.')]
    b+=[('h1','9. Conclusiones'),('p',conclusion)]
    if avac: b+=[('plantilla','10')]
    b+=[('h1','Anexo: Declaración de uso de Inteligencia Artificial (IA)'),
        ('p',f'Herramienta utilizada: {HERRAMIENTA}.'),
        ('p','Se utilizó IA en todo el desarrollo del módulo caja. La IA escribió el código base, las pruebas, la documentación y los borradores de este informe, incluida esta versión, redactada el 21 de diciembre de 2026 a partir del estado del repositorio. Daniel Guanga recorrió el módulo parte por parte, lo probó en Swagger, incorporó con su prueba la validación de la cuenta de ingreso, detectó el fallo 406 del PDF y revisó las conclusiones. Cada interacción siguiente declara la herramienta, el prompt, la respuesta y su revisión crítica de máximo 100 palabras. Los prompts están reformulados.')]
    for i,x in enumerate(interacciones,1):
        b+=[('h2',f'Interacción {i}'),('kv','Herramienta utilizada',HERRAMIENTA),('kv','Prompt',f'"{x["prompt"]}"'),('kv','Respuesta obtenida',x['respuesta'])]
        if x['codigo']: b+=[('codigo',x['codigo'])]
        b+=[('kv','Revisión crítica',x['revision'])]
    b+=[('h1','Anexo B: Evidencia de las pruebas'),('p',nota_evidencia),('evidencias',)]
    b+=[('h1','Alcance'),('p','Este informe no afirma cumplimiento completo de la SRS y la SDD, pruebas de carga, disponibilidad mensual, acceso docente ni envío a AVAC. Esas comprobaciones no se hicieron con el código del repositorio.')]
    return b

# ---------------------------------------------------------------- markdown
def markdown(bloques):
    o=['# Entrega individual de Daniel Guanga','','Grupo 01 · Ingeniería de Software · Tarea T02.03 · Construcción de aplicación de software','']
    for x in bloques:
        t=x[0]
        if t=='h1': o+=[f'## {x[1]}','']
        elif t=='h2': o+=[f'### {x[1]}','']
        elif t=='p': o+=[x[1],'']
        elif t=='bullets': o+=[f'- {i}' for i in x[1]]+['']
        elif t=='tabla':
            f=x[1]; o+=['| '+' | '.join(f[0])+' |','|'+'---|'*len(f[0])]+['| '+' | '.join(r)+' |' for r in f[1:]]+['']
        elif t=='kv': o+=[f'**{x[1]}:** {x[2]}','']
        elif t=='codigo': o+=['```python',x[1],'```','']
        elif t=='evidencias':
            for n,(nombre,pie) in enumerate(evidencias,1): o+=[f'{n}. {pie}','',f'![{pie}](../../docs/evidencias_caja/{nombre}.png)','']
    return '\n'.join(o)

# ---------------------------------------------------------------- PDF
def estilos():
    s=getSampleStyleSheet()
    s['BodyText'].fontSize=10; s['BodyText'].leading=14.5
    d={'p':s['BodyText'],
       'h1':ParagraphStyle('h1',parent=s['Heading2'],textColor=colors.HexColor(NAVY),fontSize=13,spaceBefore=12,spaceAfter=6,keepWithNext=1),
       'h2':ParagraphStyle('h2',parent=s['Heading3'],fontName='Helvetica-Bold',textColor=colors.HexColor('#166879'),fontSize=11,spaceBefore=8,spaceAfter=4,keepWithNext=1),
       'titulo':ParagraphStyle('t',parent=s['Title'],textColor=colors.HexColor(NAVY),fontSize=20,alignment=0,spaceAfter=4),
       'peq':ParagraphStyle('peq',parent=s['BodyText'],fontSize=8.5,leading=11,textColor=colors.HexColor('#526575')),
       'n2':ParagraphStyle('n2',parent=s['BodyText'],leftIndent=14),
       'n3':ParagraphStyle('n3',parent=s['BodyText'],leftIndent=30),
       'celda':ParagraphStyle('celda',parent=s['BodyText'],fontSize=9,leading=12),
       'celdab':ParagraphStyle('celdab',parent=s['BodyText'],fontSize=9,leading=12,fontName='Helvetica-Bold'),
       'cod':ParagraphStyle('cod',fontName='Courier',fontSize=6.5,leading=8.3,backColor=colors.HexColor('#f2f5f8'),borderPadding=5,leftIndent=4)}
    return d

def tabla(filas,anchos,st,cab=True):
    datos=[[Paragraph(escape(str(c)),st['celdab'] if (cab and i==0) else st['celda']) for c in f] for i,f in enumerate(filas)]
    t=Table(datos,colWidths=anchos,repeatRows=1 if cab else 0)
    t.setStyle(TableStyle([('GRID',(0,0),(-1,-1),0.5,colors.HexColor('#9aa8b6')),('VALIGN',(0,0),(-1,-1),'TOP'),
        ('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e4eaf2')),('TOPPADDING',(0,0),(-1,-1),3),('BOTTOMPADDING',(0,0),(-1,-1),3)]))
    return t

def leer_plantilla(ruta):
    """Devuelve (enunciado 4-7 como lista de (nivel,texto), filas de la rúbrica, imagen PIL de la Figura 1)."""
    import pypdf, pypdfium2
    lector=pypdf.PdfReader(str(ruta))
    ruido=re.compile(r'^(Universidad Politécnica Salesiana|Material para uso académico|Carrera de Computación)')
    def lineas(i): return [l.strip() for l in lector.pages[i].extract_text().splitlines() if l.strip() and not ruido.match(l.strip()) and not re.fullmatch(r'\d',l.strip())]
    l2=lineas(1); ini=next(i for i,l in enumerate(l2) if l.startswith('4. Objetivos'))
    items=[]
    for l in l2[ini:]:
        m=re.match(r'^(\d+(?:\.\d+)*)\.?\s+(.*)',l)
        if m and (m.group(1).count('.')>0 or l.split()[0].endswith('.')): items.append([m.group(1).count('.')+1,l])
        elif items: items[-1][1]+=' '+l
    l4=lineas(3); ini=next(i for i,l in enumerate(l4) if l.startswith('10. Rúbrica')); fin=next(i for i,l in enumerate(l4) if l.startswith('Anexo'))
    filas=[['Criterios','No Presenta','Nivel Bajo','Nivel Medio','Nivel Alto']]; actual=''
    for l in l4[ini+2:fin]:
        if re.fullmatch(r'0 0\.3 0\.6 1',l): filas.append([actual.strip(),'0','0.3','0.6','1']); actual=''
        else: actual+=' '+l
    pagina=pypdfium2.PdfDocument(str(ruta))[2].render(scale=3).to_pil()
    w,h=pagina.size; figura=pagina.crop((int(w*.09),int(h*.13),int(w*.92),int(h*.675)))
    return items,filas,figura

def construir_pdf(bloques,salida,avac_info=None):
    st=estilos(); story=[]; ancho=507
    if avac_info is None: story+=[Paragraph('Entrega individual de Daniel Guanga',st['titulo']),Paragraph('Grupo 01 · Ingeniería de Software · Tarea T02.03 · Construcción de aplicación de software',st['peq']),Spacer(1,6)]
    else: story+=[Paragraph('Tarea T02.03 · Construcción de aplicación de software',st['titulo']),Spacer(1,4)]
    for x in bloques:
        t=x[0]
        if t in('h1','h2'): story.append(Paragraph(escape(x[1]),st[t]))
        elif t=='p':
            txt=escape(x[1]).replace(f'{repo}.git',f'<link href="{repo}" color="blue">{repo}.git</link>')
            for par in txt.split('\n\n'): story+=[Paragraph(par,st['p']),Spacer(1,6)]
        elif t=='bullets':
            for i in x[1]: story+=[Paragraph(escape(i),st['p'],bulletText='•'),Spacer(1,3)]
        elif t=='tabla':
            story+=[tabla(x[1],[ancho] if x[2]=='integrantes' else [110,397],st),Spacer(1,8)]
        elif t=='kv': story+=[Paragraph(f'<b>{escape(x[1])}:</b> {escape(x[2])}',st['p']),Spacer(1,4)]
        elif t=='codigo':
            story+=[Spacer(1,2),Preformatted(x[1],st['cod']),Spacer(1,8)]
            mayor=max(len(l) for l in x[1].splitlines()); assert mayor*0.6*6.5<=ancho-10, f'Línea de código demasiado larga ({mayor})'
        elif t=='evidencias':
            for n,(nombre,pie) in enumerate(evidencias,1):
                ruta=str(carpeta/f'{nombre}.png'); a,h=ImageReader(ruta).getSize(); e=min(ancho/a,290/h,1)
                story.append(KeepTogether([Paragraph(f'{n}. {escape(pie)}',st['p']),Spacer(1,3),Image(ruta,a*e,h*e),Spacer(1,12)]))
        elif t=='plantilla' and avac_info:
            items,filas,figura=avac_info
            if x[1]=='4-7':
                for nivel,texto in items:
                    story.append(Paragraph(f'<b>{escape(texto)}</b>' if nivel==1 else escape(texto),st['p'] if nivel==1 else st['n2'] if nivel==2 else st['n3'])); story.append(Spacer(1,3))
                import io; buf=io.BytesIO(); figura.save(buf,'PNG'); buf.seek(0)
                e=ancho/figura.size[0]
                story+=[Spacer(1,6),KeepTogether([Image(buf,figura.size[0]*e,figura.size[1]*e),Paragraph('Figura 1: Estructura ejemplo para un backend',st['peq'])]),Spacer(1,8)]
            else:
                story+=[Paragraph('10. Rúbrica de calificación',st['h1']),tabla(filas,[277,62,52,57,59],st),Spacer(1,8)]
    def pie(canvas,doc):
        canvas.setFont('Helvetica',8); canvas.setFillColor(colors.HexColor('#526575'))
        canvas.drawString(44,28,'Universidad Politécnica Salesiana | Grupo 01 | Guanga Daniel | T02.03'); canvas.drawRightString(551,28,str(doc.page))
        if avac_info: canvas.drawString(44,810,'Carrera de Computación | Ingeniería de Software')
    SimpleDocTemplate(str(salida),rightMargin=44,leftMargin=44,topMargin=48,bottomMargin=45,pagesize=(595.32,841.92),
        title='T02.03 Grupo 01 - Guanga Daniel',author='Daniel Guanga').build(story,onFirstPage=pie,onLaterPages=pie)

if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('--plantilla'); ap.add_argument('--avac')
    a=ap.parse_args()
    publico=secciones(False)
    (root/'backend/docs/ENTREGA_DANIEL.md').write_text(markdown(publico)+'\n',encoding='utf-8',newline='\n')
    construir_pdf(publico,root/'docs/T02_03_Grupo01_GuangaDaniel.pdf')
    print('Repositorio: ENTREGA_DANIEL.md y PDF generados. Conclusiones: 200 palabras.')
    if a.plantilla and a.avac:
        import pypdf, io
        info=leer_plantilla(a.plantilla); tmp=Path(a.avac).with_suffix('.cuerpo.pdf')
        construir_pdf(secciones(True),tmp,info)
        w=pypdf.PdfWriter(); w.add_page(pypdf.PdfReader(a.plantilla).pages[0])
        for p in pypdf.PdfReader(str(tmp)).pages: w.add_page(p)
        w.add_metadata({'/Title':'T02.03 Grupo 01 - Guanga Daniel','/Author':'Daniel Guanga'})
        with open(a.avac,'wb') as f: w.write(f)
        tmp.unlink(); print('PDF para el AVAC:',a.avac,'páginas',len(pypdf.PdfReader(a.avac).pages))
