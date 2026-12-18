from rest_framework import serializers
from django.contrib.auth.validators import UnicodeUsernameValidator
from .models import Profile
class LoginInput(serializers.Serializer):
    username=serializers.CharField()
    password=serializers.CharField(write_only=True)
class TokenOutput(serializers.Serializer):
    token=serializers.CharField()
class UserOutput(serializers.Serializer):
    id=serializers.IntegerField(read_only=True)
    username=serializers.CharField()
    first_name=serializers.CharField()
    last_name=serializers.CharField()
    is_active=serializers.BooleanField()
    role=serializers.CharField(source='profile.role',read_only=True,default=None)
class UserInput(serializers.Serializer):
    username=serializers.CharField(max_length=150,validators=[UnicodeUsernameValidator()])
    password=serializers.CharField(write_only=True,required=False)
    first_name=serializers.CharField(required=False,allow_blank=True,max_length=150)
    last_name=serializers.CharField(required=False,allow_blank=True,max_length=150)
    is_active=serializers.BooleanField(required=False)
    role=serializers.ChoiceField(choices=Profile.Role.choices)
class ParameterSerializer(serializers.Serializer):
    duration_minutes=serializers.IntegerField(min_value=1)
class AuditSerializer(serializers.Serializer):
    id=serializers.IntegerField()
    actor_id=serializers.IntegerField(allow_null=True)
    action=serializers.CharField()
    entity=serializers.CharField()
    entity_id=serializers.CharField()
    details=serializers.JSONField()
    created_at=serializers.DateTimeField()
class AuditFilter(serializers.Serializer):
    actor_id=serializers.IntegerField(required=False,min_value=1)
    action=serializers.CharField(required=False)
    entity=serializers.CharField(required=False)
    since=serializers.DateTimeField(required=False)
    until=serializers.DateTimeField(required=False)
    def validate(self,data):
        if data.get('since') and data.get('until') and data['since']>data['until']:
            raise serializers.ValidationError('El rango temporal está invertido.')
        return data
