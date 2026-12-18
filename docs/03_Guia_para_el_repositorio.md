# Guía breve para el repositorio

Usen este archivo como base de trabajo. No es evidencia de implementación.

## Primer PR: Alex
- Confirmar que no exista ya un repo de este proyecto. Crear uno si hace falta, acordar visibilidad y comprobar acceso del equipo y del docente.
- Cargar o enlazar **SRS T02.01** y **SDD T02.02** con acceso autorizado, documentar requisitos y decisiones DA1 a DA4. No subir datos de pacientes ni credenciales.
- Fijar versiones compatibles, documentar PostgreSQL y la extensión btree_gist si la restricción de Agenda la necesita. Dejar .env.example, esquema/migraciones, datos sintéticos y las instrucciones reproducibles.
- Publicar Swagger/OpenAPI con un mecanismo compatible con DRF. Un ejemplo técnico posible es drf-spectacular; fijar versión al implementar, no asumir que ya está instalado.
- Acordar modelo → repositorio → servicio → controlador en términos de responsabilidades. Durante ejecución, el controlador valida la entrada y llama al servicio; el servicio decide y usa repositorios; los repositorios acceden a los modelos.
- Definir los contratos de actores/perfiles, formato de errores, IDs compartidos, auditoría y estados. Revisar con el grupo los supuestos S1–S4 de la SDD (anulación de comprobante, borrador clínico, receptor obligatorio, relación receptor–paciente).

## Plantilla de issue (una por trabajo entregable)
- Título: G01-XX | módulo | resultado
- Responsable y revisor; RF/RNF aplicables; dependencia de otro módulo
- Qué entra, criterio de aceptación y fecha interna
- PR asociado, evidencia de prueba y estado

## Plantilla de PR
- Issue vinculado y requisitos que cubre
- Qué cambió por capa y qué decisiones del SDD respeta
- Cómo probar localmente; migraciones necesarias y datos sintéticos
- Enlaces a operaciones Swagger, estados de respuesta y evidencia real
- Uso de IA (si corresponde); pruebas ejecutadas y pendientes

## Guion de revisión final
1. Instalación limpia usando el README y PostgreSQL. Revisar acceso al repo y que el tablero muestre contribuciones de los cinco integrantes.
2. Swagger: autenticar y probar desde los servicios publicados; usar únicamente datos ficticios. Registrar operación exacta, RF, escenario, resultado observado, y evidencia.
3. Probar concurrencia real en dos solicitudes y reversión ante fallas en PostgreSQL. Confirmar permisos y auditoría, no solo el flujo exitoso. RF11 exige 401 sin sesión y 403 si no hay permiso para esa identidad; probar la configuración de DRF elegida.
4. Documentar cuáles RNF se probaron. RNF03 exige 20 usuarios, 10 000 citas y una prueba de 10 minutos con al menos 95 % de consultas objetivo en 2 s o menos; una demo no lo verifica. RNF04 requiere restauración real; RNF05 requiere medición mensual; RNF06 y RNF08 dependen de pruebas de usuarios/interfaz. Si no se midieron, indicar alcance y pendiente sin alterar la SRS. No hacer despliegue público con datos reales.
5. Preparar PDF individual según la guía; conservar evidencia del envío de cada quien.

## Registro de IA (copiar por interacción real)
- Herramienta y fecha:
- Parte de la tarea y fragmento (ruta/líneas o PR):
- Prompt:
- Respuesta obtenida:
- Análisis crítico (máx. 100 palabras): ¿respeta capas?, ¿maneja errores y validaciones?, ¿qué se aceptó, corrigió o descartó?
- Prueba ejecutada o evidencia:
- Si se usó ChatGPT para esta planificación, registrar ese apoyo según corresponda, sin presentarlo como generación de código.
