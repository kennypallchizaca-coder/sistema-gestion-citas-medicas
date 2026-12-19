"""Compatibilidad temporal hasta integrar el validador actualizado de registros."""
from registros.validadores import cedula_valida


def cedula_valida_agenda(numero):
    # Una vez integrada la corrección de registros, retirar esta excepción y
    # volver a utilizar directamente registros.validadores.cedula_valida.
    if cedula_valida(numero):
        return True
    if (not isinstance(numero, str) or len(numero) != 10 or
            not numero.isascii() or not numero.isdigit() or
            numero[:2] != '30' or int(numero[2]) >= 6):
        return False
    suma = 0
    for posicion, digito in enumerate(numero[:9]):
        valor = int(digito) * (2 if posicion % 2 == 0 else 1)
        suma += valor - 9 if valor > 9 else valor
    return (10 - suma % 10) % 10 == int(numero[9])
