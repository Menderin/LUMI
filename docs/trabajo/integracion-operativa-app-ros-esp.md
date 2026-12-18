# Plan de integración operativa: app, visión, ROS 2 y dos IBT-2

Fecha: 2026-12-12. Estado: plan técnico, pendiente de implementación y validación integrada. Este documento actualiza el plan del 2026-12-09; no cambia firmware ni habilita salidas.

## Resultado y evidencia actual

El usuario confirma que el problema de movimiento era de asignación/conexión de pines y entrega el código que usan. Cambio confirmado: LPWM derecho pasa de GPIO10 a GPIO18. No se afirma que GPIO10 esté averiado. El ensayo demuestra movimiento informado por el operador, no velocidades, frenado, corriente máxima ni integración ROS validados.

Se adopta el histograma HSV para identificar al enrolado y se mantiene OpenVINO person-detection-0202 como detector. Otros identificadores quedan como evidencia histórica. NUC Ubuntu24.04, i3-1115G4/8GB, cámara USB, 10FPS de proceso y dos hilos de inferencia. Android0.9 conserva WebRTC y enrolamiento; agregar control operativo requerirá otra versión de APK, conservando0.9 como respaldo.

Consulta previa: GitHub feat/pipeline-percepcion en d93f8e5; HU de integración Backlog y HU de pérdida To Do. Trello todavía contiene referencias a Pi5/PID que deben reconciliarse con gestión; no se modificaron tarjetas.

## Tecnologías elegidas para implementar

| Parte | Tecnología | Motivo |
| --- | --- | --- |
| NUC | Ubuntu24.04, ROS2 Jazzy, Python3.12/rclpy | Instalados y creación de nodo comprobada por operador; reutiliza visión y supervisor |
| Percepción | Python, OpenCV, OpenVINO CPU e histograma HSV/Bhattacharyya | Código existente, galería fija, umbral/margen configurados; no reentrenar ni cambiar identificador |
| App | Android nativo Java y receptor WebRTC existentes | Reutiliza selección, revisión, vídeo y acciones; sin migrar a web, Electron o Flutter |
| Vídeo | WebRTC local VP8, implementación actual | Mantener una sola captura y el transporte ya probado; vídeo separado de las órdenes |
| App→NUC | HTTP local8080, acciones/estado versionados | ROS vive en NUC: Android pide acciones al gateway, no publica directamente al DDS |
| NUC→ESP | USB serie115200, contrato con sesión, secuencia, CRC y caducidad | Reutiliza el enfoque del banco USB; ESP no necesita AP ni micro-ROS |
| ESP32-S3 | C++ con Arduino-ESP32, versión del core del ensayo exitoso por registrar | Conservar la capa de salidas comprobada y adaptar el protocolo, sin cambiar a MicroPython |

La primera compilación usará Arduino IDE y la misma versión del core que funcionó. Registrar versión, placa, tamaño de flash y USB CDC antes de fijar una compilación reproducible. No actualizar el core durante el diagnóstico. PlatformIO puede incorporarse después con esa compatibilidad comprobada; no asumir que el entorno ESP-IDF antiguo compila un sketch Arduino. No hace falta Conan para este firmware.

Mantener los ejecutables históricos ESP-IDF/Wi-Fi y Arduino de banco separados de la nueva entrada integrada. Aprovechar reglas y pruebas del protocolo USB, no copiar la lógica de tickets UDP del banco Wi-Fi como otro transporte simultáneo.

## Cableado vigente para la adaptación

| Señal | Driver izquierdo | Driver derecho |
| --- | --- | --- |
| RPWM | GPIO17 | GPIO9 |
| LPWM | GPIO16 | **GPIO18** |
| R_EN | GPIO15 | GPIO11 |
| L_EN | GPIO7 | GPIO12 |

