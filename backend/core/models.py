from django.db import models
from django.conf import settings

class Profile(models.Model):
    class Role(models.TextChoices):
        ADMIN='ADMIN','Administrador'
        RECEPTION='RECEPTION','Recepción'
        DOCTOR='DOCTOR','Médico'
        CASHIER='CASHIER','Caja'
    user=models.OneToOneField(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name='profile')
    role=models.CharField(max_length=16,choices=Role.choices)

class Parameter(models.Model):
    duration_minutes=models.PositiveIntegerField(default=30)
    updated_at=models.DateTimeField(auto_now=True)
    class Meta:
        constraints=[models.CheckConstraint(condition=models.Q(duration_minutes__gt=0),name='duration_positive')]

class AuditEvent(models.Model):
    actor=models.ForeignKey(settings.AUTH_USER_MODEL,null=True,on_delete=models.SET_NULL)
    action=models.CharField(max_length=40)
    entity=models.CharField(max_length=60)
    entity_id=models.CharField(max_length=64)
    details=models.JSONField(default=dict)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering=['-created_at','-id']
