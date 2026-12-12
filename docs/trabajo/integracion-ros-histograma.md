# Integración NUC–ROS 2–ESP32-S3 con histograma

Actualización 2026-12-12: el [plan operativo app–ROS–ESP](integracion-operativa-app-ros-esp.md) prevalece para firmware, contratos y pines. Izquierdo17/16/15/7 y derecho9/18/11/12; el mapa propuesto el09 siguiente es histórico.

Fecha: 2026-12-09. Estado: plan de integración; no habilita movimiento ni cambia firmware.

## Decisión y resultado esperado

Por indicación del equipo tras la retroalimentación del profesor, el identificador operativo será el histograma HSV. PCA, variantes ecualizadas, CNN Re-ID, CC-PPCA y E1 quedan conservados como experimentos e informe técnico; no se eliminan sus implementaciones ni resultados.

Se mantiene el detector corporal OpenVINO: detectar personas y reconocer al enrolado son etapas diferentes. Perfil inicial NUC: CPU, dos hilos de inferencia, 10 FPS, cámara Logitech C925e a 640×480. El histograma compara H–S de torso y parte inferior con la galería fija mediante Bhattacharyya y mínimo de distancias. Conservar umbral y margen calibrados y su configuración, sin ajustarlos con la evaluación.

La elección es una decisión de integración respaldada por el mejor resultado del piloto: 30/39 aciertos globales y 30/31 con caja compatible, frente a 25/39 PCA Euclídea y 13/39 CNN. Hubo 1/16 falsas aceptaciones y no había distractores anotados. No demuestra todavía robustez frente a cruces. La ecualización probada pertenecía a variantes PCA; no atribuirla al histograma operativo.

## Fuentes y estado comprobado