GPIO0 BOOT será parada de software de ensayo, no parada de emergencia física certificada. Dos IBT-2/BTS7960, uno por lado y dos motores en paralelo por salida. R_IS/L_IS no son enables y no se usan para mandar movimiento. Mantener polaridad/inversión por lado como configuración comprobable. Preservar suministro lógico5V verificado, referencias comunes y distribución de potencia existente revisada; no llevar potencia por USB/GPIO. La fuente de30A sigue sin confirmarse en esta conversación; no asumirla instalada.

Las tablas antiguas GPIO10 derecho o GPIO4/5/6/8 izquierdo son históricas; no utilizarlas para el nuevo firmware. No actualizar automáticamente los sketches históricos: su código reproduce esos ensayos, no el cableado integrado vigente.

## Arquitectura ROS mínima

```text
Android ──HTTP acciones/estado── gateway en NUC
   ↑                               │
   └────────WebRTC vídeo───────────┤
                      cámara única + visión + sesión
                                   │ /percepcion/objetivo
                                   ▼
                     supervisor ROS (autoridad única)
                                   │ /base/consigna
                                   ▼
                       puente USB ROS en NUC
                                   │ tramas USB
                                   ▼
                     ESP C++ → dos IBT-2 → 4 motores
```

| Nodo/componente | Recibe | Publica/decide |
| --- | --- | --- |
| lumi_vision + gateway, mismo proceso de captura | Cámara y acciones HTTP | Observaciones y estado de enrolamiento; solicitudes de modo/manual al supervisor; vídeo para Android |
| lumi_supervisor, proceso separado | Identidad, solicitudes de app, frescura, telemetría y condiciones de parada | Modo, autorización y única consigna permitida para la base |
| lumi_puente_serie, proceso separado | Consigna del supervisor | Tramas USB y feedback de la ESP; no arbitra identidad ni modifica modos por iniciativa propia |
| Firmware ESP, sin nodo ROS completo | Tramas válidas y vigentes | PWM/dirección, reposo antes de inversión, corte local y telemetría de lo aplicado |

No duplicar cámara ni propietario de galería. La sesión de enrolamiento sigue en visión; el modo y la habilitación física pertenecen al supervisor. El gateway no puede escribir directamente al puerto serie. No remapear /simulacion/cmd_vel hacia actuación real.

## Contratos iniciales y unidades

Mantener `/percepcion/objetivo` y `/percepcion/estado` actuales: JSON validado v1 en std_msgs/String, con identidad, estado, galería, sesión, secuencia y timestamp original. No llamar probabilidad a la distancia HSV. Evolucionar a mensajes propios cuando el contrato esté estabilizado, sin hacerlo requisito de la primera prueba.

Para la primera actuación usar `/base/consigna`, JSON validado/versionado en std_msgs/String: sesión de control, secuencia, tiempo de emisión, origen manual/seguimiento, habilitación y consignas izquierda/derecha **en milésimas de duty**. No expresarlas como m/s: faltan encoders y calibración del mezclador físico. El puente de banco actual basado en TwistStamped exige geometría/velocidad de referencia que no están medidas; no rellenarlas con números inventados. Conservar ese puente como banco y adaptar una ruta de duty explícita al controlador operativo. Mantener un solo publicador autorizado de consignas.

El contrato USB L1 existente limita a ±200 milésimas (20%). El ensayo entregado usa153/255, aproximadamente600 milésimas (60%). No mandar600 a un receptor L1 ni cambiar unidades silenciosamente. Propuesta: contrato **L2**, conservando delimitación, CRC, boot/seq/deadline y modos parar/rearmar/consigna, con telemetría v2 que anuncie límites y dry_run. Actualizar ambos extremos y sus pruebas juntos; rechazar mezcla de versiones. Perfil seco por defecto, límite físico explícito por perfil.60% es referencia del ensayo, no PWM automático permanente ni límite de corriente.

