# Sistema de Gestión de Citas Médicas

Backend para la gestión de un consultorio ambulatorio de una sola sede, desarrollado por el Grupo 01 para Ingeniería de Software, T02.03.

## Estado del proyecto

La infraestructura y el módulo de seguridad de Alex Guaman están implementados. Incluyen autenticación, usuarios, perfiles, parámetros y auditoría. Se verificaron 14 pruebas automatizadas con PostgreSQL y el flujo de GitHub Actions. El módulo de registros de Miguel Vanegas (pacientes, receptores, colaboradores y médicos; RF04–RF06) está implementado y en revisión en el [PR #15](https://github.com/kennypallchizaca-coder/sistema-gestion-citas-medicas/pull/15), con 33 pruebas propias y 47 en total con PostgreSQL ([evidencia](backend/registros/README.md#evidencia)). En la rama `feature/registros`, los módulos de agenda, clínica y caja solo tienen su README, a la espera de la implementación de cada responsable.

## Empezar

1. Seguir [la instalación y configuración](docs/INSTALACION.md).
2. Consultar [el reparto y las indicaciones para contribuir](docs/CONTRIBUIR.md).
3. Tomar la [tarea correspondiente en GitHub](https://github.com/kennypallchizaca-coder/sistema-gestion-citas-medicas/issues) y trabajar en una rama propia.

Todas las indicaciones están reunidas en [docs](docs/README.md).

## Tecnologías

Python 3.12, Django, Django REST Framework, PostgreSQL y drf-spectacular para OpenAPI y Swagger. Las versiones utilizadas están fijadas en [requirements.txt](backend/requirements.txt).

## Organización

```text
backend/
  config/       Configuración y rutas de Django
  core/         Usuarios, perfiles, parámetros y auditoría
  registros/    Módulo de Miguel Vanegas
  agenda/       Módulo de José Vanegas
  clinica/      Módulo de Geovanni Zuñiga
  caja/         Módulo de Daniel Guanga
  docs/         OpenAPI y evidencias técnicas
docs/           Guías, planificación, backlog e informes PDF
scripts/        Generación de documentos
.github/        Pruebas automáticas y plantillas
```

## Equipo

| Integrante | Responsabilidad |
|---|---|
| Alex Guaman | Infraestructura, seguridad, configuración e integración |
| Miguel Vanegas | Pacientes, receptores, médicos y verificación integrada |
| José Vanegas | Disponibilidad y citas |
| Geovanni Zuñiga | Consulta, historia y documentos clínicos |
| Daniel Guanga | Caja, contabilidad y reportes |

## Documentación y entrega

- [Índice de documentación](docs/README.md)
- [Backlog con tareas del grupo](docs/02_Backlog_editable.csv)
- [Verificación y evidencia de pruebas](backend/docs/VERIFICACION.md)
- [Informe de Alex](backend/docs/ENTREGA_ALEX.md)
- [PDF individual de Alex](docs/T02_03_Grupo01_GuamanAlex.pdf)

La SRS, la SDD y la plantilla oficial no estaban entre los archivos recibidos. La integración del sistema completo depende de los módulos del equipo.
