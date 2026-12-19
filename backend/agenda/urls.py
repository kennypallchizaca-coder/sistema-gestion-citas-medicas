from django.urls import path
from .views import Disponibilidades, DisponibilidadDetalle, Reservas, ReprogramarCita, CancelarCita, ConsultaCitasCedula

urlpatterns = [
    path('v1/pacientes/<str:cedula>/citas', ConsultaCitasCedula.as_view()),
    path('agenda/citas/', Reservas.as_view()),
    path('agenda/citas/<int:pk>/reprogramar/', ReprogramarCita.as_view()),
    path('agenda/citas/<int:pk>/cancelar/', CancelarCita.as_view()),
    path('agenda/disponibilidades/', Disponibilidades.as_view()),
    path('agenda/disponibilidades/<int:pk>/', DisponibilidadDetalle.as_view()),
]
