# LUMI

Proyecto de desarrollo de un robot seguidor de personas.

El desarrollo técnico se guía por el alcance, los incrementos, las historias de usuario y los criterios de aceptación definidos en la gestión del proyecto.


## Organización del repositorio

Consulta [la guía de estructura](Agents/estructura-repo.md) para conocer la finalidad y el contenido de cada carpeta. Las instrucciones para agentes comienzan en [AGENTS.md](AGENTS.md).

## Base técnica preliminar

El MVP valida enrolamiento, identidad, seguimiento y distancia sobre superficies lisas, con procesamiento local. El transporte de cargas significativas y los terrenos irregulares quedan para futuras iteraciones.

- [Alcance y aceptación](docs/alcance.md)
- [Arquitectura propuesta](docs/arquitectura.md)
- [Evaluación de IA](docs/evaluacion-ia.md)
- [Fuentes y decisiones pendientes](docs/fuentes-y-pendientes.md)
- [Flujo ODD para agentes](Agents/ODD.md)


## Integración 0.10.0 — app, ROS y dos drivers

[Guía de ejecución y verificación](docs/trabajo/integracion-010.md). Arranque único en NUC con `python herramientas/iniciar_robot.py --perfil simulacion`, después de cargar Jazzy y el entorno. Firmware L2 con LPWM derecho GPIO18; perfiles seco/potencia explícitos. Código integrado y compilado localmente; puesta en marcha física pendiente.
