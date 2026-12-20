import os
from pathlib import Path
from django.core.exceptions import ImproperlyConfigured
BASE_DIR=Path(__file__).resolve().parent.parent
PRODUCTION=os.environ.get('DJANGO_ENV')=='production'
DEV_SECRET='local-development-only-change-before-deployment'
SECRET_KEY=os.environ.get('DJANGO_SECRET_KEY',DEV_SECRET)
DEBUG=os.environ.get('DJANGO_DEBUG','0')=='1'
ALLOWED_HOSTS=[host.strip() for host in os.environ.get(
    'DJANGO_ALLOWED_HOSTS','' if PRODUCTION else 'localhost,127.0.0.1,testserver'
).split(',') if host.strip()]
if PRODUCTION:
    if DEBUG or SECRET_KEY==DEV_SECRET or len(SECRET_KEY)<50 or not ALLOWED_HOSTS or '*' in ALLOWED_HOSTS:
        raise ImproperlyConfigured('Producción requiere DEBUG desactivado, secreto propio y hosts explícitos.')
    if os.environ.get('TEST_SQLITE')=='1':
        raise ImproperlyConfigured('Producción requiere PostgreSQL.')
SECURE_SSL_REDIRECT=PRODUCTION
SECURE_HSTS_SECONDS=31536000 if PRODUCTION else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS=PRODUCTION and os.environ.get('DJANGO_HSTS_SUBDOMAINS')=='1'
SECURE_HSTS_PRELOAD=SECURE_HSTS_INCLUDE_SUBDOMAINS and os.environ.get('DJANGO_HSTS_PRELOAD')=='1'
SESSION_COOKIE_SECURE=PRODUCTION
CSRF_COOKIE_SECURE=PRODUCTION
SECURE_PROXY_SSL_HEADER=(
    ('HTTP_X_FORWARDED_PROTO','https') if PRODUCTION and os.environ.get('DJANGO_TRUST_HTTPS_PROXY')=='1' else None
)
INSTALLED_APPS=['django.contrib.auth','django.contrib.contenttypes','rest_framework','rest_framework.authtoken','drf_spectacular','core','registros','agenda','caja','clinica']
MIDDLEWARE=['django.middleware.security.SecurityMiddleware','django.middleware.common.CommonMiddleware','django.middleware.csrf.CsrfViewMiddleware','django.middleware.clickjacking.XFrameOptionsMiddleware']
ROOT_URLCONF='config.urls'
DATABASES={'default':{'ENGINE':'django.db.backends.postgresql','NAME':os.environ.get('POSTGRES_DB','consultorio'),'USER':os.environ.get('POSTGRES_USER','consultorio'),'PASSWORD':os.environ.get('POSTGRES_PASSWORD','local-only'),'HOST':os.environ.get('POSTGRES_HOST','localhost'),'PORT':os.environ.get('POSTGRES_PORT','5432')}}
if PRODUCTION:
    db=DATABASES['default']
    if not os.environ.get('POSTGRES_PASSWORD') or db['PASSWORD']=='local-only':
        raise ImproperlyConfigured('Producción requiere credenciales de PostgreSQL propias.')
    if db['HOST'] not in ('localhost','127.0.0.1','::1') and not db['HOST'].startswith('/'):
        if os.environ.get('POSTGRES_SSLMODE')!='verify-full' or not os.environ.get('POSTGRES_SSLROOTCERT'):
            raise ImproperlyConfigured('PostgreSQL remoto requiere verify-full y su CA de confianza.')
        db['OPTIONS']={'sslmode':'verify-full','sslrootcert':os.environ['POSTGRES_SSLROOTCERT']}
if os.environ.get('TEST_SQLITE')=='1':
    DATABASES={'default':{'ENGINE':'django.db.backends.sqlite3','NAME':BASE_DIR/'test.sqlite3'}}
AUTH_PASSWORD_VALIDATORS=[{'NAME':'django.contrib.auth.password_validation.MinimumLengthValidator'},{'NAME':'django.contrib.auth.password_validation.CommonPasswordValidator'},{'NAME':'django.contrib.auth.password_validation.NumericPasswordValidator'}]
USE_TZ=True
TIME_ZONE='America/Guayaquil'
DEFAULT_AUTO_FIELD='django.db.models.BigAutoField'
REST_FRAMEWORK={'DEFAULT_AUTHENTICATION_CLASSES':['rest_framework.authentication.TokenAuthentication'],'DEFAULT_PERMISSION_CLASSES':['rest_framework.permissions.IsAuthenticated'],'DEFAULT_SCHEMA_CLASS':'drf_spectacular.openapi.AutoSchema','DEFAULT_PAGINATION_CLASS':'rest_framework.pagination.PageNumberPagination','PAGE_SIZE':50}
SPECTACULAR_SETTINGS={'TITLE':'Consultorio Grupo 01 — Alex Guaman','VERSION':'1.0.0','SERVE_INCLUDE_SCHEMA':False,'ENUM_NAME_OVERRIDES':{
    'TipoDisponibilidadEnum':[('ATENCION','Atención'),('BLOQUEO','Bloqueo')],
    'TipoCuentaContableEnum':[('ACTIVO','Activo'),('PASIVO','Pasivo'),('PATRIMONIO','Patrimonio'),('INGRESO','Ingreso'),('GASTO','Gasto')],
}}

TEMPLATES=[{'BACKEND':'django.template.backends.django.DjangoTemplates','APP_DIRS':True,'OPTIONS':{'context_processors':[]}}]
