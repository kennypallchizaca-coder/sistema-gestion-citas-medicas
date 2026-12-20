from django.contrib.auth import get_user_model
from django.http import HttpResponse
from django.template.loader import render_to_string
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.exceptions import ValidationError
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
        return Response(
            s.ConsultationHistoryOutput(history, many=True).data,
            headers={'Cache-Control': 'private, no-store'},
        )


class PatientTimeline(APIView):
    permission_classes = [ClinicalRole]

    @extend_schema(responses=s.HistoryEventOutput(many=True))
    def get(self, request, patient_id):
        timeline = services.get_patient_timeline(request.user, patient_id)
        return Response(
            s.HistoryEventOutput(timeline, many=True).data,
            headers={'Cache-Control': 'private, no-store'},
        )


class PrescriptionCreate(APIView):
    permission_classes = [ClinicalRole]

    @extend_schema(request=s.PrescriptionCreateInput, responses={201: s.PrescriptionOutput})
    def post(self, request, pk):
        data = s.PrescriptionCreateInput(data=request.data)
        data.is_valid(raise_exception=True)
        prescription = services.create_prescription(request.user, pk, data.validated_data['items'])
        return Response(s.PrescriptionOutput(prescription).data, status=status.HTTP_201_CREATED)


class PrescriptionList(APIView):
    permission_classes = [ClinicalRole]

    @extend_schema(
        parameters=[
            OpenApiParameter(name='consultation_id', type=OpenApiTypes.INT, required=False),
        ],
        responses=s.PrescriptionOutput(many=True),
    )
    def get(self, request):
        consultation_id = request.query_params.get('consultation_id')
        if consultation_id is not None:
            try:
                consultation_id = int(consultation_id)
            except (TypeError, ValueError):
                raise ValidationError({'consultation_id': ['Debe ser un entero.']})
            if consultation_id < 1:
                raise ValidationError({'consultation_id': ['Debe ser un entero mayor o igual a 1.']})
        prescriptions = services.list_prescriptions(request.user, consultation_id)
        return Response(s.PrescriptionOutput(prescriptions, many=True).data)


class PrescriptionDetail(APIView):
    permission_classes = [ClinicalRole]

    @extend_schema(responses=s.PrescriptionOutput)
    def get(self, request, pk):
        prescription = services.get_prescription(request.user, pk)
        return Response(s.PrescriptionOutput(prescription).data)


class MedicalOrderCreate(APIView):
    permission_classes = [ClinicalRole]

    @extend_schema(request=s.MedicalOrderCreateInput, responses={201: s.MedicalOrderOutput})
    def post(self, request, pk):
        data = s.MedicalOrderCreateInput(data=request.data)
        data.is_valid(raise_exception=True)
        order = services.create_medical_order(request.user, pk, **data.validated_data)
        return Response(s.MedicalOrderOutput(order).data, status=status.HTTP_201_CREATED)


class MedicalOrderList(APIView):
    permission_classes = [ClinicalRole]

    @extend_schema(
        parameters=[
            OpenApiParameter(name='consultation_id', type=OpenApiTypes.INT, required=False),
        ],
        responses=s.MedicalOrderOutput(many=True),
    )
    def get(self, request):
        consultation_id = request.query_params.get('consultation_id')
        if consultation_id is not None:
            try:
                consultation_id = int(consultation_id)
            except (TypeError, ValueError):
                raise ValidationError({'consultation_id': ['Debe ser un entero.']})
            if consultation_id < 1:
                raise ValidationError({'consultation_id': ['Debe ser un entero mayor o igual a 1.']})
        orders = services.list_medical_orders(request.user, consultation_id)
        return Response(s.MedicalOrderOutput(orders, many=True).data)


class MedicalOrderDetail(APIView):
    permission_classes = [ClinicalRole]

    @extend_schema(responses=s.MedicalOrderOutput)
    def get(self, request, pk):
        order = services.get_medical_order(request.user, pk)
        return Response(s.MedicalOrderOutput(order).data)


class MedicalOrderPrint(APIView):
    permission_classes = [ClinicalRole]

    @extend_schema(responses={(200, 'text/html'): OpenApiTypes.STR})
    def get(self, request, pk):
        order = services.get_medical_order(request.user, pk)
        doctor = get_user_model().objects.filter(pk=order.consultation.doctor_id).first()
        html = render_to_string(
            'clinica/medical_order_print.html',
            {'order': order, 'consultation': order.consultation, 'doctor': doctor},
        )
        return HttpResponse(html, content_type='text/html; charset=utf-8')


class CertificateCreate(APIView):
    permission_classes = [ClinicalRole]

    @extend_schema(request=s.CertificateCreateInput, responses={201: s.CertificateOutput})
    def post(self, request, pk):
        data = s.CertificateCreateInput(data=request.data)
        data.is_valid(raise_exception=True)
        certificate = services.create_certificate(request.user, pk, **data.validated_data)
        return Response(s.CertificateOutput(certificate).data, status=status.HTTP_201_CREATED)


class CertificateList(APIView):
    permission_classes = [ClinicalRole]

    @extend_schema(
        parameters=[
            OpenApiParameter(name='consultation_id', type=OpenApiTypes.INT, required=False),
        ],
        responses=s.CertificateOutput(many=True),
    )
    def get(self, request):
        consultation_id = request.query_params.get('consultation_id')
        if consultation_id is not None:
            try:
                consultation_id = int(consultation_id)
            except (TypeError, ValueError):
                raise ValidationError({'consultation_id': ['Debe ser un entero.']})
            if consultation_id < 1:
                raise ValidationError({'consultation_id': ['Debe ser un entero mayor o igual a 1.']})
        certificates = services.list_certificates(request.user, consultation_id)
        return Response(s.CertificateOutput(certificates, many=True).data)


class CertificateDetail(APIView):
    permission_classes = [ClinicalRole]

    @extend_schema(responses=s.CertificateOutput)
    def get(self, request, pk):
        certificate = services.get_certificate(request.user, pk)
        return Response(s.CertificateOutput(certificate).data)


class CertificateAnnul(APIView):
    permission_classes = [ClinicalRole]

    @extend_schema(request=s.CertificateAnnulInput, responses=s.CertificateOutput)
    def post(self, request, pk):
        data = s.CertificateAnnulInput(data=request.data)
        data.is_valid(raise_exception=True)
        certificate = services.annul_certificate(request.user, pk, **data.validated_data)
        return Response(s.CertificateOutput(certificate).data)
