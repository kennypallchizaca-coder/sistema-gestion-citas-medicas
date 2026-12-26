def cedula_valida(numero):
    """Cédula ecuatoriana de persona natural: 10 dígitos, provincia 01-24 o 30
    (ecuatorianos inscritos en el exterior, Resolución 140 de 2012 del Registro Civil),
    tercer dígito menor que 6 y dígito verificador módulo 10.

    >>> cedula_valida('0102030400')
    True
    >>> cedula_valida('3000000004')
    True
    >>> cedula_valida('0102030405')
    False
    """
    if not isinstance(numero,str) or len(numero)!=10 or not (numero.isascii() and numero.isdigit()): return False
    provincia=int(numero[:2])
    if not (1<=provincia<=24 or provincia==30) or int(numero[2])>=6: return False
    suma=0
    for posicion,digito in enumerate(numero[:9]):
        valor=int(digito)*(2 if posicion%2==0 else 1)
        suma+=valor-9 if valor>9 else valor
    return (10-suma%10)%10==int(numero[9])
