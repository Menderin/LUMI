# Mando por teclado de dos IBT-2

2026-12-11. Banco independiente autorizado por usuario, no ROS ni app. Usuario informa que nuevos GPIO del derecho funcionaron y asigna al izquierdo el grupo anterior. Confirmar fisicamente que las etiquetas de lado coinciden; no es un cambio automatico al pinout de integracion.

| Senal | Izquierdo | Derecho |
| --- | --- | --- |
| RPWM | GPIO17 | GPIO9 |
| LPWM | GPIO16 | GPIO10 |
| R_EN | GPIO15 | GPIO11 |
| L_EN | GPIO7 | GPIO12 |

R_IS/L_IS sin conexion durante ensayo, VCC5V verificado y masa comun. Motores12V por B+/B-, no a logica. Potencia y capacidad de la fuente deben cubrir ambas parejas; el 60% de PWM no limita corriente. Probar primero elevado y sin carga, corte fisico accesible. Cargar sin potencia de motores. No alimentar el 5V del USB desde otra fuente sin proteccion apropiada.

El sketch anterior era automatico. Este comienza detenido y no mueve hasta recibir orden. Cada lado tiene bandera INVERTIR por si sus motores estan orientados al reves; verificar antes de circular. W ambos adelante, S ambos atras, A izquierdo quieto/derecho adelante, D derecho quieto/izquierdo adelante, Espacio izquierdo adelante/derecho atras, Enter izquierdo atras/derecho adelante.

Arduino recibe W/S/A/D/R/L/X. El programa Python traduce Espacio->R y Enter->L. Ignorar CR/LF en firmware impide que el final de linea automatico de Arduino Monitor dispare un giro. No utilizar monitor serie y teclado simultaneamente: ambos intentan abrir el mismo puerto.

## Ejecucion

Abrir mando_ibt2.ino en Arduino IDE, seleccionar placa ESP32-S3 y cargar con potencia apagada. Cerrar monitor serie despues. Arduino USB CDC On Boot segun conector/placa. Monitor opcional115200 para diagnostico, nunca necesario para mandar.

En PC/NUC instalar pyserial en el entorno correspondiente y ejecutar desde raiz del repo:

```bash
python -m pip install pyserial
python herramientas/teclado_ibt2.py --puerto /dev/ttyACM0
```

En Windows sustituir el puerto por COM real, por ejemplo COM7. Abrir el puerto puede reiniciar la ESP. Q/Esc sale y envia X; X para. BOOT0 para y bloquea movimientos hasta recibir X con BOOT liberado. No usar el mismo puerto desde puente ROS o Arduino monitor.

La terminal no proporciona liberacion de tecla: cada pulsacion activa un pulso de hasta350ms desde la ultima tecla, renovado por repeticion del SO; no prometer parada instantanea al soltar. Puede haber pausa entre primera pulsacion y autorepeticion. Python envia la orden vigente a20Hz y X al terminar el pulso; firmware corta tras250ms sin comandos validos. Cadencias y latencias reales pendientes de medir.

Cambio de sentido con parada y reposo minimo200ms, sin orden almacenada. Maximo5s de movimiento continuo antes de bloquear; soltar y esperar X del cliente o pulsar X permite otro ensayo. El corte PWM no garantiza frenado mecanico instantaneo. Esta proteccion de banco no sustituye parada fisica.

## Verificacion y pendientes

Comparacion de mapa de teclas y signos revisada contra la peticion. No hay compilador ESP32 confirmado ni ensayo fisico ejecutado desde este equipo. Pendientes: compilar/cargar, orientacion individual por lado, fuente con cuatro motores, comportamiento de reposo/caducidad y direccion del chasis. No cambiar umbrales de percepcion, firmware ROS ni APK para este ensayo.
