from django.urls import path
from . import views

urlpatterns = [
    path('consultations/', views.ConsultationList.as_view(), name='consultation-list'),
    path('consultations/<int:pk>/', views.ConsultationDetail.as_view(), name='consultation-detail'),
    path('consultations/<int:pk>/close/', views.ConsultationClose.as_view(), name='consultation-close'),
    path('consultations/<int:pk>/amendments/', views.ConsultationAmendmentCreate.as_view(), name='consultation-amendment-create'),
    path('patients/<int:patient_id>/history/', views.PatientHistory.as_view(), name='patient-history'),
    path('patients/<int:patient_id>/history/timeline/', views.PatientTimeline.as_view(), name='patient-timeline'),
    path('consultations/<int:pk>/prescriptions/', views.PrescriptionCreate.as_view(), name='prescription-create'),
    path('prescriptions/', views.PrescriptionList.as_view(), name='prescription-list'),
    path('prescriptions/<int:pk>/', views.PrescriptionDetail.as_view(), name='prescription-detail'),
    path('consultations/<int:pk>/medical-orders/', views.MedicalOrderCreate.as_view(), name='medical-order-create'),
    path('medical-orders/', views.MedicalOrderList.as_view(), name='medical-order-list'),
    path('medical-orders/<int:pk>/', views.MedicalOrderDetail.as_view(), name='medical-order-detail'),
    path('medical-orders/<int:pk>/print/', views.MedicalOrderPrint.as_view(), name='medical-order-print'),
    path('consultations/<int:pk>/certificates/', views.CertificateCreate.as_view(), name='certificate-create'),
    path('certificates/', views.CertificateList.as_view(), name='certificate-list'),
    path('certificates/<int:pk>/', views.CertificateDetail.as_view(), name='certificate-detail'),
    path('certificates/<int:pk>/annul/', views.CertificateAnnul.as_view(), name='certificate-annul'),
]
