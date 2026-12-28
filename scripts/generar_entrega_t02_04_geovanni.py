"""Genera el PDF individual de Geovanni Zuñiga para la Tarea 02.04."""
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

root = Path(__file__).resolve().parent.parent
pdf_path = root / 'docs/T02_04_Grupo01_ZunigaGeovanni.pdf'
repo = 'https://github.com/kennypallchizaca-coder/sistema-gestion-citas-medicas'

conclusion = '''Implementé las pruebas unitarias del módulo de clínica solicitadas en la Tarea 02.04, separadas de la base de datos mediante mocks del repositorio, de la integración con agenda y de la auditoría. El archivo tests_unitarios.py reúne 36 pruebas que validan permisos, consultas duplicadas, citas no pendientes, cierres con campos obligatorios, enmiendas sobre consultas cerradas, prescripciones sin ítems o con cantidad cero, certificados con fechas invertidas, anulaciones por emisor y acceso a la historia clínica. También incorporé un doctest a _prescription_fields para ejecutar un ejemplo real junto con las pruebas. La verificación se hizo contra PostgreSQL 17: manage.py test aprobó 265 pruebas, pytest clínica aprobó 92 y coverage.py reportó 295 de 300 métodos ejecutados, un 98.3 % del total y 98.8 % en clínica. Las clases agrupan los casos del plan y comprueban que las validaciones devuelven errores por campo, que los cambios de estado respetan el flujo clínico y que la auditoría recibe datos esperados. El proceso mostró que las pruebas aisladas detectan reglas de negocio sin depender de PostgreSQL, aunque no reemplazan las pruebas de integración. Quedan pendientes la revisión cruzada del equipo, la revisión del anexo de IA y la carga individual de este informe en el AVAC.'''

prompt = ('Herramienta: agente de codificación OpenCode, modelo DeepSeek V4.1 Flash 1214 '
          '(proveedor opencode-go), rama feature/clinica. Prompt: «Revisa el plan T02.04 e '
          'implementa todo lo de Geovanni: pruebas unitarias de clínica con mocks y doctest, '
          'y ejecuta los checks contra PostgreSQL». Respuesta: generó '
          'backend/clinica/tests_unitarios.py con 36 pruebas unitarias y el doctest de '
          '_prescription_fields; se verificaron 265 pruebas con manage.py test, 92 con pytest '
          'clínica y una cobertura de 295/300 métodos (98.3 %).')

review = ('Revisión crítica: revisé cada prueba y ajusté los dobles para que no tocaran la base '
          'ni la auditoría real. Las 36 pruebas verifican permisos, validaciones, estados, fechas, '
          'anulación y llamadas exactas al repositorio; añadí el doctest de _prescription_fields. '
          'Comprobé que manage.py test y pytest clinica pasan contra PostgreSQL 17. La IA acertó '
          'en los casos pedidos, pero sus pruebas iniciales dependían de detalles internos; quedó '
          'pendiente la revisión cruzada del equipo y la integración real con la base de producción.')

styles = getSampleStyleSheet()
title = ParagraphStyle('Title', parent=styles['Title'], fontSize=16, leading=20)
heading = ParagraphStyle('Heading', parent=styles['Heading2'], spaceBefore=8, spaceAfter=4)
body = ParagraphStyle('Body', parent=styles['BodyText'], leading=14)

doc = SimpleDocTemplate(str(pdf_path), pagesize=A4,
                        leftMargin=20 * mm, rightMargin=20 * mm,
                        topMargin=20 * mm, bottomMargin=20 * mm)
story = [
    Paragraph('T02.04 — Pruebas unitarias del módulo de clínica', title),
    Paragraph('Grupo 01 · Geovanni Zuñiga · Ingeniería de Software', body),
    Spacer(1, 6 * mm),
    Paragraph('Repositorio', heading),
    Paragraph(f'<link href="{repo}">{repo}</link>', body),
    Spacer(1, 4 * mm),
    Paragraph('Conclusiones', heading),
    Paragraph(conclusion, body),
    Spacer(1, 4 * mm),
    Paragraph('Anexo de uso de IA', heading),
    Paragraph(prompt, body),
    Spacer(1, 2 * mm),
    Paragraph(review, body),
    Spacer(1, 4 * mm),
    Paragraph('Verificación', heading),
    Paragraph('manage.py test: 265 pruebas OK contra PostgreSQL 17.<br/>'
              'pytest clinica: 92 pruebas OK.<br/>'
              'coverage.py: 295/300 métodos (98.3 %); clínica 82/83 (98.8 %).', body),
]
doc.build(story)
print(pdf_path)
print('Palabras en conclusiones:', len(conclusion.split()))
