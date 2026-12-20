from io import BytesIO
from zoneinfo import ZoneInfo
from xml.sax.saxutils import escape
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

def comprobantes_pdf(reporte,filtros):
    styles=getSampleStyleSheet(); celda=styles['BodyText']; celda.fontSize=8; celda.leading=10
    aplicados=', '.join(f'{k}: {v}' for k,v in filtros.items() if v) or 'ninguno'
    moneda=reporte['moneda']
    filas=[['Número','Fecha','Receptor','Paciente','Forma de pago','Estado',f'Total {moneda}']]
    for c in reporte['comprobantes']:
        filas.append([c.numero,(c.fecha.isoformat() if c.fecha else '—'),Paragraph(escape(f'{c.receptor_razon_social} ({c.receptor_identificacion})'),celda),
            Paragraph(escape(c.paciente_nombres),celda),c.forma_pago,c.estado,f'{c.total:.2f}'])
    tabla=Table(filas,colWidths=[70,58,200,160,90,72,66],repeatRows=1)
    tabla.setStyle(TableStyle([('FONTSIZE',(0,0),(-1,-1),8),('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),
        ('BACKGROUND',(0,0),(-1,0),colors.HexColor('#dbe7ee')),('GRID',(0,0),(-1,-1),0.4,colors.grey),
        ('VALIGN',(0,0),(-1,-1),'TOP'),('ALIGN',(-1,0),(-1,-1),'RIGHT')]))
    story=[Paragraph('Reporte de comprobantes',styles['Title']),
        Paragraph(escape(f'Filtros aplicados: {aplicados}'),celda),
        Paragraph(f'Generado: {timezone.localtime(timezone=ZoneInfo(reporte["zona"])):%Y-%m-%d %H:%M}',celda),Spacer(1,10),tabla,Spacer(1,10)]
    for etiqueta,clave in [('Total emitido','total_emitido'),('Total anulado','total_anulado'),('Total neto (sin anulados)','total_neto')]:
        story.append(Paragraph(f'{etiqueta}: {moneda} {reporte[clave]:.2f}',styles['Heading4']))
    salida=BytesIO()
    SimpleDocTemplate(salida,pagesize=landscape(A4),leftMargin=36,rightMargin=36,title='Reporte de comprobantes').build(story)
    return salida.getvalue()
