from django.db import models
from django.conf import settings

class Profile(models.Model):
    class Role(models.TextChoices):
        ADMIN='ADMIN','Administrador'
        RECEPTION='RECEPTION','Recepción'
        DOCTOR='DOCTOR','Médico'
        CASHIER='CASHIER','Caja'
        ACCOUNTING='ACCOUNTING','Contabilidad'
    user=models.OneToOneField(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name='profile')
    role=models.CharField(max_length=16,choices=Role.choices)

class Parameter(models.Model):
    duration_minutes=models.PositiveIntegerField(default=30)
    opening_time=models.TimeField(null=True, blank=True)
    closing_time=models.TimeField(null=True, blank=True)
    currency=models.CharField(max_length=3, default='USD')
    timezone_name=models.CharField(max_length=64, default='America/Guayaquil')
    updated_at=models.DateTimeField(auto_now=True)
    class Meta:
        constraints=[
            models.CheckConstraint(condition=models.Q(duration_minutes__gt=0),name='duration_positive'),
            models.CheckConstraint(
                condition=(models.Q(opening_time__isnull=True, closing_time__isnull=True) |
                    models.Q(opening_time__isnull=False, closing_time__isnull=False,
                             opening_time__lt=models.F('closing_time'))),
                name='parameter_valid_business_hours',
            ),
        ]

class AuditEvent(models.Model):
    actor=models.ForeignKey(settings.AUTH_USER_MODEL,null=True,on_delete=models.SET_NULL)
    action=models.CharField(max_length=40)
    entity=models.CharField(max_length=60)
    entity_id=models.CharField(max_length=64)
    details=models.JSONField(default=dict)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering=['-created_at','-id']