- Petición del usuario del 2026-12-09: histograma para integración; retirar L298N y usar dos drivers azules.
- GitHub y copia local en `feat/pipeline-percepcion`, HEAD `7bd4cc748930cec137f1a9ad125a0b9886d7df4a`; árbol limpio antes de esta documentación.
- [HU de pérdida y parada](https://trello.com/c/C16M3Pmx): To Do; detección de pérdida completa, integración del corte y ensayos pendientes. La tolerancia temporal aún no está acordada.
- [HU de integración](https://trello.com/c/BpEI6ED0): Backlog. Aún menciona Pi 5 y PID: requiere reconciliación de gestión con NUC e instrumentación real; no se modificó Trello.
- Código existente: [servidor móvil](../../software/percepcion/servidor_movil.py), [sesión](../../software/percepcion/enrolamiento/sesion.py), [zonas simuladas](../../software/control/direccion_simulada.py), [puente y contrato USB](../../software/comunicacion/README.md).

El puente ROS/USB existe como banco independiente; Android y percepción todavía no están integrados con él. La recuperación visual simulada ya exige tres coincidencias consecutivas. Esto no prueba recuperación correcta con distractores ni autoriza rearme físico automático.

## Responsabilidades y conexiones

```text
Android ── Wi-Fi: acciones, estado y vídeo ── NUC Ubuntu 24.04
                                             │
   cámara única → OpenVINO → histograma → supervisor ROS 2
                                             │
                                      puente ROS–USB
                                             │ USB serie
                                          ESP32-S3
                                      ┌──────┴──────┐
                               driver izquierdo  driver derecho
                               2 motores paralelo 2 motores paralelo
```

| Módulo | Responsabilidad | No debe decidir |
| --- | --- | --- |
| Android | Seleccionar persona, enrolar, revisar, iniciar, cancelar y pedir rearme; mostrar vídeo/estado | Identidad final, PWM o rearme automático |
| Visión en NUC, Python | Una captura compartida con la app; cajas, histograma, galería y observación con marca de captura | Mandos directos a motores |
| Supervisor/control ROS 2, Python inicial | Autoridad única de movimiento; validar estado, observación, distancia y caducidad; limitar órdenes | Dar por válida una persona por continuidad de caja solamente |
| Puente USB en NUC | Validar orden, sesión, secuencia y telemetría; traducir al contrato de base | Renovar una orden caducada o inferir identidad |
| ESP32-S3, C++ | PWM por lado, dirección, arranque detenido, corte local por caducidad y telemetría | Ejecutar visión o ROS 2 completo |

ROS 2 Jazzy es la base propuesta para Ubuntu 24.04; comprobar instalación y versiones antes de cambiar el NUC. [Soporte de plataformas, REP-2000](https://www.ros.org/reps/rep-2000.html). Mantener Python 3.12 compatible con `rclpy` y verificar importaciones de OpenCV/OpenVINO en el entorno de integración. No reemplazar el entorno de visión que funciona sin comprobarlo.

No hace falta micro-ROS para esta primera integración: reutilizar USB serie. Wi-Fi transporta vídeo y acciones de la app; la autoridad de movimiento permanece en el NUC. No duplicar la captura con otro proceso ROS que abra la misma cámara.

## Contratos ROS propuestos

Los mensajes nuevos y el supervisor siguientes aún requieren implementación; `/base/cmd_vel`, `/base/estado` y `/base/habilitar_banco` ya aparecen en el puente de banco.

| Interfaz | Emisor → receptor | Contenido y regla |
| --- | --- | --- |
| `/percepcion/objetivo` | Visión → supervisor | Marca de captura, frame_id, sesión/galería, válido/ausente/rechazado/ambiguo, caja, centro x normalizado, distancia de histograma y margen. Distancia métrica separada y validez explícita si llega a medirse |
| `/percepcion/estado` | Sesión → supervisor/app | Espera, enrolando, revisión, listo, siguiendo, perdido; sin confundir listo con habilitación |
| Acciones de sesión | App → dueño de sesión en NUC | Seleccionar, enrolar, confirmar, cancelar, repetir, iniciar y reanudar; usar el mismo estado en app y ROS |
| `/base/cmd_vel` | Supervisor → puente | `geometry_msgs/TwistStamped`: linear.x m/s y angular.z rad/s; otros ejes cero; cola de último comando, sin replay al reconectar |
| `/base/estado` | Puente → supervisor/app | Estado del enlace, armado, reinicio ESP, consignas y motivo de parada; no declarar velocidad medida sin encoders |

Usar colas cortas, profundidad 1 para observaciones y órdenes, sin retención de comandos de movimiento para suscriptores nuevos. Comprobar compatibilidad QoS entre ambos extremos. La QoS no sustituye la validación de edad en la aplicación ni el watchdog de la ESP.

La publicación de control puede ser 20 Hz con observaciones a 10 Hz, pero cada orden debe conservar la edad de la observación original. Un temporizador o heartbeat no vuelve reciente una imagen vieja. Registrar por separado captura, fin de inferencia, decisión, envío y recepción.

El contrato USB L1 existente limita duty a ±200 milésimas y tiene caducidades de banco de 150–250 ms según capa; no equivale al ensayo Wi-Fi anterior al 60 %. Revisar estos límites con la cadencia real, colas y carga del NUC antes de integrar. No ampliarlos ni copiar el 60 % automáticamente para ocultar cortes. Probar pérdida de proceso, cable desconectado, reinicio y órdenes repetidas/vencidas sin potencia.

Sin encoders, el mezclador de velocidades del puente es una aproximación en lazo abierto. Medir separación efectiva y referencia de velocidad; no presentar PWM como velocidad física real ni prometer PID validado.

## Pérdida, búsqueda visual y rearme

1. Confirmar la galería deja el sistema en Listo. Iniciar seguimiento y habilitar la base son acciones posteriores.
2. Identidad válida y reciente permite calcular intención. Ausencia, rechazo, ambigüedad o datos caducados inhiben movimiento.
3. En la primera integración, solicitar parada desde la primera observación no válida; seguir capturando y comparando desde posición detenida. No girar automáticamente para buscar.
4. Tres coincidencias válidas consecutivas son un criterio inicial para mostrar Objetivo recuperado. A 10 FPS representan aproximadamente tres observaciones, no una garantía temporal exacta. Reiniciar el contador ante rechazo, ambigüedad o interrupción de frames; registrar tiempos reales.
5. Recuperar la imagen no rearma motores: pedir confirmación explícita y verificar de nuevo identidad fresca y estado de base al reanudar. La recuperación automática actual se conserva solo para simulación visual.
6. No cambiar la galería durante la búsqueda, enrolar al distractor, elegir la caja mayor ni seguir una caja por IoU como sustituto de identidad.

La HU contempla reducir velocidad durante una pérdida muy breve, pero todavía falta fijar esa ventana. La primera fase propone parada inmediata conservadora; registrar esta diferencia y acordar el comportamiento antes de declarar cumplida toda la HU.

Estar centrado entre 40–60 % del ancho solo significa Alineado. Mantener histéresis lateral existente de tres puntos porcentuales. No permite avanzar por sí solo: falta una medida de distancia validada al objetivo y el tratamiento de obstáculos. Hasta resolverlo, `linear.x=0` en modo integrado; el control lateral se prueba primero como intención simulada. Un sensor frontal puede detectar un obstáculo, no necesariamente la distancia del enrolado.

## Potencia y pines: propuesta pendiente de comprobación

El L298N queda retirado del montaje vigente. Se proponen dos módulos IBT-2/BTS7960 como el azul anterior, un puente completo por lado y dos motores en paralelo en su salida. Confirmar foto/modelo de la segunda placa antes de cerrar el esquema. La cifra comercial 30 A no prueba corriente continua admisible del módulo montado.

| Señal | Driver derecho, conservar esquema anterior | Driver izquierdo, propuesta nueva |
| --- | --- | --- |
| RPWM | GPIO17 | GPIO4 |
| LPWM | GPIO16 | GPIO5 |
| R_EN | GPIO15 | GPIO6 |
| L_EN | GPIO7 | GPIO8 |

Son números GPIO de la ESP32-S3, no posiciones del adaptador. Confirmar disponibilidad, cableado real y compatibilidad eléctrica antes de cargar firmware. GPIO0 queda para BOOT. Los archivos antiguos con L298N usan señales distintas: no cargar ese firmware en este circuito. Cada salida M+/M− alimenta solo la pareja de su lado; ajustar polaridad de cada motor para avance común y documentar inversión lógica de cada lado.

Verificar niveles de entrada y tipo de buffer de las placas: no asumir que cualquier módulo a 5 V reconoce 3,3 V con margen garantizado. Arranque y fallo deben dejar PWM cero y enables deshabilitados, también durante reset; definir resistencias y alimentación según placa real. No aplicar 5 V a GPIO de la ESP.

Última fuente informada: Proskit TE-5305, 12 V y hasta 5 A. La fuente futura de 30 A era una propuesta, no una instalación confirmada. Verificar suministro actual y corriente combinada de cuatro motores, fusibles, cables, disipación y corte físico de potencia. Distribuir potencia fuera de protoboard/Dupont. Masa común de señales sin llevar corriente de motores por la ESP; alimentación lógica regulada y sin retorno de 5 V al USB.

## Secuencia de implementación y aceptación

| Paso | Trabajo | Evidencia para pasar al siguiente |
| --- | --- | --- |
| 1. Pérdida y recuperación visual | Histograma actual, cámara/app, sin motores. Objetivo solo, oclusión con silla, salida/reentrada, escena vacía. Con compañero: distractor solo y cruces en ambos sentidos | Vídeo y decisiones con referencia humana; cuándo se pierde, candidato elegido, falsas aceptaciones y tiempo hasta recuperación. Cero sustituciones observadas para esa tanda; cualquier sustitución obliga a revisar antes de integrar |
| 2. ROS sin potencia | Adaptar visión/sesión al supervisor, cola de último mensaje, marcas temporales y parada; reutilizar puente USB en dry_run | Confirmar no inicia movimiento al aprobar galería, pérdida inmediata, no rearma por reconectar, rechazo de mensajes viejos y corte independiente al matar procesos |
| 3. ESP y dos drivers | Confirmar esquema/pines; adaptar capa de salidas C++ conservando contrato, watchdog y rearme | Compilación y pruebas lógicas; después ensayo autorizado con ruedas elevadas, un lado cada vez, dirección, reset y corte. Revisar estado de las cuatro ruedas, incluida la avería trasera derecha informada anteriormente |
| 4. Integración física limitada | Supervisor con límites medidos, distancia validada y parada física disponible; zona despejada y supervisión | Medir parada eléctrica y frenado mecánico por separado, corriente/temperatura, pérdida de objetivo/enlace y rearme. Luego recorrido y ensayo prolongado; no declarar autonomía de 30 min por una prueba breve |

Prioridad de hoy: paso 1 y contrato/implementación seca del paso 2. Se puede preparar ROS mientras se organizan las capturas; no hace falta abrir otra comparación de identificadores. Si no hay compañero, probar oclusión y reentrada hoy y dejar cruces como pendiente explícito.

Guardar datos personales/vídeos bajo `datos/` excluido de Git. Registrar commit, configuración, galería, iluminación y geometría; eventos y tiempos en CSV/JSONL, resultados agregados en documentación. Etiquetas humanas independientes de predicciones. Usar clips de evaluación para evaluar, no recalibrar umbrales.

## Registro y siguiente paso

- Completado en este turno: lectura del código de sesión/puente, consulta GitHub/Trello y planificación documental.
- Pendiente: implementar adaptador ROS/supervisor, firmware de dos módulos azules y ejecutar las pruebas anteriores. No se instalaron paquetes, flasheó la ESP ni movieron motores.
- Datos a comprobar al comenzar en laboratorio: ROS instalado (`printenv ROS_DISTRO` y `/opt/ros`), modelo de ambos drivers, fuente vigente, estado de cuatro motores, disponibilidad de distancia/encoders y cableado real. No son motivos para frenar la preparación de software sin potencia.


## Implementación de la primera fase ROS

Ver [visión y supervisor en simulación](vision-ros-simulacion.md): adaptador optativo implementado, con temas separados de la base real y reanudación manual. Verificación sintética local; intercambio ROS y cámara en NUC pendientes. El puente USB y la potencia aún no están conectados a la visión.
