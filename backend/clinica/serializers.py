from rest_framework import serializers


class ConsultationCreateInput(serializers.Serializer):
    appointment_id = serializers.IntegerField(min_value=1)
    reason = serializers.CharField(required=False, allow_blank=True)
    diagnosis = serializers.CharField(required=False, allow_blank=True)
    notes = serializers.CharField(required=False, allow_blank=True)
    antecedents = serializers.CharField(required=False, allow_blank=True)
    findings = serializers.CharField(required=False, allow_blank=True)
    plan = serializers.CharField(required=False, allow_blank=True)


class ConsultationUpdateInput(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True)
    diagnosis = serializers.CharField(required=False, allow_blank=True)
    notes = serializers.CharField(required=False, allow_blank=True)
    antecedents = serializers.CharField(required=False, allow_blank=True)
    findings = serializers.CharField(required=False, allow_blank=True)
    plan = serializers.CharField(required=False, allow_blank=True)


class ConsultationCloseInput(serializers.Serializer):
    reason = serializers.CharField()
    diagnosis = serializers.CharField()
    antecedents = serializers.CharField()
    findings = serializers.CharField()
    plan = serializers.CharField()


class ConsultationOutput(serializers.Serializer):
    id = serializers.IntegerField()
    appointment_id = serializers.IntegerField()
    patient_id = serializers.IntegerField()
    doctor_id = serializers.IntegerField()
    status = serializers.CharField()
    reason = serializers.CharField()
    diagnosis = serializers.CharField()
    notes = serializers.CharField()
    antecedents = serializers.CharField(allow_null=True)
    findings = serializers.CharField(allow_null=True)
    plan = serializers.CharField(allow_null=True)
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()
    closed_at = serializers.DateTimeField(allow_null=True)


class AmendmentCreateInput(serializers.Serializer):
    reason = serializers.CharField()
    text = serializers.CharField()


class AmendmentOutput(serializers.Serializer):
    id = serializers.IntegerField()
    consultation_id = serializers.IntegerField()
    reason = serializers.CharField()
    text = serializers.CharField()
    author_id = serializers.IntegerField()
    created_at = serializers.DateTimeField()


class ConsultationHistoryOutput(ConsultationOutput):
    amendments = AmendmentOutput(many=True)


class PrescriptionItemInput(serializers.Serializer):
    medication = serializers.CharField(max_length=200)
    dose = serializers.CharField(max_length=120)
    frequency = serializers.CharField(max_length=120)
    duration = serializers.CharField(max_length=120)
    administration_route = serializers.CharField(max_length=120)
    quantity = serializers.IntegerField(min_value=1)


class PrescriptionCreateInput(serializers.Serializer):
    items = PrescriptionItemInput(many=True, allow_empty=False)


class PrescriptionItemOutput(serializers.Serializer):
    id = serializers.IntegerField()
    medication = serializers.CharField()
    dose = serializers.CharField()
    frequency = serializers.CharField()
    duration = serializers.CharField()
    administration_route = serializers.CharField(allow_null=True)
    quantity = serializers.IntegerField()


class PrescriptionOutput(serializers.Serializer):
    id = serializers.IntegerField()
    consultation_id = serializers.IntegerField()
    doctor_id = serializers.IntegerField(source='consultation.doctor_id')
    patient_id = serializers.IntegerField(source='consultation.patient_id')
    items = PrescriptionItemOutput(many=True)
    created_at = serializers.DateTimeField()


class MedicalOrderCreateInput(serializers.Serializer):
    order_type = serializers.CharField(max_length=40, required=False, allow_blank=True)
    description = serializers.CharField(required=False, allow_blank=True)
    studies = serializers.CharField(required=False, allow_blank=True)
    indications = serializers.CharField(required=False, allow_blank=True)


class MedicalOrderOutput(serializers.Serializer):
    id = serializers.IntegerField()
    consultation_id = serializers.IntegerField()
    doctor_id = serializers.IntegerField(source='consultation.doctor_id')
    patient_id = serializers.IntegerField(source='consultation.patient_id')
    order_type = serializers.CharField()
    description = serializers.CharField()
    studies = serializers.CharField()
    indications = serializers.CharField()
    created_at = serializers.DateTimeField()


class CertificateCreateInput(serializers.Serializer):
    description = serializers.CharField()
    rest_start_date = serializers.DateField()
    rest_end_date = serializers.DateField()


class CertificateAnnulInput(serializers.Serializer):
    reason = serializers.CharField()


class CertificateOutput(serializers.Serializer):
    id = serializers.IntegerField()
    code = serializers.CharField()
    consultation_id = serializers.IntegerField()
    doctor_id = serializers.IntegerField(source='consultation.doctor_id')
    patient_id = serializers.IntegerField(source='consultation.patient_id')
    description = serializers.CharField()
    rest_start_date = serializers.DateField()
    rest_end_date = serializers.DateField()
    issued_by_id = serializers.IntegerField()
    issued_at = serializers.DateTimeField()
    status = serializers.CharField()
    annulled_by_id = serializers.IntegerField(allow_null=True)
    annulled_at = serializers.DateTimeField(allow_null=True)
    annulment_reason = serializers.CharField()


class HistoryEventOutput(serializers.Serializer):
    type = serializers.ChoiceField(choices=[
        'CONSULTATION', 'AMENDMENT', 'PRESCRIPTION', 'MEDICAL_ORDER', 'CERTIFICATE',
    ])
    consultation_id = serializers.IntegerField()
    timestamp = serializers.DateTimeField()
    consultation = ConsultationOutput(required=False)
    amendment = AmendmentOutput(required=False)
    prescription = PrescriptionOutput(required=False)
    medical_order = MedicalOrderOutput(required=False)
    certificate = CertificateOutput(required=False)