`/base/estado` informa versión/boot, secuencia aceptada, armado, dry_run, consignas solicitadas/aplicadas, razón de parada y límites. No publicar odometría o velocidad real si no hay medición. ACK de recepción no equivale a movimiento mecánico exitoso.

Gateway: POST de modo/habilitación/consigna manual con ID de sesión/gesto, secuencia y caducidad; devolver solicitud aceptada/rechazada y correlacionar confirmación real desde feedback. Reintentos idempotentes: una respuesta perdida no debe repetir un movimiento antiguo. GET de estado integra visión, modo, base y fallos. El STOP se procesa prioritariamente, sin esperar cámara ni revisión de galería.

## Modos y convivencia de app e IA

- DETENIDO: arranque, reconexión o fallo; sin rearme automático.
- MANUAL: solo un gesto activo y con renovación reciente autoriza mando. El joystick no compite con seguimiento. Requiere modo explícito, base rearmada y estado de visualización/cámara válido para esta teleoperación de laboratorio; no necesita usuario enrolado.
- ENROLAMIENTO/REVISIÓN: motores deshabilitados. Confirmar solo deja LISTO; no inicia marcha.
- SEGUIMIENTO: requiere inicio separado, identidad vigente y condiciones de distancia/parada comprobadas. Solo el supervisor transforma la observación en consigna.
- PERDIDO/AMBIGUO: solicitar cero/deshabilitar y seguir capturando desde posición detenida. Recuperar tres coincidencias permite ofrecer Reanudar, no mover automáticamente. Nueva captura o galería invalida autorización previa.

Cambiar de modo manda cero y exige la habilitación correspondiente. App en segundo plano, gesto soltado/cancelado, cambio de red, error o pérdida de renovación invalidan el mando manual; reconectar restaura datos, no movimiento. No activar automáticamente el seguimiento para suplir desconexión del operador.

Para giro manual conservar lo probado: izquierda→lado izquierdo quieto/derecho adelante; derecha→contrario. Giro sobre eje solo como acción manual explícita: consignas opuestas. No añadir rotación autónoma de búsqueda.

## Adaptación del código del usuario

Conservar funciones de salidas por lado, ceros/enables al arrancar y mapa confirmado. Refactorizar magnitud y sentido por separado para aceptar consignas firmadas limitadas y rampas de mando. Verificar que configuración PWM se inicia correctamente y fijar resolución/frecuencia para la versión del core instalada.

Sustituir switch WASD y pulsos fijos500ms por parser USB acotado y máquina de estados. Recibir consignas renovadas sin descartar toda orden mientras hay movimiento. La caducidad reemplaza la duración fija del pulso como condición normal de continuidad. Mantener límite de ensayo opcional, separado de la vigencia de comunicaciones.

`limpiarBuffer()` no sirve como protocolo de integración: puede tirar una parada o una trama nueva. Parsear líneas con longitud máxima, CRC, secuencia, sesión y plazo. Cola de última consigna, sin movimientos pendientes por ejecutar. No renovar watchdog con bytes o tramas inválidas.

Si se invierte un lado, llevarlo a cero, esperar el reposo de200ms usado en el ensayo y aplicar únicamente una consigna todavía vigente. Procesar STOP/fallos durante reposo. Una consigna vencida no se ejecuta al terminar ese tiempo; refrescar la consigna puede mantener la petición actual, nunca reproducir una antigua. Parar en todo momento tiene prioridad sobre rampas.

## Frecuencias y cortes: valores de arranque para medir

Visión10Hz, supervisor/USB20Hz. Joystick: solicitud reciente aproximadamente10Hz mientras esté accionado. Referencia inicial para caducidad del gesto300ms; estado/vídeo no cuentan como renovación del gesto. Observación visual350ms del simulador, con marca original. Caducidad USB local como máximo250ms y deadline por trama, a verificar juntos con la medición de ida/vuelta y carga.

