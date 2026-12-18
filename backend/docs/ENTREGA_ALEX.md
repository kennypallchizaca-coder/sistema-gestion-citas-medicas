# Entrega individual de Alex Guaman

Grupo 01 · Ingeniería de Software · T02.03

Repositorio https://github.com/kennypallchizaca-coder/sistema-gestion-citas-medicas

Integrantes según el plan recibido: Alex Guaman, Miguel Vanegas, José Vanegas, Geovanni Zuñiga y Daniel Guanga.

## Implementación entregada

G01-01 incluye Django/DRF, PostgreSQL, migraciones, datos sintéticos mediante seed_demo, README y OpenAPI/Swagger. G01-02 incluye usuarios, perfiles, parámetros y auditoría con controles de acceso en servidor. Se ejecutaron 14 pruebas contra PostgreSQL. El registro completo se conserva en backend/docs/pruebas-postgresql.txt.

G01-11 aporta contratos de integración y un flujo de GitHub Actions para ejecutar pruebas en PostgreSQL. La integración completa depende de los módulos de los otros responsables. Los archivos .github incluyen plantillas de issue y PR.

## Conclusiones de 200 palabras

La implementación del bloque de Alex Guaman estableció una base para el sistema de gestión de citas médicas del Grupo 01. La estructura organiza los modelos, repositorios, servicios y controladores para facilitar la incorporación de los módulos asignados a los demás integrantes. La configuración utiliza PostgreSQL y conserva migraciones reproducibles, dependencias fijadas y documentación de arranque.

La autenticación permite identificar al usuario y aplicar permisos de servidor. La administración de perfiles controla el acceso a usuarios, parámetros y auditoría. Las pruebas verifican la denegación de operaciones no autorizadas, el rechazo de contraseñas débiles, la desactivación de cuentas y la revocación de tokens. También comprueban restricciones de duración y reversión de cambios cuando falla el registro de auditoría.

La documentación OpenAPI describe los servicios disponibles y Swagger facilita su exploración. La bitácora conserva información de cambios sin exponer contraseñas. El historial de pruebas proporciona evidencia verificable del alcance implementado.

La integración grupal requiere incorporar registros, agenda, clínica y caja, además de contrastar los contratos propuestos con la SRS y la SDD originales. La participación de inteligencia artificial quedó declarada y su resultado fue revisado mediante pruebas automatizadas. Esta entrega permite continuar el trabajo colaborativo con una base documentada, comprobable y organizada.

## Anexo de uso de IA

Herramienta utilizada: ChatGPT/Codex.

Prompts de consulta (reformulados):

- ¿Qué método es el más adecuado para desarrollar la funcionalidad del backend y por qué?
- ¿Cómo puedo implementar y automatizar los procesos correspondientes a mi parte del proyecto?
- ¿Cómo puedo verificar que el código funciona correctamente y cumple con los requisitos establecidos?
- ¿Qué mejoras puedo realizar antes de subir los cambios al repositorio?

La inteligencia artificial se utilizó como herramienta de apoyo y orientación técnica durante el desarrollo, la revisión del código y la elaboración del informe.

Análisis crítico: se aceptó la separación por capas y se verificaron permisos, validaciones y transacciones. Se corrigieron la configuración de plantillas requerida por Swagger, la prueba de revocación de tokens y el bloqueo de usuarios durante actualizaciones. Se amplió la cobertura a rollback, restricciones de base y apertura de documentación. Las 14 pruebas se ejecutaron en PostgreSQL. Los roles y contratos proceden del plan disponible y deben compararse con los documentos originales.

## Alcance documental

Este informe usa un formato propio porque la plantilla oficial no estaba entre los archivos proporcionados. Tampoco estaban la SRS T02.01 y la SDD T02.02. No se afirma cumplimiento completo de esos documentos, integración de módulos ajenos, revisión humana cruzada, acceso docente o envío a AVAC. El apellido y nombre se tomaron del plan como Guaman Alex.
