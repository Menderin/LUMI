# Ensayo aislado del driver derecho IBT-2

2026-12-11. Peticion: diagnosticar el lado derecho con Arduino y GPIO17/16/15/7. GitHub feat/pipeline-percepcion en d93f8e5 y HU de hardware Doing consultados. No se modifica el firmware integrado ni se flashea hardware.

## Antes del codigo: revisar los nombres de las entradas

El usuario dijo R_IS=GPIO15 y L_IS=GPIO7. Si la conexion es literalmente esa, no ejecutar este sketch: son salidas de corriente/fallo, no enables. Con potencia apagada, mover los cables a R_EN y L_EN leyendo la serigrafia real. La foto muestra un IBT-2 pero los cables impiden confirmar cada contacto. No inferir correspondencia por color o posicion del conector.

| IBT-2 derecho | Conexion de ensayo |
| --- | --- |
| RPWM | GPIO17 |
| LPWM | GPIO16, confirmar cable real |
| R_EN | GPIO15 |
| L_EN | GPIO7 |
| R_IS / L_IS | Sin conectar para esta prueba |
| VCC | 5 V regulados para logica, comprobados en el pin real |
| GND | GND de ESP y referencia comun con B- |
| B+ / B- | +12 V / negativo DC de fuente de motores |
| M+ / M- | Pareja derecha en paralelo, con polaridades verificadas |

VIN no es una salida de 5 V garantizada por cualquier placa: comprobar pin/polaridad/tension con USB. Nunca conectar B+ de 12 V a VCC o GPIO. Evitar unir fuentes de 5 V externas con USB sin circuito apropiado. El negativo DC no significa tierra de proteccion de red.

En la foto el buffer parece marcado 74HC244D. No asumir margen garantizado de entradas a 3,3 V con todo modulo a 5 V; si el cableado es correcto y persiste el fallo, verificar niveles/interfaz o adaptacion con el responsable del laboratorio. No alimentar GPIO con 5 V ni deducir que el driver esta roto por un unico ensayo.

## Uso

1. Fuente de motores apagada durante cableado y carga. Desconectar tambien la potencia del driver izquierdo durante este ensayo: el sketch solo controla cuatro GPIO derechos y no garantiza el estado de otras conexiones.
2. Abrir prueba_derecha_ibt2.ino desde su carpeta en Arduino IDE, seleccionar la placa ESP32-S3 y puerto real. Para USB nativo, habilitar USB CDC On Boot si el monitor serie lo requiere. No cargar automaticamente al conectar.
3. Comprobar correspondencia EN/IS. Ruedas elevadas, cableado firme y corte de fuente accesible; energizar solo el ensayo autorizado.
4. Monitor serie a 115200. Esperar 1 s. Enviar H y despues F: un pulso de 500 ms al 60%. F es un sentido electrico, no avance del chasis confirmado. S detiene/deshabilita; el tiempo final no depende de recibir otro comando.
5. Esperar 1 s, H y B para el sentido opuesto. Sin ciclos ni cambio automatico de sentido. No mantener pulsadas teclas ni enviar secuencias largas.

PWM153/255 no limita la corriente ni demuestra que la fuente o el modulo soporten ambos motores. No aumentar PWM para corregir enables mal conectados. El timeout es de software, no una parada fisica certificada. No lleva Wi-Fi ni ROS.

## Diagnostico posterior

Si no gira: medir B+ respecto a B- y VCC respecto a GND; confirmar niveles EN durante el pulso, referencias comunes y caida de fuente. Si gira un solo sentido, revisar primero LPWM/RPWM y ambos enables. Si una rueda gira y la otra no, revisar bornera, terminales, motor y polaridad individual. Las medidas de PWM con multimetro son promedios, no amplitud instantanea. Una prueba individual de motor, cambiando conexiones con potencia apagada, ayuda a separar fallo de motor de canal/driver.

## Verificacion

Codigo preparado para analogWrite de Arduino-ESP32, rango por defecto 0–255. No se encontro compilador Arduino/PlatformIO disponible en PATH; no se afirma compilacion ESP32 ni prueba fisica. Pendiente comprobarla con la version del core del operador en Arduino IDE.

Referencias: [pinout de IBT-2, Universidad de Jonkoping](https://mechanics.ju.se/Mechatronics/BTS7960.html), [analogWrite Arduino-ESP32](https://docs.espressif.com/projects/arduino-esp32/en/latest/libraries/ledc.html).

## Actualizacion: prueba automatica con pines alternativos

El usuario confirma R_EN/L_EN correctos y solicita descartar asignacion de GPIO tras probar motores individuales y juntos con fuente. El sketch vigente sustituye la version serial anterior: RPWM=GPIO9, LPWM=GPIO10, R_EN=GPIO11, L_EN=GPIO12. Esta tabla prevalece sobre la anterior solo para este ensayo. No se modifica el mapa de integracion ROS ni del lado izquierdo. Confirmar pines libres y usar numeracion GPIO del chip, no posicion del borne; los GPIO9–12 estan expuestos como I/O en DevKitC-1 segun Espressif.

Arranque automatico 8 segundos tras encendido/reset, tres ciclos: sentido R 500 ms, pausa 2 s, sentido L 500 ms y pausa 2 s; termina deshabilitado. BOOT cancela y queda enclavado hasta reset. PWM153/255 (60%), no limita corriente. No requiere monitor ni comandos seriales; monitor115200 opcional para ver fases. La espera inicial no detecta que se encienda tarde la fuente: iniciar la secuencia por RESET solo cuando el montaje este preparado. Fuente apagada al cargar/recablear; potencia del lado izquierdo desconectada y ruedas elevadas.

Este ensayo no demuestra que los pines anteriores estuvieran averiados. Alimentacion correcta y medidas medias de multimetro no garantizan amplitud/forma de PWM, nivel logico reconocido ni referencias de masa. Si falla nuevamente, separar GPIO/adapter, habilitacion, interfaz 3,3 V del ESP con buffer del modulo, suministro de potencia y etapa de salida, en lugar de seguir cambiando pines o subir PWM. Sin compilacion ESP32 ni movimiento observados desde herramientas.

Referencia de pines: https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide_v1.0.html
