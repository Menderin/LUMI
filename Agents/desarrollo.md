# Desarrollo de software y firmware

## Límites y contratos

Mantener lógica de IA separada de transporte ROS y de actuación. El reconocimiento produce observaciones con tiempo de captura, candidato, puntuación y validez; el control decide movimiento; firmware opera motores y detecta comandos caducados. No tratar la puntuación de una distancia como probabilidad sin calibración.

Antes de integrar, documentar unidades, signos, frecuencia, caducidad, estados inválidos y respuesta ante fallos. Consultar los contratos implementados en software/comunicacion/ y software/control/ y la arquitectura actual antes de cambiarlos.

## Lenguajes y herramientas

Python 3.12 y rclpy para visión, supervisor y puente en NUC. C++ Arduino para ESP y Java para Android. No reescribir inferencia en C++ por intuición.

ROS 2 vive en el computador Linux; un microcontrolador necesita firmware propio. La integración vigente usa USB serie L2. Los nodos se ejecutan como módulos Python desde la raíz. No requiere micro-ROS, colcon ni Conan para operar esta entrega.

Fijar versiones después de verificar plataforma, compatibilidad y licencias. Mantener manifiestos y comandos reproducibles cuando existan; no crear comandos de ejecución ficticios. .venv es local y no se versiona; revisar compatibilidad del intérprete con ROS antes de crearlo.

## Convenciones iniciales

Usar nombres descriptivos, Python snake_case, parámetros con unidades y configuración fuera de lógica. Comentar decisiones físicas o matemáticas no evidentes. Validar medidas y tiempos antes de actuar. No incluir pesos grandes, capturas personales, secretos, cachés o compilaciones en Git.

Comprobar cambios con pruebas pertinentes y documentar fallos. No ocultar una prueba fallida ni afirmar ejecución en hardware sin haberla realizado.
