from django.contrib.auth import get_user_model
from .models import Profile, Parameter, AuditEvent
User=get_user_model()
def users(): return User.objects.select_related('profile').order_by('id')
def user_by_id(pk): return users().get(pk=pk)
def create_user(**data): return User.objects.create_user(**data)
def profile(user,role): return Profile.objects.update_or_create(user=user,defaults={'role':role})
def parameter(): return Parameter.objects.get_or_create(pk=1)[0]
def lock_parameter():
    parameter()
    return Parameter.objects.select_for_update().get(pk=1)
def audit(actor,action,entity,entity_id,details=None):
    return AuditEvent.objects.create(actor=actor,action=action,entity=entity,entity_id=str(entity_id),details=details or {})
def events(): return AuditEvent.objects.select_related('actor').all()

def locked_user(pk): return users().select_for_update(of=('self',)).get(pk=pk)
def revoke_tokens(user):
    from rest_framework.authtoken.models import Token
    Token.objects.filter(user=user).delete()
