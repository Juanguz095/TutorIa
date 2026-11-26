# TutorIA

Demo de seguimiento académico con datos sintéticos. Incluye la app Android, FastAPI, el modelo de riesgo de deserción, el flujo n8n, el harness y el agente de evidencia.

- [Servidor y ejecución local](servidor/README.md)
- [Prompts y resultados](docs/PROMPTS_Y_RESULTADOS.md)
- [Índice de skills](servidor/SKILLS_INDEX.md)

Abre `android/` en Android Studio. Con FastAPI activo en la PC, usa `adb reverse tcp:8000 tcp:8000` para conectar el dispositivo seleccionado. El emulador también puede intentar `10.0.2.2:8000`.

Importa `servidor/n8n/tutoria_revision.json` en n8n. El flujo solicita las alertas y las registra en la cola de revisión. Las predicciones, el historial y los códigos de alumno son sintéticos.

La app permite registrar y editar estudiantes en la base de datos local de Android. Las alertas del servidor se consultan por separado.

## Estado actual

- `servidor/harness.py` valida datos, casos, señales y aprobación humana.
- `servidor/api.py` expone trazabilidad y errores estructurados.
- `servidor/n8n/tutoria_revision.json` incluye disparadores manual y periódico, reintentos y consulta de la cola.
- `servidor/tests/` contiene pruebas del harness, la API y el contrato del flujo.

Los datos reales no están incluidos. Para usarlos se debe implementar una fuente autorizada, consentimientos, una definición institucional de deserción, controles de privacidad y evaluación de sesgo antes de desplegar el sistema.
