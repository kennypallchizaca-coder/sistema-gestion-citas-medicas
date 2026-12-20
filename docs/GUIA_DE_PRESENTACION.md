# Guía de presentación · Grupo 01

## Qué mostrar

1. **Arquitectura.** El grupo construyó la API de un consultorio de una sola sede, no un SaaS multiempresa. El flujo es URL → vista/serializador → servicio de dominio → repositorio/PostgreSQL.
2. **Demostración.** Use una base limpia con datos ficticios. En Swagger, inicie sesión con la cuenta del perfil que corresponde a cada paso. Registre paciente y médico; habilite disponibilidad; reserve la cita. Abra la consulta en Clínica y ciérrela; muestre su estado e historial. En Caja, cree un comprobante, confirme el movimiento, consulte su asiento y exporte el reporte. Muestre también qué devuelve la API a un perfil sin permiso.
3. **Pruebas.** Abra la ejecución de GitHub Actions correspondiente al commit presentado: migraciones, suite PostgreSQL y validación OpenAPI. Use la [matriz](TRAZABILIDAD_T02_03.md) para señalar evidencia por requisito y la [guía de operación](OPERACION_Y_ACEPTACION.md) para distinguir pruebas de laboratorio de operación real.
4. **Historial.** Abra la pestaña *Commits* del PR de integración. No use un conteo de commits como sustituto de evidencia funcional; muestre la relación entre rama, cambios y prueba.

| Integrante | Bloque | Evidencia de trabajo |
| --- | --- | --- |
| Alex Guaman | Base, usuarios, parámetros, auditoría e integración | Issues #1, #2 y #11 |
| Miguel Vanegas | Pacientes, receptores y médicos | `feature/registros`, PR #15 |
| José Vanegas | Disponibilidad, reserva y cambios de cita | `feature/agenda-jose`, issues #4 y #5 |
| Geovanni Zuñiga | Atención y documentos clínicos | `feature/clinica`, PR #16 |
| Daniel Guanga | Caja y contabilidad | `feature/caja`, PR #13 |

Para revisar la topología en una copia local actualizada:

```bash
git fetch origin
git log --graph --date-order --decorate --oneline origin/main
git log --first-parent --oneline origin/main
git shortlog -sn origin/main
```

El merge commit junta las ramas y conserva los commits originales. No reescribe sus autores ni atribuye a integrantes cambios de integración que no realizaron.
