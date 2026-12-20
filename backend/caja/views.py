from django.http import HttpResponse
from rest_framework import generics
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import BasePermission, SAFE_METHODS
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from . import services, pdf, serializers as s
from .models import TipoOperacion

def _rol(user): return 'ADMIN' if user.is_superuser else getattr(getattr(user,'profile',None),'role',None)

class _PorRol(BasePermission):
    lectura=(); escritura=()
    def has_permission(self,request,view):
        user=request.user
        if not (user and user.is_authenticated and user.is_active): return False
        return _rol(user) in (self.lectura if request.method in SAFE_METHODS else self.escritura)
# El plan de cuentas y las reglas los administra ADMIN; caja solo los consulta.
class AccesoContabilidad(_PorRol):
    lectura=('ADMIN','CASHIER','ACCOUNTING'); escritura=('ADMIN',)
class AccesoCaja(_PorRol):
    lectura=('ADMIN','CASHIER','ACCOUNTING'); escritura=('ADMIN','CASHIER')

def _validar(serializer,data,partial=False):
    entrada=serializer(data=data,partial=partial); entrada.is_valid(raise_exception=True)
    return dict(entrada.validated_data)

# Plan de cuentas y reglas (RF02)
class Cuentas(generics.ListAPIView):
    permission_classes=[AccesoContabilidad]
    serializer_class=s.CuentaOutput
    def get_queryset(self): return services.listar_cuentas()
    @extend_schema(request=s.CuentaInput,responses={201:s.CuentaOutput})
    def post(self,request):
        return Response(s.CuentaOutput(services.guardar_cuenta(request.user,_validar(s.CuentaInput,request.data))).data,status=201)
class CuentaDetalle(APIView):
    permission_classes=[AccesoContabilidad]
    @extend_schema(responses=s.CuentaOutput)
    def get(self,request,pk): return Response(s.CuentaOutput(services.obtener_cuenta(pk)).data)
    @extend_schema(request=s.CuentaCambio,responses=s.CuentaOutput)
    def patch(self,request,pk):
        return Response(s.CuentaOutput(services.guardar_cuenta(request.user,_validar(s.CuentaCambio,request.data,True),pk)).data)
class Reglas(generics.ListAPIView):
    permission_classes=[AccesoContabilidad]
    serializer_class=s.ReglaOutput
    def get_queryset(self): return services.listar_reglas()
    @extend_schema(request=s.ReglaInput,responses={201:s.ReglaOutput})
    def post(self,request):
        return Response(s.ReglaOutput(services.guardar_regla(request.user,_validar(s.ReglaInput,request.data))).data,status=201)
class ReglaDetalle(APIView):
    permission_classes=[AccesoContabilidad]
    @extend_schema(request=s.ReglaCambio,responses=s.ReglaOutput)
    def patch(self,request,pk):
        return Response(s.ReglaOutput(services.guardar_regla(request.user,_validar(s.ReglaCambio,request.data,True),pk)).data)

# Comprobantes (RF17-RF20)
class Comprobantes(generics.ListAPIView):
    permission_classes=[AccesoCaja]
    serializer_class=s.ComprobanteOutput
    def get_queryset(self): return services.listar_comprobantes(_validar(s.FiltroComprobantes,self.request.query_params))
    @extend_schema(parameters=[s.FiltroComprobantes])
    def get(self,*args,**kwargs): return super().get(*args,**kwargs)
    @extend_schema(request=s.ComprobanteInput,responses={200:s.ComprobanteOutput,201:s.ComprobanteOutput})
    def post(self,request):
        comprobante,creado=services.crear_comprobante(request.user,_validar(s.ComprobanteInput,request.data))
        return Response(s.ComprobanteOutput(comprobante).data,status=201 if creado else 200)
class ComprobanteDetalle(APIView):
    permission_classes=[AccesoCaja]
    @extend_schema(responses=s.ComprobanteOutput)
    def get(self,request,pk): return Response(s.ComprobanteOutput(services.obtener_comprobante(pk)).data)
class ComprobanteConfirmar(APIView):
    permission_classes=[AccesoCaja]
    @extend_schema(request=None,responses=s.ComprobanteOutput)
    def post(self,request,pk): return Response(s.ComprobanteOutput(services.confirmar_comprobante(request.user,pk)).data)
