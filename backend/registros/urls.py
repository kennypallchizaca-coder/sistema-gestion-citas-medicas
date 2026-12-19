from django.urls import path
from . import views as v
urlpatterns=[
    path('pacientes/',v.Pacientes.as_view()),
    path('pacientes/<int:pk>/',v.PacienteDetalle.as_view()),
    path('pacientes/<int:paciente_id>/receptores/',v.Receptores.as_view()),
    path('pacientes/<int:paciente_id>/receptores/<int:pk>/',v.ReceptorDetalle.as_view()),
    path('colaboradores/',v.Colaboradores.as_view()),
    path('colaboradores/<int:pk>/',v.ColaboradorDetalle.as_view()),
    path('colaboradores/<int:pk>/desactivar/',v.ColaboradorDesactivar.as_view()),
    path('medicos/',v.Medicos.as_view()),
    path('medicos/<int:pk>/',v.MedicoDetalle.as_view()),
    path('medicos/<int:pk>/desactivar/',v.MedicoDesactivar.as_view()),
]
