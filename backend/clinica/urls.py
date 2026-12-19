from django.urls import path
from . import views

urlpatterns = [
    path('consultations/', views.ConsultationList.as_view(), name='consultation-list'),
    path('consultations/<int:pk>/', views.ConsultationDetail.as_view(), name='consultation-detail'),
    path('consultations/<int:pk>/close/', views.ConsultationClose.as_view(), name='consultation-close'),
]
