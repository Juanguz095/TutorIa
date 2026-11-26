# Prompts documentados y resultados de TutorIA

Este registro conserva las especificaciones funcionales utilizadas para construir la demostración. Los prompts se presentan en forma profesional y separan responsabilidades, restricciones y criterios de aceptación. Actualmente los datos, identificadores y resultados son sintéticos.

## 1. Modelo de riesgo

**Prompt**

> Actúa como ingeniero de datos. Implementa en Python un modelo didáctico de riesgo académico con validación temporal por semestre. Genera datos sintéticos reproducibles, reserva periodos posteriores para construir la etiqueta de ausencia de matrícula, elimina desenlaces por conocer y separa entrenamiento, validación y prueba por tiempo. Entrena una regresión logística con variables explicables y compara su capacidad de priorización con una regla basada en promedio previo menor que 11. Exporta el modelo, el historial y métricas en formato estructurado.

**Restricciones**

- Las variables deben existir antes de obtener el desenlace.
- Los resultados no deben presentarse como evidencia de desempeño real institucional.
- El ranking debe ser determinista y limitado por semestre.

**Resultado**

Regresión logística con `promedio_previo`, `creditos_aprobados_previos`, `cursos_repetidos` y `carga_actual`. En la prueba del semestre 13, el modelo obtuvo ROC-AUC de 0,8769 y priorizó 13 abandonos simulados dentro de las 20 alertas; la regla priorizó 12.

## 2. Harness de validación

**Prompt**

> Diseña un harness determinista para validar los datos de entrada, el resultado del modelo y la evidencia asociada antes de exponerla por la API. Usa errores estructurados, evita aceptar campos numéricos inválidos, detecta filas duplicadas y confirma que cada señal pertenezca al esquema aprobado y coincida con el registro. Toda alerta debe quedar bloqueada para contacto directo y marcada como pendiente de aprobación humana.

**Resultado**

El harness v2 expone identificadores de error, valida filas y casos, incorpora trazabilidad de origen y modelo, y devuelve `REQUIRES_HUMAN_APPROVAL`. Se añadieron pruebas unitarias e integración de FastAPI.

## 3. API FastAPI

**Prompt**

> Implementa una API local para consultar alertas, calcular casos desde n8n y administrar una cola persistente de revisión. Valida entradas con Pydantic, carga el artefacto entrenado al iniciar y aplica el harness a cada cálculo. Devuelve errores estructurados, permite consultar por semestre y registra una sola vez por estudiante y semestre.

**Resultado**

Se mantienen `GET /health`, `GET /cases`, `POST /events`, `GET /review-queue` y `POST /review-queue`. El registro acepta pequeñas diferencias de redondeo entre el cálculo generado y el enviado a revisión.

## 4. Flujo n8n

**Prompt**

> Construye un flujo operativo con ejecución manual y programada. Solicita casos a FastAPI con reintentos y timeout, valida que la respuesta contenga casos completos y que el harness haya habilitado revisión humana. Separa los casos, los registra en la cola persistible, consulta el estado resultante y genera un resumen con identificador de ejecución y trazabilidad.

**Resultado**

El flujo `n8n/tutoria_revision.json` incorpora disparadores manual y periódico, validación, reintentos para llamadas críticas y consulta de la cola. La ejecución no autoriza contacto automático con estudiantes.

## 5. Aplicación Android

**Prompt**

> Crea una interfaz Android Kotlin/XML orientada a consulta académica. Incluye búsqueda de estudiantes, selección de periodo, filtro de alertas, ficha individual y registro local de alumnos. Separa los datos sintéticos locales de la cola remota. Conserva estados de carga y error y evita presentar una estimación como decisión final.

**Resultado**

La aplicación incluye buscador, periodos, listado de alertas, ficha de estudiante y almacenamiento SQLite. Se probó con compilación e instalación por USB contra FastAPI.

## 6. Registro académico Android

**Prompt**

> Amplía la app con un formulario controlado para crear y editar registros locales. Valida identificador, periodo y indicadores académicos; permite limpiar un registro solo con una acción explícita y muestra los datos persistidos sin mezclar alertas remotas con registros locales.

**Resultado**

El formulario administra alumnos en SQLite y conserva la separación entre datos locales, cálculos y cola de revisión.

## 7. Guías de comportamiento

**Prompt**

> Redacta guías modulares con roles explícitos para validación de datos, evaluación de riesgo, interpretación académica, revisión normativa, seguridad y preparación de evidencia. Define ejemplos correctos e incorrectos, distingue observación de estimación y exige aprobación humana antes de cualquier contacto.

**Resultado**

Se añadieron seis archivos `SKILL.md` y un índice. Las guías no sustituyen una política institucional ni permiten inferencias personales no respaldadas.

## Evidencia verificable

- [Código de entrenamiento](../servidor/modelo.py)
- [Harness](../servidor/harness.py)
- [API](../servidor/api.py)
- [Pruebas del servidor](../servidor/tests/)
- [Flujo de revisión n8n](../servidor/n8n/tutoria_revision.json)
- [Índice de skills](../servidor/SKILLS_INDEX.md)

Las métricas corresponden exclusivamente a datos sintéticos. Una evaluación con datos reales requiere autorización institucional, definición acordada de deserción, revisión de sesgos y evaluación temporal fuera de muestra.
