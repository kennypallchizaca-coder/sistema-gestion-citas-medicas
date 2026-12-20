from .models import Paciente, Receptor, Colaborador, Medico
def pacientes(): return Paciente.objects.order_by('id')
def paciente_by_id(pk): return pacientes().get(pk=pk)
def locked_paciente(pk): return Paciente.objects.select_for_update().get(pk=pk)

def receptores(paciente_id): return Receptor.objects.filter(paciente_id=paciente_id).order_by('id')
def locked_receptor(paciente_id,pk): return Receptor.objects.select_for_update().get(paciente_id=paciente_id,pk=pk)

def colaboradores(): return Colaborador.objects.order_by('id')
def colaborador_by_id(pk): return colaboradores().get(pk=pk)
def locked_colaborador(pk): return Colaborador.objects.select_for_update().get(pk=pk)
def es_medico(pk): return Medico.objects.filter(pk=pk).exists()

def medicos(): return Medico.objects.order_by('pk')
def medico_by_id(pk): return medicos().get(pk=pk)
# activo vive en la tabla de Colaborador: se bloquean ambas filas.
def locked_medico(pk): return Medico.objects.select_for_update(of=('self','colaborador_ptr'),no_key=True).get(pk=pk)
