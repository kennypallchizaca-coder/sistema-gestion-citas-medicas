from django.urls import path,include
from drf_spectacular.views import SpectacularAPIView,SpectacularSwaggerView
from core.views import Login,Users,UserDetail,Parameters,Audit
urlpatterns=[path('api/auth/login/',Login.as_view()),path('api/users/',Users.as_view()),path('api/users/<int:pk>/',UserDetail.as_view()),path('api/parameters/',Parameters.as_view()),path('api/audit/',Audit.as_view()),path('api/schema/',SpectacularAPIView.as_view(),name='schema'),path('api/docs/',SpectacularSwaggerView.as_view(url_name='schema')),path('api/',include('registros.urls')),path('api/',include('agenda.urls')),path('api/caja/',include('caja.urls')),path('api/clinica/',include('clinica.urls'))]
