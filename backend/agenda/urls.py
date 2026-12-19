from django.urls import path
from .views import Disponibilidades, DisponibilidadDetalle, Reservas

urlpatterns = [
    path('agenda/citas/', Reservas.as_view()),
    path('agenda/disponibilidades/', Disponibilidades.as_view()),
    path('agenda/disponibilidades/<int:pk>/', DisponibilidadDetalle.as_view()),
]
