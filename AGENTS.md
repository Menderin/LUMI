# Instrucciones para mantener LUMI

Actualizado el 18 de diciembre de 2026. Este archivo es una guía de trabajo para agentes. El contexto del producto está en docs/ y los antecedentes en docs/trabajo/.

Leer primero [contexto actual](Agents/contexto.md), [estructura](Agents/estructura-repo.md) y [documentación](docs/README.md). La plataforma vigente es NUC Ubuntu 24.04 con ROS 2 Jazzy, ESP32-S3 USB L2, dos BTS7960, Android y reconocimiento HSV + distancia ArUco.

| Trabajo | Guía |
| --- | --- |
| Código e interfaces | [Desarrollo](Agents/desarrollo.md) y [arquitectura](docs/arquitectura.md) |
| Instalación y operación | [Instalación](docs/instalacion.md) y [manual](docs/manual-usuario.md) |
| Datos y experimentos | [Investigación IA](Agents/investigacion-ia.md), [dataset](docs/construccion-dataset.md) y [evaluación](docs/evaluacion-ia.md) |
| Hardware y firmware | [Hardware](Agents/hardware-y-seguridad.md) y [firmware L2](firmware/controlador/integrado_l2/README.md) |
| Evidencia y entrega | [Pruebas](Agents/pruebas.md) y [empaquetado](docs/entrega-proyecto.md) |
| Gestión | [Alcance](Agents/gestion-y-alcance.md), [Git](Agents/git-y-ramas.md) y [registro de trabajo](Agents/ODD.md) |

## Reglas de mantenimiento

- Respetar la petición y autorización actuales. Inspeccionar rama, cambios y archivos antes de editar. Conservar trabajo previo.
- Mantener instrucciones técnicas en Agents/, conocimiento del producto en docs/ y código en sus carpetas. No guardar conversaciones, prompts personales o peticiones genéricas como tareas activas.
- Para cambios sustanciales registrar objetivo, modificaciones y evidencia en docs/trabajo/. La plantilla de Agents/ es una referencia, no una orden pendiente.
- Separar detección, identidad, distancia, supervisor y actuación. Conservar sesiones, secuencias, vigencias y parada. No inferir velocidad medida a partir de PWM.
- Usar datos sintéticos en pruebas. Capturas, galerías, calibraciones y resultados de sesiones permanecen en datos/ fuera de Git, salvo documentos y marcadores de carpeta.
- No asumir validación física por una compilación ni por pruebas unitarias. Distinguir la aceptación comunicada por el equipo de las mediciones disponibles.
- Conservar documentos históricos con fecha y contexto. No tratar una propuesta anterior como configuración vigente.
- Verificar enlaces y pruebas pertinentes antes de entregar. No crear requisitos de trabajo ajenos al pedido ni instalar herramientas por leer estas instrucciones.
- Documentar no autoriza por sí solo commit, push, merge, publicación ni ejecución física. El usuario controla la integración final en main.
