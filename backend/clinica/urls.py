from django.urls import path
from . import views

urlpatterns = [
    path('consultations/', views.ConsultationList.as_view(), name='consultation-list'),
    path('consultations/<int:pk>/', views.ConsultationDetail.as_view(), name='consultation-detail'),
    path('consultations/<int:pk>/close/', views.ConsultationClose.as_view(), name='consultation-close'),
    path('consultations/<int:pk>/amendments/', views.ConsultationAmendmentCreate.as_view(), name='consultation-amendment-create'),
    path('patients/<int:patient_id>/history/', views.PatientHistory.as_view(), name='patient-history'),
    path('consultations/<int:pk>/prescriptions/', views.PrescriptionCreate.as_view(), name='prescription-create'),
    path('prescriptions/', views.PrescriptionList.as_view(), name='prescription-list'),
    path('prescriptions/<int:pk>/', views.PrescriptionDetail.as_view(), name='prescription-detail'),
]
