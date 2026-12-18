# Contexto actual de LUMI

Actualizado el 18 de diciembre de 2026. Proyecto académico de Víctor Jopia y Vicente Riveros, Universidad Católica del Norte, Coquimbo. Profesor y validador, Dr. Juan Bekios Calfa.

## Plataforma y comportamiento

NUC i3-1115G4, 8 GB RAM, Ubuntu Desktop 24.04, Python 3.12 y ROS 2 Jazzy. Logitech C925e montada vertical, imagen girada 90 grados. Detección OpenVINO person-detection-0202, CPU, dos hilos y 10 FPS. Identificación por histograma, con perfiles clásico y ropa. El perfil ropa excluye marcadores y representa colores acromáticos. Distancia mediante ArUco ID0 de 180 mm y calibración óptica del montaje.

Android nativo Java 0.10.13 ofrece vídeo WebRTC, selección de persona, enrolamiento y mando. El NUC administra el hotspot. Tres procesos separan visión/gateway, supervisor ROS y puente USB L2. La ESP32-S3 ejecuta Arduino C++ y controla dos BTS7960, con dos motores por lado en paralelo. Pines RPWM/LPWM/R_EN/L_EN, izquierdo 17/16/15/7 y derecho 9/18/11/12.

El enrolamiento multizona toma diez segundos por posición y tres segundos de traslado, hasta ochenta recortes por zona. Revisar la galería precede a confirmarla. Confirmación e inicio de seguimiento son acciones separadas. La galería permanece fija durante seguimiento. No incorporar búsqueda mediante giros sin un cambio solicitado y verificado.

## Evidencia y límites

El usuario informó demostración y aceptación del MVP el 17 de diciembre. La batería original de identidad tiene 39 fotogramas con objetivo y 16 sin objetivo, sin distractores anotados. Sus resultados no cuantifican las mejoras posteriores de máscara ni la fiabilidad general. PCA y CNN se conservan como comparación histórica, CC-PPCA quedó pendiente de una galería de otra persona.

Las pruebas automatizadas comprueban lógica y contratos. No equivalen a nueva ejecución en hardware. El código conserva una condición de validación de distancia para seguimiento en suelo. El parámetro --ensayo-elevado se utiliza exclusivamente con ruedas en el aire. El retroceso por ArUco es opcional, con límite temporal y comprobaciones propias.

No hay evasión de obstáculos ni control de velocidad medido. La fuente informada era de 12 V y 5 A. No asumir batería ni fuente de 30 A.

## Documentación y cierre

Leer [índice documental](../docs/README.md), [instalación](../docs/instalacion.md) y [manual](../docs/manual-usuario.md). Las decisiones Raspberry, L298N y ESP como punto Wi-Fi son históricas.

El usuario integrará los cambios en main y generará allí el ZIP final. Antes de afirmar el estado remoto, comprobar la rama y el commit del clon disponible. No hacer commit, push o merge solo por actualizar documentación. El plazo comunicado para entrega es lunes 21 de diciembre de 2026.
