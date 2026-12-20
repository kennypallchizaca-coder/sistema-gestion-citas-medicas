from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction, IntegrityError
from rest_framework.exceptions import AuthenticationFailed, ValidationError, NotFound
from rest_framework.authtoken.models import Token
from . import repositories as repo

def login(username,password):
    user=authenticate(username=username,password=password)
    if user is None: raise AuthenticationFailed('Credenciales inválidas o usuario inactivo.')
    token,_=Token.objects.get_or_create(user=user)
    repo.audit(user,'LOGIN','user',user.pk)
    return token.key

def list_users(): return repo.users()
def get_user(pk):
    try: return repo.user_by_id(pk)
    except repo.User.DoesNotExist: raise NotFound('Usuario inexistente.')

@transaction.atomic
def save_user(actor,data,pk=None):
    if pk:
        try: user=repo.locked_user(pk)
        except repo.User.DoesNotExist: raise NotFound('Usuario inexistente.')
    else: user=repo.User()
    password=data.pop('password',None)
    role=data.pop('role',None)
    for key,value in data.items(): setattr(user,key,value)
    if password:
        try: validate_password(password,user)
        except DjangoValidationError as exc: raise ValidationError({'password':exc.messages})
        user.set_password(password)
    elif not pk: raise ValidationError({'password':'Campo obligatorio.'})
    try:
        with transaction.atomic(): user.save()
    except IntegrityError: raise ValidationError({'username':'El usuario ya existe.'})
    if role: repo.profile(user,role)
    if password or not user.is_active: repo.revoke_tokens(user)
    repo.audit(actor,'USER_UPDATED' if pk else 'USER_CREATED','user',user.pk,{'fields':sorted(data.keys()),'role':role,'password_changed':bool(password)})
    return user

def get_parameter(): return repo.parameter()
@transaction.atomic
def change_parameter(actor,duration_minutes,**settings):
    if duration_minutes<=0: raise ValidationError({'duration_minutes':'Debe ser positiva.'})
    value=repo.lock_parameter()
    if 'currency' in settings and settings['currency'] != value.currency:
        from caja.repositories import existen_comprobantes
        if existen_comprobantes():
            raise ValidationError({'currency':'No se puede cambiar la moneda con operaciones de Caja registradas.'})
    previous=value.duration_minutes
    value.duration_minutes=duration_minutes
    changes={}
    for field,new_value in settings.items():
        original=getattr(value,field)
        if original!=new_value:
            changes[field]={'before': _audit_value(original), 'after': _audit_value(new_value)}
            setattr(value,field,new_value)
    value.save()
    details={'before':previous,'after':duration_minutes}
    if changes:
        details['changes']=changes
    repo.audit(actor,'PARAMETER_UPDATED','parameter',value.pk,details)
    return value


def _audit_value(value):
    return value.isoformat() if hasattr(value,'isoformat') else value

def audit_events(filters):
    result=repo.events()
    for field in ['actor_id','action','entity']:
        if filters.get(field): result=result.filter(**{field:filters[field]})
    if filters.get('since'): result=result.filter(created_at__gte=filters['since'])
    if filters.get('until'): result=result.filter(created_at__lte=filters['until'])
    return result