Estos límites son propuestas de ensayo, no tiempos de frenado certificados. El timeout de150ms del puente antiguo debe reconciliarse con el nuevo contrato, sin ampliarlo para tapar errores. Medir cadena completa captura→decisión→USB→PWM y respuesta mecánica por separado. Cada capa mantiene su reloj/local de recepción apropiado; un heartbeat del NUC no vuelve reciente una imagen o gesto viejo.

## Distancia y avance automático

Primero integrar manual desde app y orientación del objetivo; estar centrado no autoriza avance. Fase de orientación automática con linear implícita cero hasta validar distancia.

El tamaño del recuadro puede ensayarse como estimador calibrado a1,5m por usuario y montaje, comprobando1,2/1,5/1,8m y oclusiones; no es una distancia segura ya validada. Guardar estimación y validez, invalidar recortes truncados/oclusiones o cambios no fiables, y no avanzar cuando falte validez. Un IR binario es veto por obstáculo cercano, no identificación ni medida del usuario a1,5m. Su incorporación requiere confirmar modelo/niveles y pruebas.

No dar por implementado PID o evitación de obstáculos por unir nodos. Para habilitar avance en seguimiento, primero cerrar método de distancia y condiciones de parada en prueba supervisada. Los ensayos de mando manual pueden progresar sin esa función, con el operador como conductor.

## Implementación por entregas verificables

| Etapa | Trabajo | Criterio de salida |
| --- | --- | --- |
| 1 Firmware USB | Nuevo sketch integrado Arduino, pines vigentes, L2, habilitación, reversa, watchdog y dry_run | Probar CRC, replay, versión, reinicio, caducidad y STOP sin potencia; después ambos lados elevados y cada sentido |
| 2 Puente/supervisor | Ruta explícita de duty, modos, límites y feedback; mantener simulación independiente | Cero al arrancar/cambiar modo; perder USB/proceso no rearma; rechazar gesto/observación vieja |
| 3 App manual | Habilitar interfaz manual en nueva versión, renovar gesto y mostrar feedback real | Avance/curvas/giro explícito y parada al soltar, pasar a segundo plano o perder red; primero ruedas elevadas |
| 4 Visión integrada | Mantener detector/HSV/enrolamiento; llevar observación al supervisor operativo | Confirmar galería sin marcha; pérdida/ambiguo→cero; recuperación requiere acción; comprobar cruces sin potencia |
| 5 Seguimiento físico | Distancia validada, límites/rampas y veto de obstáculos según montaje | Recorrido limitado supervisado; registrar distancia, paradas, sustituciones, tiempo y consumo; después ensayo prolongado |

La próxima implementación concreta es etapa1 y etapa2 en seco; la app manual sigue sobre ese contrato. No empezar activando motores desde el servidor de cámara ni enlazando directamente un tema de simulación.

## Verificación documental y pendientes

Plan redactado tras leer puente, protocolo, firmware ESP-IDF, servidor móvil y supervisor simulado. Esta entrega no adapta todavía código ejecutable, no compila/flashea y no habilita motores. Preservar ensayos previos y trabajo local pendiente.

Antes de implementar físicamente: registrar versión Arduino-ESP32/placa de la compilación exitosa, puerto USB estable preferiblemente /dev/serial/by-id, orientación por lado, suministro actual y disponibilidad de corte físico/sensores. No se exige aprobación adicional para implementar software seco ya autorizado; el plan precede la adaptación pedida.

Guardar rosbag/JSONL de observaciones, solicitudes, decisiones y telemetría con tiempos/commit/configuración; datos personales y vídeo en datos/ fuera de Git. La app muestra estado solicitado y aplicado por separado. Evidencia sintética, dry_run y física deben distinguirse en el informe.


## Ejecución del plan

[Guía de implementación0.10.0](integracion-010.md): entregas1–4 implementadas en código con pruebas locales; firmware seco/potencia y APK compilados. Falta validación DDS en NUC, teléfono, enlace físico y etapa5. No declarar pruebas del robot completadas por la compilación.
