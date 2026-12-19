from rest_framework import serializers


class ConsultationCreateInput(serializers.Serializer):
    appointment_id = serializers.IntegerField(min_value=1)
    reason = serializers.CharField(required=False, allow_blank=True)
    diagnosis = serializers.CharField(required=False, allow_blank=True)
    notes = serializers.CharField(required=False, allow_blank=True)


class ConsultationUpdateInput(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True)
    diagnosis = serializers.CharField(required=False, allow_blank=True)
    notes = serializers.CharField(required=False, allow_blank=True)


class ConsultationCloseInput(serializers.Serializer):
    reason = serializers.CharField()
    diagnosis = serializers.CharField()


class ConsultationOutput(serializers.Serializer):
    id = serializers.IntegerField()
    appointment_id = serializers.IntegerField()
    patient_id = serializers.IntegerField()
    doctor_id = serializers.IntegerField()
    status = serializers.CharField()
    reason = serializers.CharField()
    diagnosis = serializers.CharField()
    notes = serializers.CharField()
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()
    closed_at = serializers.DateTimeField(allow_null=True)
