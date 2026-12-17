# Ensayo de retroceso por proximidad ArUco

Solicitud del equipo tras validación con profesor: retroceder si la tarjeta del usuario está por debajo de1,2m, incluso si el histograma deja de reconocer un cuerpo completo.

Se añade una señal independiente de proximidad del marcador, sin declarar identidad válida cuando el histograma falla. El ID debe haberse asociado dentro de la caja de la persona identificada en la galería actual; se exige un único marcador, pose válida y tres medidas consecutivas. Cambiar galería o calibración invalida la asociación. Un marcador sin asociación, duplicado, cortado, demasiado pequeño o con pose inválida no autoriza retroceso.

Opción nueva de arranque --retroceso-aruco, desactivada por defecto. Requiere --calibracion-aruco. El supervisor solo mantiene esta excepción si el seguimiento ya estaba habilitado y conserva ACK y observaciones vigentes. Nunca arma usando solo un marcador ni mueve en manual, espera o enrolamiento.

Entrada: distancia instantánea y mediana ambas inferiores a1,2m y no inferiores a0,3m. Retroceso recto, sin giro, limitado al menor de --limite y600milésimas (60% PWM). Continúa solo mientras ambas medidas estén por debajo de1,3m, con máximo de2s continuos. Al alcanzar1,3m deja de retroceder. Ante pérdida del marcador, identidad y marcador no concluyentes, STOP, pérdida de comunicaciones o límite temporal, no mantener movimiento. El timeout de retroceso desarma y requiere intervención; la recuperación automática existente no lo rearma.

La excepción no permite avanzar ni girar sin identidad. El seguimiento normal conserva sus reglas. Se mantiene el requisito de validación de distancia en suelo; --ensayo-elevado habilita únicamente el ensayo con ruedas en el aire.

No hay detección de obstáculos traseros: este ensayo no acredita seguridad de marcha atrás. Primero comprobar signos con ruedas elevadas; después se deberá validar la maniobra en zona despejada y supervisada. No se ha ejecutado hardware desde este chat.

Firmware L2 actual compatible con consignas negativas; no requiere reflasheo. Los cambios son NUC y estado de app. La app0.10.12 ya muestra la intención y el motivo; una actualización posterior puede destacar el estado de retroceso sin añadir órdenes desde Android.


## Continuidad antes del umbral y recuperación

Si el cuerpo se pierde antes de1,2m, una tarjeta previamente vinculada con medida válida inferior a1,5m permite conservar el seguimiento autorizado pero con consignas cero. Esto evita desarmar antes de poder entrar en retroceso. No se permite avanzar ni girar en esa espera. Si vuelve el cuerpo mientras la sesión visual está perdida, se desarma y utiliza la reanudación normal de la app. Al acabar un retroceso sin cuerpo reconocido se desarma también, preservando ese mismo flujo. Una tarjeta fuera de esa zona o inválida no conserva la excepción.

## Entrega y evidencia

49 pruebas Python correctas: asociación inicial, ausencia de caja sin fingir identidad, ID duplicado, cambio de galería, límites y valores no finitos, espera previa al retroceso, histéresis1,2/1,3m, timeout2s, STOP, caducidad, signos negativos hasta el puente simulado, reanudación normal y regresiones de la integración. No se realizaron pruebas físicas.

APK0.10.13/código32 compilado y firma verificada, igual que0.10.12. Muestra Retroceso por proximidad y utiliza la medida independiente ArUco en ese estado; Detalles técnicos indica si la opción está activa en el NUC. SHA256 del APK:7a49b4f3f40624c8fa84f39168801c2ec23e5299b3be4847b8a6cd278d38f17c. No se ha probado esta actualización en un móvil físico.

Para ensayo con ruedas elevadas, añadir --retroceso-aruco al comando habitual con --calibracion-aruco y --ensayo-elevado. Sin la nueva opción se conserva la parada anterior. No requiere nuevas dependencias ni cambiar firmware.
