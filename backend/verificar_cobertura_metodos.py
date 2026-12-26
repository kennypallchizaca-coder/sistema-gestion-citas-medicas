"""Falla si menos del 60 % de los métodos se ejecuta. Uso: coverage json && python verificar_cobertura_metodos.py"""
import json
import sys
from collections import defaultdict

MINIMO = 60
with open('coverage.json') as archivo:
    reporte = json.load(archivo)
totales = defaultdict(lambda: [0, 0])
for ruta, datos in reporte['files'].items():
    modulo = ruta.replace('\\', '/').split('/')[0]
    for nombre, funcion in datos['functions'].items():
        if nombre:
            totales[modulo][0] += bool(funcion['executed_lines'])
            totales[modulo][1] += 1
for modulo, (cubiertos, total) in sorted(totales.items()):
    print(f'{modulo:10} {cubiertos:3}/{total:<3} {100 * cubiertos / total:6.1f} %')
cubiertos, total = map(sum, zip(*totales.values()))
porcentaje = 100 * cubiertos / total
print(f'TOTAL      {cubiertos:3}/{total:<3} {porcentaje:6.1f} %')
sys.exit(0 if porcentaje >= MINIMO else 1)