class ComprobanteReverso(APIView):
    permission_classes=[AccesoCaja]
    @extend_schema(request=s.ReversoInput,responses=s.ComprobanteOutput)
    def post(self,request,pk):
        motivo=_validar(s.ReversoInput,request.data)['motivo']
        return Response(s.ComprobanteOutput(services.reversar_comprobante(request.user,pk,motivo)).data)

# Egresos: los comparte el libro diario, no el listado de comprobantes a pacientes.
class Egresos(generics.ListAPIView):
    permission_classes=[AccesoCaja]
    serializer_class=s.EgresoOutput
    def get_queryset(self):
        return services.listar_comprobantes(_validar(s.FiltroOperaciones,self.request.query_params),TipoOperacion.EGRESO)
    @extend_schema(parameters=[s.FiltroOperaciones])
    def get(self,*args,**kwargs): return super().get(*args,**kwargs)
    @extend_schema(request=s.EgresoInput,responses={200:s.EgresoOutput,201:s.EgresoOutput})
    def post(self,request):
        egreso,creado=services.crear_comprobante(request.user,_validar(s.EgresoInput,request.data),TipoOperacion.EGRESO)
        return Response(s.EgresoOutput(egreso).data,status=201 if creado else 200)

class EgresoDetalle(APIView):
    permission_classes=[AccesoCaja]
    @extend_schema(responses=s.EgresoOutput)
    def get(self,request,pk):
        return Response(s.EgresoOutput(services.obtener_comprobante(pk,TipoOperacion.EGRESO)).data)

class EgresoConfirmar(APIView):
    permission_classes=[AccesoCaja]
    @extend_schema(request=None,responses=s.EgresoOutput)
    def post(self,request,pk):
        return Response(s.EgresoOutput(services.confirmar_comprobante(request.user,pk,TipoOperacion.EGRESO)).data)

class EgresoReverso(APIView):
    permission_classes=[AccesoCaja]
    @extend_schema(request=s.ReversoInput,responses=s.EgresoOutput)
    def post(self,request,pk):
        motivo=_validar(s.ReversoInput,request.data)['motivo']
        return Response(s.EgresoOutput(services.reversar_comprobante(request.user,pk,motivo,TipoOperacion.EGRESO)).data)

# Movimientos y reportes (RF18, RF21, RF23)
class Movimientos(generics.ListAPIView):
    permission_classes=[AccesoCaja]
    serializer_class=s.MovimientoOutput
    def get_queryset(self): return services.listar_movimientos(_validar(s.FiltroMovimientos,self.request.query_params))
    @extend_schema(parameters=[s.FiltroMovimientos])
    def get(self,*args,**kwargs): return super().get(*args,**kwargs)
class LibroDiario(APIView):
    permission_classes=[AccesoCaja]
    @extend_schema(parameters=[s.FiltroFechas],responses=s.LibroDiarioOutput)
    def get(self,request):
        return Response(s.LibroDiarioOutput(services.libro_diario(_validar(s.FiltroFechas,request.query_params))).data)
class Resumen(APIView):
    permission_classes=[AccesoCaja]
    @extend_schema(parameters=[s.FiltroMovimientos],responses=s.ResumenOutput)
    def get(self,request):
        return Response(s.ResumenOutput(services.resumen(_validar(s.FiltroMovimientos,request.query_params))).data)
class ComprobantesPDF(APIView):
    permission_classes=[AccesoCaja]
    # Swagger pide Accept: application/pdf; sin esto DRF responde 406. Los errores siguen en JSON.
    def perform_content_negotiation(self,request,force=False):
        return super().perform_content_negotiation(request,force=True)
    @extend_schema(parameters=[s.FiltroComprobantes],responses={(200,'application/pdf'):OpenApiTypes.BINARY})
    def get(self,request):
        filtros=_validar(s.FiltroComprobantes,request.query_params)
        reporte=services.reporte_comprobantes(filtros)
        respuesta=HttpResponse(pdf.comprobantes_pdf(reporte,filtros),content_type='application/pdf')
        services.auditar_exportacion_comprobantes(request.user,filtros,len(reporte['comprobantes']))
        respuesta['Content-Disposition']='attachment; filename="comprobantes.pdf"'
        respuesta['Cache-Control']='private, no-store'
        return respuesta
