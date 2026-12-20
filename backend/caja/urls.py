from django.urls import path
from . import views as v
urlpatterns=[
    path('cuentas/',v.Cuentas.as_view()),
    path('cuentas/<int:pk>/',v.CuentaDetalle.as_view()),
    path('reglas/',v.Reglas.as_view()),
    path('reglas/<int:pk>/',v.ReglaDetalle.as_view()),
    path('comprobantes/',v.Comprobantes.as_view()),
    path('comprobantes/pdf/',v.ComprobantesPDF.as_view()),
    path('comprobantes/<int:pk>/',v.ComprobanteDetalle.as_view()),
    path('comprobantes/<int:pk>/confirmar/',v.ComprobanteConfirmar.as_view()),
    path('comprobantes/<int:pk>/reverso/',v.ComprobanteReverso.as_view()),
    path('egresos/',v.Egresos.as_view()),
    path('egresos/<int:pk>/',v.EgresoDetalle.as_view()),
    path('egresos/<int:pk>/confirmar/',v.EgresoConfirmar.as_view()),
    path('egresos/<int:pk>/reverso/',v.EgresoReverso.as_view()),
    path('movimientos/',v.Movimientos.as_view()),
    path('libro-diario/',v.LibroDiario.as_view()),
    path('resumen/',v.Resumen.as_view()),
]
