from rest_framework import generics
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import BasePermission, SAFE_METHODS
from rest_framework.exceptions import PermissionDenied
from drf_spectacular.utils import extend_schema
from . import services, serializers as s

def _rol(user): return 'ADMIN' if user.is_superuser else getattr(getattr(user,'profile',None),'role',None)

class _PorRol(BasePermission):
    lectura=(); escritura=()
    def has_permission(self,request,view):
        user=request.user
        if not (user and user.is_authenticated and user.is_active): return False
        return _rol(user) in (self.lectura if request.method in SAFE_METHODS else self.escritura)
# Caja lee pacientes y receptores para emitir comprobantes (RF17); no son datos clínicos (RF22).
class AccesoPacientes(_PorRol):
    lectura=('ADMIN','RECEPTION','DOCTOR','CASHIER'); escritura=('ADMIN','RECEPTION')
class AccesoColaboradores(_PorRol):
    lectura=('ADMIN','RECEPTION'); escritura=('ADMIN',)

def _validar(serializer,request,partial=False):
    if 'usuario_id' in serializer().fields and 'usuario_id' in request.data and _rol(request.user)!='ADMIN':
        raise PermissionDenied('Solo un administrador puede vincular usuarios.')
    data=serializer(data=request.data,partial=partial); data.is_valid(raise_exception=True)
    return dict(data.validated_data)

# Pacientes (RF04)
class Pacientes(generics.ListAPIView):
    permission_classes=[AccesoPacientes]
    serializer_class=s.PacienteOutput
    def get_queryset(self): return services.listar_pacientes()
    @extend_schema(request=s.PacienteInput,responses={201:s.PacienteOutput})
    def post(self,request):
        return Response(s.PacienteOutput(services.guardar_paciente(request.user,_validar(s.PacienteInput,request))).data,status=201)
class PacienteDetalle(APIView):
    permission_classes=[AccesoPacientes]
    @extend_schema(responses=s.PacienteOutput)
    def get(self,request,pk): return Response(s.PacienteOutput(services.obtener_paciente(pk)).data)
    @extend_schema(request=s.PacienteInput,responses=s.PacienteOutput)
    def patch(self,request,pk):
        return Response(s.PacienteOutput(services.guardar_paciente(request.user,_validar(s.PacienteInput,request,True),pk)).data)

# Receptores (RF05): el paciente viene de la URL.
class Receptores(generics.ListAPIView):
    permission_classes=[AccesoPacientes]
    serializer_class=s.ReceptorOutput
    def get_queryset(self): return services.listar_receptores(self.kwargs['paciente_id'])
    @extend_schema(request=s.ReceptorInput,responses={201:s.ReceptorOutput})
    def post(self,request,paciente_id):
        return Response(s.ReceptorOutput(services.guardar_receptor(request.user,paciente_id,_validar(s.ReceptorInput,request))).data,status=201)
class ReceptorDetalle(APIView):
    permission_classes=[AccesoPacientes]
    @extend_schema(request=s.ReceptorInput,responses=s.ReceptorOutput)
    def patch(self,request,paciente_id,pk):
        return Response(s.ReceptorOutput(services.guardar_receptor(request.user,paciente_id,_validar(s.ReceptorInput,request,True),pk)).data)

# Colaboradores (RF06)
class Colaboradores(generics.ListAPIView):
    permission_classes=[AccesoColaboradores]
    serializer_class=s.ColaboradorOutput
    def get_queryset(self): return services.listar_colaboradores()
    @extend_schema(request=s.ColaboradorInput,responses={201:s.ColaboradorOutput})
    def post(self,request):
        return Response(s.ColaboradorOutput(services.guardar_colaborador(request.user,_validar(s.ColaboradorInput,request))).data,status=201)
class ColaboradorDetalle(APIView):
    permission_classes=[AccesoColaboradores]
    @extend_schema(responses=s.ColaboradorOutput)
    def get(self,request,pk): return Response(s.ColaboradorOutput(services.obtener_colaborador(pk)).data)
    @extend_schema(request=s.ColaboradorInput,responses=s.ColaboradorOutput)
    def patch(self,request,pk):
        return Response(s.ColaboradorOutput(services.guardar_colaborador(request.user,_validar(s.ColaboradorInput,request,True),pk)).data)
class ColaboradorDesactivar(APIView):
    permission_classes=[AccesoColaboradores]
    @extend_schema(request=None,responses=s.ColaboradorOutput)
    def post(self,request,pk): return Response(s.ColaboradorOutput(services.desactivar_colaborador(request.user,pk)).data)

# Médicos (RF06)
class Medicos(generics.ListAPIView):
    permission_classes=[AccesoColaboradores]
    serializer_class=s.MedicoOutput
    def get_queryset(self): return services.listar_medicos()
    @extend_schema(request=s.MedicoInput,responses={201:s.MedicoOutput})
    def post(self,request):
        return Response(s.MedicoOutput(services.guardar_medico(request.user,_validar(s.MedicoInput,request))).data,status=201)
class MedicoDetalle(APIView):
    permission_classes=[AccesoColaboradores]
    @extend_schema(responses=s.MedicoOutput)
    def get(self,request,pk): return Response(s.MedicoOutput(services.obtener_medico(pk)).data)
    @extend_schema(request=s.MedicoInput,responses=s.MedicoOutput)
    def patch(self,request,pk):
        return Response(s.MedicoOutput(services.guardar_medico(request.user,_validar(s.MedicoInput,request,True),pk)).data)
class MedicoDesactivar(APIView):
    permission_classes=[AccesoColaboradores]
    @extend_schema(request=None,responses=s.MedicoOutput)
    def post(self,request,pk): return Response(s.MedicoOutput(services.desactivar_medico(request.user,pk)).data)
