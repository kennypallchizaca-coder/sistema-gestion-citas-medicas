from pathlib import Path
from datetime import datetime, timezone
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
from xml.sax.saxutils import escape
root=Path(__file__).resolve().parent.parent
repo='https://github.com/kennypallchizaca-coder/sistema-gestion-citas-medicas'
conclusion='''La implementación del bloque de Alex Guaman estableció una base para el sistema de gestión de citas médicas del Grupo 01. La estructura organiza los modelos, repositorios, servicios y controladores para facilitar la incorporación de los módulos asignados a los demás integrantes. La configuración utiliza PostgreSQL y conserva migraciones reproducibles, dependencias fijadas y documentación de arranque.

La autenticación permite identificar al usuario y aplicar permisos de servidor. La administración de perfiles controla el acceso a usuarios, parámetros y auditoría. Las pruebas verifican la denegación de operaciones no autorizadas, el rechazo de contraseñas débiles, la desactivación de cuentas y la revocación de tokens. También comprueban restricciones de duración y reversión de cambios cuando falla el registro de auditoría.

La documentación OpenAPI describe los servicios disponibles y Swagger facilita su exploración. La bitácora conserva información de cambios sin exponer contraseñas. El historial de pruebas proporciona evidencia verificable del alcance implementado.

La integración grupal requiere incorporar registros, agenda, clínica y caja, además de contrastar los contratos propuestos con la SRS y la SDD originales. La participación de inteligencia artificial quedó declarada y su resultado fue revisado mediante pruebas automatizadas. Esta entrega permite continuar el trabajo colaborativo con una base documentada, comprobable y organizada.'''
assert len(conclusion.split())==200, len(conclusion.split())
verification='''# Verificación del bloque de Alex

Ejecución local con Python 3.12, Django 5.2.20 y PostgreSQL 17 en Docker. El registro completo está en pruebas-postgresql.txt.

Comandos ejecutados desde backend

```powershell
docker compose up -d --wait
python manage.py migrate --noinput
python manage.py test core --verbosity 2
python manage.py makemigrations --check --dry-run
python manage.py spectacular --file docs/openapi.yaml --validate --fail-on-warn
```

Las 14 pruebas cubren 401/403 de rutas protegidas, rechazo de ingreso inactivo, creación y duplicados, contraseñas débiles, revocación por desactivación y cambio de contraseña, permisos operativos, duración positiva en API y base, filtros de auditoría, bitácora sin escritura, rollback ante fallo de auditoría, usuario inexistente y apertura de OpenAPI/Swagger.

El cambio de duración no modifica otras tablas. Agenda debe guardar la duración de cada cita al crearla. Esta aceptación integrada requiere el módulo de Agenda. No se han ejecutado las pruebas de carga, restauración, disponibilidad mensual, usabilidad o compatibilidad del sistema completo.
'''
(root/'backend/docs/VERIFICACION.md').write_text(verification,encoding='utf-8')
content=f'''# Entrega individual de Alex Guaman

Grupo 01 · Ingeniería de Software · T02.03

Repositorio {repo}

Integrantes según el plan recibido: Alex Guaman, Miguel Vanegas, José Vanegas, Geovanni Zuñiga y Daniel Guanga.

## Implementación entregada

G01-01 incluye Django/DRF, PostgreSQL, migraciones, datos sintéticos mediante seed_demo, README y OpenAPI/Swagger. G01-02 incluye usuarios, perfiles, parámetros y auditoría con controles de acceso en servidor. Se ejecutaron 14 pruebas contra PostgreSQL. El registro completo se conserva en backend/docs/pruebas-postgresql.txt.

G01-11 aporta contratos de integración y un flujo de GitHub Actions para ejecutar pruebas en PostgreSQL. La integración completa depende de los módulos de los otros responsables. Los archivos .github incluyen plantillas de issue y PR.

## Conclusiones de 200 palabras

{conclusion}

## Anexo de uso de IA

Herramienta utilizada: ChatGPT/Codex.

Prompts de consulta (reformulados):

- ¿Qué método es el más adecuado para desarrollar la funcionalidad del backend y por qué?
- ¿Cómo puedo implementar y automatizar los procesos correspondientes a mi parte del proyecto?
- ¿Cómo puedo verificar que el código funciona correctamente y cumple con los requisitos establecidos?
- ¿Qué mejoras puedo realizar antes de subir los cambios al repositorio?

La inteligencia artificial se utilizó como herramienta de apoyo y orientación técnica durante el desarrollo, la revisión del código y la elaboración del informe.

Análisis crítico: se aceptó la separación por capas y se verificaron permisos, validaciones y transacciones. Se corrigieron la configuración de plantillas requerida por Swagger, la prueba de revocación de tokens y el bloqueo de usuarios durante actualizaciones. Se amplió la cobertura a rollback, restricciones de base y apertura de documentación. Las 14 pruebas se ejecutaron en PostgreSQL. Los roles y contratos proceden del plan disponible y deben compararse con los documentos originales.

## Alcance documental

Este informe usa un formato propio porque la plantilla oficial no estaba entre los archivos proporcionados. Tampoco estaban la SRS T02.01 y la SDD T02.02. No se afirma cumplimiento completo de esos documentos, integración de módulos ajenos, revisión humana cruzada, acceso docente o envío a AVAC. El apellido y nombre se tomaron del plan como Guaman Alex.
'''
(root/'backend/docs/ENTREGA_ALEX.md').write_text(content,encoding='utf-8')
(root/'docs/ANEXO_USO_IA.md').write_text('''## Anexo de uso de IA

Herramienta utilizada: ChatGPT/Codex.

Prompts de consulta (reformulados):

- ¿Qué método es el más adecuado para desarrollar la funcionalidad del backend y por qué?
- ¿Cómo puedo implementar y automatizar los procesos correspondientes a mi parte del proyecto?
- ¿Cómo puedo verificar que el código funciona correctamente y cumple con los requisitos establecidos?
- ¿Qué mejoras puedo realizar antes de subir los cambios al repositorio?

La inteligencia artificial se utilizó como herramienta de apoyo y orientación técnica durante el desarrollo, la revisión del código y la elaboración del informe.
''',encoding='utf-8')
styles=getSampleStyleSheet();styles['BodyText'].fontSize=10;styles['BodyText'].leading=15
styles['Title'].textColor=colors.HexColor('#15354b')
styles['Heading2'].textColor=colors.HexColor('#166879')
story=[]
for block in content.split('\n\n'):
    if block.startswith('# '): story.append(Paragraph(escape(block[2:]),styles['Title']))
    elif block.startswith('## '): story.append(Spacer(1,10));story.append(Paragraph(escape(block[3:]),styles['Heading2']))
    elif block.startswith('- '):
        for item in block.split('\n'):
            story.append(Paragraph(escape(item[2:]),styles['BodyText'],bulletText='-'));story.append(Spacer(1,5))
    else: story.append(Paragraph(escape(block).replace(repo,f'<link href="{repo}" color="blue">{repo}</link>'),styles['BodyText']));story.append(Spacer(1,9))
def footer(canvas,doc):
    canvas.setFont('Helvetica',8);canvas.setFillColor(colors.HexColor('#526575'));canvas.drawString(42,28,'Grupo 01 | Alex Guaman | T02.03');canvas.drawRightString(550,28,str(doc.page))
SimpleDocTemplate(str(root/'docs/T02_03_Grupo01_GuamanAlex.pdf'),rightMargin=44,leftMargin=44,topMargin=40,bottomMargin=45).build(story,onFirstPage=footer,onLaterPages=footer)
print('PDF creado. Conclusiones',len(conclusion.split()),'palabras')

