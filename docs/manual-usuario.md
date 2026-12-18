# Manual de usuario · LUMI

Leer primero [instalación](instalacion.md). Ejecutar los comandos desde la raíz de LUMI. Antes del arranque, conectar cámara y ESP, activar el hotspot y comprobar el firmware instalado. La app 0.10.13 mantiene la cámara visible y agrupa conexión y acciones en dos menús.

## Arrancar y cerrar

Para ver la cámara y probar la interfaz con base simulada, sin ESP, ejecutar lo siguiente.

```bash
bash herramientas/lumi.sh iniciar --perfil simulacion --camara 0 --giro-camara 90 --perfil-histograma ropa
```

Simulación sigue requiriendo cámara y pesos. Para USB sin potencia, cargar firmware seco y ejecutar lo siguiente, sustituyendo el puerto por el encontrado en instalación.

```bash
bash herramientas/lumi.sh probar --puerto /dev/serial/by-id/usb-1a86_USB_Single_Serial_5B8F034182-if00
bash herramientas/lumi.sh iniciar --perfil seco --puerto /dev/serial/by-id/usb-1a86_USB_Single_Serial_5B8F034182-if00 --camara 0 --giro-camara 90 --perfil-histograma ropa
```

Ejecutar la prueba serie con el launcher y monitor serie cerrados. En seco, las consignas pueden cambiar pero las salidas aplicadas son cero. Para cerrar toda la cadena usar Ctrl+C, o desde otra terminal de este mismo proyecto ejecutar `bash herramientas/lumi.sh detener`.

## Preparar ESP y motores

Abrir en Arduino IDE `firmware/controlador/integrado_l2/integrado_l2.ino`, conservando `control_l2.hpp` junto al sketch. La versión documentada es Arduino-ESP32 2.0.17, placa ESP32-S3 con flash de 16 MB y USB CDC habilitado al arranque. Confirmar que coincide con la placa física. El sketch tiene `LUMI_ENABLE_POWER 0` para seco. Para cargar potencia cambiar explícitamente esa definición a `1` antes de compilar. Cargar con fuente de motores apagada, ESP por USB y sin unir fuentes de 5 V. Cerrar el monitor serie antes de conectar el NUC.

| Driver | RPWM | LPWM | R_EN | L_EN |
| --- | --- | --- | --- | --- |
| Izquierdo | 17 | 16 | 15 | 7 |
| Derecho | 9 | 18 | 11 | 12 |

Cada BTS7960 alimenta dos motores en paralelo. GND de lógica y potencia es común. VCC lógico y alimentación B+/B− del motor tienen funciones distintas. Ver `hardware/conexiones/` para el cableado. La fuente comprobada era de 12 V y 5 A. El PWM no limita corriente. BOOT sirve como parada de software y el corte físico debe quedar accesible.

PlatformIO es alternativa al IDE. Desde `firmware/controlador/integrado_l2/` ejecutar `pio run -e seco` o `pio run -e potencia`, y agregar `-t upload --upload-port PUERTO` para cargar. Los scripts `lumi.sh flashear` requieren un paquete binario con manifiesto específico, que no viene generado por el código fuente. Para esta entrega utilizar el IDE o compilar con PlatformIO.

## Calibración ArUco

Cerrar LUMI para liberar la cámara. Activar el entorno con `source .venv-practica/bin/activate`. Imprimir en carta al 100 %, sin ajustar a página.

```bash
python -m pip install -r software/percepcion/aruco/requirements-impresion.txt
python -m software.percepcion.aruco imprimir --papel carta --salida datos/aruco/impresos
python -m software.percepcion.aruco calibrar --camara 0 --giro-camara 90 --salida datos/aruco/calibracion-01
```

Imprimir `charuco-5x7-30mm.pdf` para calibrar y `marcador-0-180mm.pdf` para la persona. Medir los cuadrados de 30 mm y el lado negro del marcador de 180 mm. Montar planos, sin reflejos. En calibración mostrar el tablero en centro y bordes con diferentes inclinaciones y distancias. C guarda una vista, S calcula y guarda, ESC cancela. Tomar 20–30 vistas variadas, con al menos doce esquinas detectadas por vista. La calibración es óptica y se reutiliza mientras no cambien cámara, óptica, resolución o giro. No requiere colocar a cada persona a 1,5 m de nuevo.

Comprobar distancia independiente con cinta desde lente al centro del marcador. Repetir en distintas distancias, cada toma en otra carpeta.

```bash
python -m software.percepcion.aruco distancia --camara 0 --giro-camara 90 --calibracion datos/aruco/calibracion-01/calibracion.json --solo-aruco --lado-m 0.18 --id 0 --real-m 1.5 --salida datos/aruco/comprobacion-15
```

La calibración real del laboratorio está en el NUC, fuera de Git. El ZIP no incluye fotos de calibración ni una calibración universal. Rehacerla para otro montaje. Ver [protocolo detallado](trabajo/piloto-aruco.md).

## Probar la cadena con ruedas elevadas

Con firmware de potencia ya cargado y las ruedas efectivamente en el aire, ejecutar lo siguiente.

