from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors

root=Path(__file__).resolve().parent.parent
repo='https://github.com/kennypallchizaca-coder/sistema-gestion-citas-medicas'

conclusion='''El módulo de caja del Grupo 01 permite administrar un plan de cuentas, definir reglas contables y registrar los cobros del consultorio. Se construyó sobre la infraestructura, la seguridad y el módulo de registros, respetando la separación entre controladores, servicios y repositorios para mantener un proyecto coherente, ordenado y fácil de revisar.

El comprobante se crea como borrador y solo produce efectos al confirmarse. En una misma transacción se generan el movimiento de caja y un asiento cuadrado a dos decimales. La clave de idempotencia, el bloqueo de filas y las restricciones de PostgreSQL evitan cobros o movimientos duplicados, incluso ante solicitudes simultáneas. Sin una regla válida no quedan registros parciales.

El reverso conserva el comprobante original y lo compensa con un asiento inverso. El libro diario, el resumen y la exportación PDF respetan los filtros solicitados y distinguen los importes anulados del total neto.

Las pruebas automatizadas verifican permisos, validaciones, integridad, concurrencia y reportes, y los servicios quedan descritos en OpenAPI para probarlos desde Swagger. Quedan pendientes contrastar los supuestos con la SRS y la SDD originales, integrar agenda y clínica, y medir los requisitos de rendimiento. El desarrollo contó con asistencia de inteligencia artificial, declarada en el anexo.'''

analisis='''Se respetó la separación por capas. Las entradas se validan en serializers y las reglas en servicios, respaldadas por restricciones de PostgreSQL. Se añadió la exigencia de una cuenta de ingreso en el haber, con su prueba. Al probar desde Swagger, la descarga del PDF respondía 406; se corrigió y se cubrió con otra prueba. El receptor obligatorio, el reverso total y las formas de pago son supuestos que deben contrastarse con la SRS y la SDD.'''

assert len(conclusion.split())==200, f'Conclusiones: {len(conclusion.split())} palabras'
assert len(analisis.split())<=100, f'Análisis: {len(analisis.split())} palabras'

content=f'''# Entrega individual de Daniel Guanga

Grupo 01 · Ingeniería de Software · T02.03

Correo institucional dguangag@est.ups.edu.ec

Repositorio {repo}

Rama de trabajo feature/caja

Integrantes según el plan recibido: Alex Guaman, Miguel Vanegas, José Vanegas, Geovanni Zuñiga y Daniel Guanga.

## Implementación entregada

G01-08 (RF02, RF17–RF19, RNF07): plan de cuentas, reglas contables, comprobantes, movimientos de caja y asientos. El comprobante de ejemplo USD 20 + 15 suma 35.

G01-09 (RF20, RF21, RF23): reverso único, libro diario, resumen y exportación PDF.

El código está en backend/caja e incluye migración, datos ficticios mediante seed_caja, pruebas y documentación de endpoints. Se ejecutaron 75 pruebas del proyecto contra PostgreSQL 17, 32 de ellas del módulo caja. El registro completo está en backend/docs/pruebas-caja-postgresql.txt.

## Conclusiones de 200 palabras

{conclusion}

## Anexo de uso de IA

Herramienta utilizada: Claude Code (Anthropic), modelo Claude Sonnet 5.5. Fecha: 19 de diciembre de 2026.

Parte de la tarea: G01-08 y G01-09; backend/caja, configuración, OpenAPI e informe.

Prompts (reformulados):

- Revisa el proyecto de gestión de citas médicas, compréndelo y desarrolla la parte asignada a Daniel Guanga: caja, contabilidad y reportes.
- Desarrollemos parte por parte la parte de Daniel Guanga para comprenderla.
- ¿Cómo sería el código de la validación de la regla contable?

Trabajo conjunto entre el estudiante y el asistente. La inteligencia artificial generó el código base, las pruebas, la documentación y el borrador de este informe. Después el estudiante recorrió el módulo parte por parte con su guía: incorporó la validación de la cuenta de ingreso y su prueba con el código propuesto por la IA, probó en Swagger el cobro, el reverso, el resumen y el PDF, y detectó un fallo en la descarga del PDF, que la IA corrigió.

Análisis crítico: {analisis}

## Alcance documental

Este informe usa un formato propio porque la plantilla oficial no estaba en el repositorio. Tampoco estaban la SRS T02.01 y la SDD T02.02. No se afirma cumplimiento completo de esos documentos, integración de agenda y clínica, revisión humana cruzada, pruebas de carga, acceso docente ni envío a AVAC.
'''
(root/'backend/docs/ENTREGA_DANIEL.md').write_text(content,encoding='utf-8',newline='\n')

styles=getSampleStyleSheet(); styles['BodyText'].fontSize=10; styles['BodyText'].leading=15
styles['Title'].textColor=colors.HexColor('#15354b')
styles['Heading2'].textColor=colors.HexColor('#166879')
story=[]
for block in content.strip().split('\n\n'):
    if block.startswith('# '): story.append(Paragraph(escape(block[2:]),styles['Title']))
    elif block.startswith('## '): story.append(Spacer(1,10)); story.append(Paragraph(escape(block[3:]),styles['Heading2']))
    elif block.startswith('- '):
        for item in block.split('\n'):
            story.append(Paragraph(escape(item[2:]),styles['BodyText'],bulletText='-')); story.append(Spacer(1,5))
    else:
        story.append(Paragraph(escape(block).replace(repo,f'<link href="{repo}" color="blue">{repo}</link>'),styles['BodyText'])); story.append(Spacer(1,9))

def footer(canvas,doc):
    canvas.setFont('Helvetica',8); canvas.setFillColor(colors.HexColor('#526575'))
    canvas.drawString(42,28,'Grupo 01 | Daniel Guanga | T02.03'); canvas.drawRightString(550,28,str(doc.page))

SimpleDocTemplate(str(root/'docs/T02_03_Grupo01_GuangaDaniel.pdf'),rightMargin=44,leftMargin=44,topMargin=40,bottomMargin=45,
    title='T02.03 Grupo 01 - Daniel Guanga',author='Daniel Guanga').build(story,onFirstPage=footer,onLaterPages=footer)
print('PDF creado. Conclusiones',len(conclusion.split()),'palabras; análisis',len(analisis.split()),'palabras')
