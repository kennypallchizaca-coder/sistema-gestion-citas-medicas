from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView
from . import serializers as s, services


class ClinicalRole(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated and user.is_active):
            return False
        role = getattr(getattr(user, 'profile', None), 'role', None)
        if role == 'DOCTOR':
            return True
        if role == 'ADMIN':
            return request.method in SAFE_METHODS
        return False


class ConsultationList(APIView):
    permission_classes = [ClinicalRole]

    @extend_schema(request=s.ConsultationCreateInput, responses={201: s.ConsultationOutput})
    def post(self, request):
        data = s.ConsultationCreateInput(data=request.data)
        data.is_valid(raise_exception=True)
        consultation = services.create_consultation(request.user, **data.validated_data)
        return Response(s.ConsultationOutput(consultation).data, status=status.HTTP_201_CREATED)


class ConsultationDetail(APIView):
    permission_classes = [ClinicalRole]

    @extend_schema(responses=s.ConsultationOutput)
    def get(self, request, pk):
        return Response(s.ConsultationOutput(services.get_consultation(request.user, pk)).data)

    @extend_schema(request=s.ConsultationUpdateInput, responses=s.ConsultationOutput)
    def patch(self, request, pk):
        data = s.ConsultationUpdateInput(data=request.data)
        data.is_valid(raise_exception=True)
        consultation = services.update_consultation(request.user, pk, data.validated_data)
        return Response(s.ConsultationOutput(consultation).data)


class ConsultationClose(APIView):
    permission_classes = [ClinicalRole]

    @extend_schema(request=s.ConsultationCloseInput, responses=s.ConsultationOutput)
    def post(self, request, pk):
        data = s.ConsultationCloseInput(data=request.data)
        data.is_valid(raise_exception=True)
        consultation = services.close_consultation(request.user, pk, **data.validated_data)
        return Response(s.ConsultationOutput(consultation).data)


class ConsultationAmendmentCreate(APIView):
    permission_classes = [ClinicalRole]

    @extend_schema(request=s.AmendmentCreateInput, responses={201: s.AmendmentOutput})
    def post(self, request, pk):
        data = s.AmendmentCreateInput(data=request.data)
        data.is_valid(raise_exception=True)
        amendment = services.create_amendment(request.user, pk, **data.validated_data)
        return Response(s.AmendmentOutput(amendment).data, status=status.HTTP_201_CREATED)


class PatientHistory(APIView):
    permission_classes = [ClinicalRole]

    @extend_schema(responses=s.ConsultationHistoryOutput(many=True))
    def get(self, request, patient_id):
        history = services.get_patient_history(request.user, patient_id)
        return Response(s.ConsultationHistoryOutput(history, many=True).data)
