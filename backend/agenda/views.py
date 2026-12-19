from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from . import serializers, services


class AccesoDisponibilidad(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated or not user.is_active:
            return False
        role = 'ADMIN' if user.is_superuser else getattr(getattr(user, 'profile', None), 'role', None)
        return role in ('ADMIN', 'RECEPTION')


class Disponibilidades(generics.ListAPIView):
    permission_classes = [AccesoDisponibilidad]
    serializer_class = serializers.DisponibilidadOutput

    def get_queryset(self):
        return services.listar_disponibilidades()

    @extend_schema(request=serializers.DisponibilidadInput, responses={201: serializers.DisponibilidadOutput})
    def post(self, request):
        entrada = serializers.DisponibilidadInput(data=request.data)
        entrada.is_valid(raise_exception=True)
        obj = services.crear_disponibilidad(request.user, entrada.validated_data)
        return Response(serializers.DisponibilidadOutput(obj).data, status=status.HTTP_201_CREATED)


class DisponibilidadDetalle(APIView):
    permission_classes = [AccesoDisponibilidad]

    @extend_schema(request=serializers.DisponibilidadUpdate, responses=serializers.DisponibilidadOutput)
    def patch(self, request, pk):
        entrada = serializers.DisponibilidadUpdate(data=request.data)
        entrada.is_valid(raise_exception=True)
        obj = services.actualizar_disponibilidad(request.user, pk, entrada.validated_data)
        return Response(serializers.DisponibilidadOutput(obj).data)

    @extend_schema(request=None, responses={204: None})
    def delete(self, request, pk):
        services.eliminar_disponibilidad(request.user, pk)
        return Response(status=status.HTTP_204_NO_CONTENT)


class Reservas(APIView):
    permission_classes = [AccesoDisponibilidad]

    @extend_schema(request=serializers.ReservaInput, responses={201: serializers.CitaOutput, 400: None, 401: None, 403: None, 409: None})
    def post(self, request):
        entrada = serializers.ReservaInput(data=request.data)
        entrada.is_valid(raise_exception=True)
        try:
            cita = services.reservar_cita(request.user, entrada.validated_data)
        except services.ConflictoCita:
            return Response({'detail': 'El médico o el paciente ya tiene una cita en ese horario.'}, status=status.HTTP_409_CONFLICT)
        return Response(serializers.CitaOutput(cita).data, status=status.HTTP_201_CREATED)


class ReprogramarCita(APIView):
    permission_classes = [AccesoDisponibilidad]

    @extend_schema(request=serializers.ReprogramacionInput, responses={200: serializers.CitaOutput, 400: None, 401: None, 403: None, 404: None, 409: None})
    def post(self, request, pk):
        entrada = serializers.ReprogramacionInput(data=request.data)
        entrada.is_valid(raise_exception=True)
        try:
            cita = services.reprogramar_cita(request.user, pk, entrada.validated_data)
        except services.ConflictoCita:
            return Response({'detail': 'El médico o el paciente ya tiene una cita en ese horario.'}, status=status.HTTP_409_CONFLICT)
        return Response(serializers.CitaOutput(cita).data)


class CancelarCita(APIView):
    permission_classes = [AccesoDisponibilidad]

    @extend_schema(request=serializers.CancelacionInput, responses={200: serializers.CitaOutput, 400: None, 401: None, 403: None, 404: None})
    def post(self, request, pk):
        entrada = serializers.CancelacionInput(data=request.data)
        entrada.is_valid(raise_exception=True)
        cita = services.cancelar_cita(request.user, pk, entrada.validated_data['motivo'])
        return Response(serializers.CitaOutput(cita).data)


class ConsultaCitasCedula(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: serializers.CitaConsultaOutput(many=True), 400: None, 401: None, 403: None})
    def get(self, request, cedula):
        from rest_framework.exceptions import PermissionDenied
        user = request.user
        if not user.is_active:
            raise PermissionDenied()
        role = 'ADMIN' if user.is_superuser else getattr(getattr(user, 'profile', None), 'role', None)
        if role not in ('ADMIN', 'RECEPTION'):
            paciente = getattr(user, 'paciente', None)
            if not paciente or paciente.tipo_documento != 'CEDULA' or paciente.numero_documento != cedula:
                raise PermissionDenied()
        citas = services.consultar_por_cedula(cedula)
        return Response(serializers.CitaConsultaOutput(citas, many=True).data)
