# Ensayo de ambos lados solo con monitor serie

Usuario pide eliminar dependencias del PC y mandar con monitor Arduino, 2026-12-11. Mapa izquierdo17/16/15/7 y derecho9/10/11/12 (RPWM/LPWM/R_EN/L_EN). Banco independiente; no ROS ni firmware integrado.

Monitor115200, enviar una orden cada vez. Puede usar Nueva linea o Ambos NL y CR: CR/LF se ignoran deliberadamente para que Enter al enviar W no provoque un giro adicional. Q giro sobre eje izquierdo, E giro sobre eje derecho; espacio tambien derecho si el monitor transmite espacios sin quitarlos. W/S avance/retroceso, A izquierdo quieto y derecho adelante, D contrario. X para y descarta lo que ya este recibido; C misma accion con nombre de limpieza. No limpia texto aun no enviado desde el PC ni usa Serial.flush (que espera transmision, no vacia RX).

Cada orden aceptada produce500ms y parada automatica. Se descartan movimientos durante pulso/reposo; no se almacenan ni prolongan. Reposo200ms antes de siguiente pulso, BOOT cancela y mientras esta presionado descarta entrada. Cambiar inversion por lado si montaje lo requiere. No arranque automatico. Esta version sustituye solo el ensayo; no necesita script ni pyserial.

Cargar/cablear sin potencia de motores. Primer ensayo con ruedas elevadas y fuente adecuada a cuatro motores; PWM60% no limita corriente. Mantener corte fisico accesible. No se ha compilado para ESP32 ni movido hardware desde herramientas; pendiente Arduino IDE y verificacion real de sentidos. Archivo revisado para correspondencia de teclas/pines y git diff --check.

## Diagnostico: W funciona en cuatro ruedas; S solo en derecho

Reporte del operador: las cuatro ruedas avanzan con W, pero S solo mueve pareja derecha. Revision: S usa mover(-PWM,-PWM) y el mismo procedimiento por lado; no existe rama que omita retroceso izquierdo. Con banderas de inversion falsas, esa orden activa LPWM izquierdo GPIO16 y LPWM derecho GPIO10, con respectivos RPWM cero. No atribuir causa a software, buffer residual o GPIO averiado sin medicion.

Se agregan ordenes aisladas: 1 izquierdo adelante, 2 izquierdo atras, 3 derecho adelante y 4 derecho atras; mismos500ms/60%, sin cambio de pines. Muestra consigna PWM por lado, no velocidad ni señal medida. Si2 no mueve al izquierdo pero1 si, confirmar la ruta GPIO16->LPWM y ambos enables en el conector real. Con potencia apagada, intercambiar exclusivamente los dos cables RPWM/LPWM en el driver izquierdo permite discriminar si el fallo sigue la orden/fuente GPIO o la entrada fisica del modulo; los sentidos se invierten durante esa prueba y se debe restaurar cableado despues. No intercambiar alimentaciones ni salida de motores para esta comprobacion. Verificar tambien umbral logico del buffer a5V frente a3,3V ESP si persiste, sin subir PWM por defecto.

Cambios de diagnostico revisados en fuente y diff; sin compilacion/mediciones fisicas desde herramientas. Para esta prueba del banco no se cambia ROS ni reconocimiento.