```bash
bash herramientas/lumi.sh iniciar \
  --perfil potencia \
  --puerto /dev/serial/by-id/usb-1a86_USB_Single_Serial_5B8F034182-if00 \
  --camara 0 --giro-camara 90 \
  --calibracion-aruco datos/aruco/calibracion-01/calibracion.json \
  --aruco-lado-m 0.18 --aruco-id 0 \
  --perfil-histograma ropa --limite 1000 --ensayo-elevado
```

`1000` representa el 100 % máximo solicitado, condicionado por el límite del firmware. Para diagnosticar con menor PWM, usar otro valor entre 1 y 1000. El código conserva una condición de validación de distancia para seguimiento en suelo. No usar `--ensayo-elevado` para eludirla con el robot en el piso. La aceptación de la demo reportada por el equipo no elimina automáticamente ese bloqueo de software.

## Usar la app

1. Entrar a «Ver tu robot», elegir Wi-Fi Lumi y conectar al NUC. Confirmar vídeo y estado conectado. Los detalles técnicos muestran procesamiento y enlace.
2. En «Controla tu robot», elegir Manual y habilitar una vez. Mover el joystick, soltar para detener y probar ambos sentidos. Los giros adicionales permiten rotación sobre el eje. La reconexión no reanuda el movimiento por sí sola.
3. Para Automático, detener primero, elegir enrolar y tocar a la persona en el vídeo. Durante el enrolamiento debe quedar una sola persona visible. Llevar la tarjeta ArUco plana en el pecho y mantener el cuerpo encuadrado.
4. Seguir las instrucciones de captura. Tras la preparación se graban diez segundos en centro, tres de traslado, diez en izquierda, tres de traslado y diez en derecha. Girar despacio en cada posición. Las pérdidas puntuales omiten muestras y no cancelan todo el vídeo.
5. Revisar todas las páginas de recortes. Se requieren al menos doce válidos por zona, hasta ochenta por zona. Confirmar si identidad y cobertura son correctas. Repetir o cancelar si falló. Confirmar deja «Listo».
6. Iniciar seguimiento como acción separada. Si se pierde el objetivo, revisar estado, identidad, marcador y distancia antes de reanudar con la acción que ofrezca la app. «Detener robot» siempre permanece accesible.

El perfil `ropa` excluye el marcador de las muestras tanto al enrolar como al reconocer. La tarjeta puede mantenerse colocada. La máscara no segmenta toda la ropa ni elimina todo el fondo. Para comparar con el método anterior iniciar con `--perfil-histograma clasico` y crear una nueva galería.

## Comportamiento esperado

La posición horizontal determina la corrección de dirección. La zona central actual es aproximadamente 30–70 %, con histéresis. La distancia ArUco determina la marcha. Con medida válida, el avance crece desde 1,3 m hasta alcanzar el límite a 1,8 m. A 1,5 m la consigna es aproximadamente el 40 % del límite. Distancia inválida o fuera del intervalo operativo produce parada. Las consignas aplicadas son PWM, no m/s. Identidad inválida, ambigüedad y datos caducados impiden el avance normal.

La opción adicional `--retroceso-aruco` habilita un ensayo de retroceso si un marcador previamente asociado al usuario está bajo 1,2 m. Puede continuar hasta 1,3 m, dura como máximo dos segundos y limita el retroceso a 600 milésimas. Tiene comprobaciones independientes de proximidad cuando el cuerpo deja de verse. Requiere seguimiento previamente autorizado. No detecta obstáculos traseros. Sus pruebas automatizadas no equivalen a validación física.

## Diagnóstico

| Síntoma | Comprobación |
| --- | --- |
| App no conecta | Hotspot activo, dirección correcta y servidor abierto. Probar `curl --max-time 3 http://127.0.0.1:8080/api/estado` en el NUC |
| Local funciona, móvil no | Revisar Wi-Fi del teléfono y reparar con `sudo bash herramientas/instalar_red_lumi.sh`, sin desactivar firewall |
| Puerto 8080 ocupado | Ejecutar `bash herramientas/lumi.sh detener` desde el clon correcto y revisar registros |
| Sin base vigente | USB persistente correcto, ESP alimentada, monitor cerrado, telemetría actual |
| Permission denied USB | Grupo dialout y nueva sesión |
| La cámara abre mal | Confirmar índice con `v4l2-ctl --list-devices`, cerrar procesos anteriores y reiniciar |
| OpenCV sin ventana por SSH | Las herramientas gráficas se abren en la sesión Desktop del NUC. El servidor se controla por la app |
| Manual funciona, IA no | Revisar modo, habilitación, identidad, distancia, bloqueo de validación y motivo del supervisor |
| Distancia inválida | Giro y resolución de calibración, lado real de tarjeta, ID, encuadre, reflejos o ID duplicado |

Para ver JSON completos cargar Jazzy y ejecutar `ros2 topic echo /control/estado --once --full-length` y lo mismo para `/base/estado`. Los registros están en `datos/procesados/robot-*/`, con `ejecucion.json`, `supervisor.log`, `usb.log` y `vision.log`. Galerías y vídeos se guardan en `datos/enrolamientos/`. Conservar esos datos localmente y respaldarlos con autorización de participantes.
