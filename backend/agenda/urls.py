from django.urls import path
from .views import Disponibilidades, DisponibilidadDetalle

urlpatterns = [
    path('agenda/disponibilidades/', Disponibilidades.as_view()),
    path('agenda/disponibilidades/<int:pk>/', DisponibilidadDetalle.as_view()),
]
