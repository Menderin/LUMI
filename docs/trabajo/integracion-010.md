# Integración LUMI 0.10.0: operación y verificación

Implementación del plan aprobado el2026-12-12. Código y artefactos locales; pruebas físicas y DDS real en NUC pendientes. No se flasheó ni energizó hardware desde herramientas.

## Qué está conectado en código

Android0.10.0 conserva WebRTC/enrolamiento y agrega panel manual desplegable con joystick, giro sobre eje, habilitación y DETENER. Se comunica por HTTP con el gateway del mismo proceso que captura e identifica. Tres nodos ROS: visión/gateway, supervisor y puente USB L2. No hay enlace directo app→ESP ni micro-ROS.

Histograma HSV es el único identificador que se construye al aprobar galería en modo operativo; PCA y CNN permanecen en los bancos históricos. Una sola cámara, perfilOpenVINO10FPS/dos hilos. Confirmar galería no habilita motores.

Cableado vigente: izquierdo RPWM17/LPWM16/R_EN15/L_EN7; derecho RPWM9/LPWM18/R_EN11/L_EN12. La corrección GPIO18 sustituye GPIO10. BOOT0 es parada de software, no parada física certificada.

## Entorno y arranque único en el NUC

Sincronizar primero los archivos de esta entrega, conservando cambios locales. El ZIP de código contiene rutas relativas al repo y no incluye datos ni pesos. `git pull` solo traerá estos cambios después de que el equipo los publique; no se hizo commit/push automáticamente.

En terminal:

```bash
cd /home/lumi/Desktop/Lumi
source /opt/ros/jazzy/setup.bash
source .venv-practica/bin/activate
python -m pip install -r software/percepcion/requirements-robot.txt
python -m pip check
python herramientas/iniciar_robot.py --perfil simulacion
```

Cerrar servidores anteriores que ocupen cámara oTCP8080. El launcher comprueba dependencias, puerto HTTP y puerto USB cuando corresponde. Crea los tres procesos, registra sus salidas y los detiene si uno termina. Ctrl+C solicita STOP y cierra la cadena. No configura ni reemplaza el AP de NetworkManager.

Simulación utiliza base sintética, sin puerto serie ni salidas. Permite probar el flujo completo app/visión/ROS; las consignas solicitadas pueden ser no nulas pero las aplicadas son cero. El launcher debe ejecutarse con el Python3.12 compatible con rclpy, después de cargar Jazzy.

Hardware seco:

```bash
python herramientas/iniciar_robot.py --perfil seco --puerto /dev/serial/by-id/IDENTIFICADOR_REAL
```

Hardware con actuación, después de probar firmware seco y ambos sentidos elevados:

```bash
python herramientas/iniciar_robot.py --perfil potencia --puerto /dev/serial/by-id/IDENTIFICADOR_REAL
```

Sustituir el identificador; no copiarlo literalmente. También se admite puerto real /dev/ttyACM0 con riesgo de cambio de numeración. El launcher solo autodetecta si hay un único by-id. Perfil potencia arranca DETENIDO y requiere modo/habilitación desde app. `--limite 600` es máximo60%, no corriente máxima; firmware impone su propio techo600. No usar los mensajes /simulacion/* para actuar.

Conservar `--parametros RUTA` si se estaba usando un fichero calibrado. Los valores por defecto siguen siendo los provisionales anteriores, no nueva calibración. `--sin-webrtc` permite diagnóstico JPEG si se selecciona también JPEG en Android.

### Red

HTTP8080 y medios UDP50000–50009, como0.9. Ahora el acceso se repara automáticamente en cada arranque, tanto del launcher como del servidor de visión directo. Una sola instalación en el NUC:

```bash
cd /home/lumi/Desktop/Lumi
sudo bash herramientas/instalar_red_lumi.sh
```

Después iniciar normalmente como usuario lumi; no ejecutar Python con sudo ni agregar --preparar-red. El instalador copia un reparador fijo protegido por root y autoriza únicamente ese comando sin argumentos, sin contraseña por arranque. El launcher prepara una vez la red y evita repetirlo en su proceso de visión.

El reparador crea una cadena propia, permite únicamente TCP8080/UDP50000–50009 desde wlo1/origen10.42.0.0/24 hacia10.42.0.1, y recoloca el salto al principio de INPUT. El resto de reglas/políticas, SSH y NAT se conservan. No se desactiva el firewall ni se eliminan bloqueos ajenos. Si AP/permisos no están listos, el arranque falla con mensaje antes de lanzar los procesos.

--preparar-red se conserva por compatibilidad, pero ya es el valor por defecto. --sin-preparar-red omite el paso expresamente para diagnóstico; no corrige accesibilidad. El helper y autorización sobreviven al reinicio, y las reglas se recrean al iniciar LUMI. [Detalles y comprobaciones](firewall-arranque.md).

Prueba local y desde navegador móvil:

```text
http://10.42.0.1:8080/api/estado
```

En NUC usar también localhost. JSON local correcto no prueba acceso desde el teléfono. DETENER usa ruta y ejecutor independientes del procesamiento de cámara.

## Firmware Arduino y compilación

Proyecto: firmware/controlador/integrado_l2/. Abrir integrado_l2.ino en Arduino IDE. Por defecto LUMI_ENABLE_POWER=0; no aplica PWM aunque las consignas sean aceptadas. Para una carga de actuación, definir explícitamente LUMI_ENABLE_POWER=1 o compilar perfilpotencia. Nunca cargar con potencia de motores habilitada.

Build reproducible verificado con PlatformIO espressif32@6.12.0, Arduino-ESP32 2.0.17, placaesp32-s3-devkitc-1, flash configurada16MB, USB nativo CDC. La versión usada por el operador en Arduino IDE sigue por registrar; no confundir compilación de referencia con su entorno exacto. El código contempla APIs LEDC2.x/3.x/4.x, pero solo2.0.17 se compiló aquí.

```bash
pio run -d firmware/controlador/integrado_l2 -e seco
pio run -d firmware/controlador/integrado_l2 -e potencia
```

Los dos perfiles compilan. En este Windows fue necesario acortar el alias de la caché de PlatformIO por longitud de comandos; no se modificó el diseño para resolverlo. No se instaló ni flasheó desde los comandos de compilación.

`probar_l2.py` comprueba sobre un dispositivo conectado y declara primero dry_run; se niega a ejecutar si el firmware es de potencia:

```bash
python herramientas/probar_l2.py --puerto /dev/ttyACM0
```

Esta prueba está preparada pero no se ejecutó contra ESP física en este turno. No abrir simultáneamente monitor serie, puente y herramienta de ensayo sobre el mismo puerto.

## Contrato L2 y estados

Trama ASCII hasta120 caracteres más salto:

```text
L2 boot seq deadline_ms modo izquierda derecha CRC16
```

Boot/secuencia/plazo uint32, secuencia creciente sin vuelta. Plazo futuro entre1 y250ms en reloj ESP, estimado desde telemetría; host emite con180ms nominales. Modos0=parar,1=rearmar con cero,2=consigna; duty entero en milésimas, rango por perfil hasta±600. CRC16/CCITT-FALSE sobre cuerpo sin espacio anterior alCRC ni salto, inicialFFFF. Rechazar L1 y mensajes inválidos; no renovar watchdog con bytes inválidos. Caducidad es el primero entre deadline y250ms sin comando válido.

Telemetría JSON v2 a20Hz: boot, seq, uptime_ms, armed, dry_run, max_duty, left/right solicitados, applied_left/right físicos, fault. Dry_run siempre publica aplicados cero. No son corriente ni velocidad medida. Una inversión impone cero y reposo200ms desde la parada del lado; rampa de subida200ms hasta600; STOP no espera rampa/reposo. Transmisión USB de diagnóstico tiene espera acotada para no bloquear la supervisión del firmware.

El puente requiere perfil compatible, mensaje del supervisor reciente150ms y telemetría reciente200ms. Un fallo, replay, reinicio o desarme invalida el rearme actual; no rearmar automáticamente con el mismo ID. El supervisor publica20Hz. Perfil físico y firmware seco no se mezclan ni se habilitan silenciosamente.

## App y modos

Instalar LUMI-0.10.0.apk sobre la app existente si coincide la firma. Se conserva un APK0.9 reconstruido desde el commitd93f8e5 y firmado con la misma clave local; sirve como respaldo de código de visión. Android puede impedir bajar versionCode19→18: volver a0.9 puede requerir desinstalar0.10 y perder sus preferencias locales; galerías del NUC no se borran.

1. Conectar al Wi-Fi del NUC y a http://10.42.0.1:8080.
2. Abrir Control manual y esperar modo manual. Pulsar Habilitar mando; verificar feedback de base.
3. Joystick arriba/abajo controla ambos lados; laterales dejan quieto el lado interior. Botones Eje hacen giro sobre sí mismo mientras se mantienen pulsados.
4. Soltar envía cero, sin necesidad de rearmar entre gestos normales. Perder renovación300ms, cámara vigente, conexión, modo o pasar a segundo plano detiene/desarma. Reconexión solo recupera datos.
5. DETENER desarma y cambia a detenido. No hay marcha al arrancar ni al confirmar galería.

El joystick se dibuja aunque no haya conexión para mantener respuesta táctil; no envía órdenes si falta modo/habilitación/vídeo reciente. Renovación10Hz, una solicitud manual en vuelo y canal prioritario de parada. El feedback distingue consignas aplicadas y perfilsin potencia.

Endpoints nuevos: POST /api/control/modo, /api/control/habilitar, /api/control/manual, /api/control/parar y /api/calibracion-distancia. Mantienen el contrato lumi-vision-nuc-v1 y rutas de0.9. Las peticiones de control llevan ID, sesión decontrol, gesto/secuencia y rearme cuando aplica; la marca temporal la pone el gateway NUC, sin asumir reloj del móvil sincronizado. Reintento con mismoID no duplica acción. Un gesto finalizado no puede reabrirse por mensajes atrasados.

## Enrolamiento, distancia y seguimiento

Enrolar como antes: selección, captura12s, revisión20–24 recortes y confirmación aListo. Gateway exige confirmación de base detenida antes de captura/revisión/calibración. Una pérdida sigue capturando; tras tres coincidencias el operador pulsa Reanudar. La acción de seguimiento espera que ROS vea la identidad vigente, selecciona modo y solicita rearme. No gira para buscar personas ausentes.

Desde Listo, persona erguida y completamente visible a1,5m: Calibrar distancia captura3s y exige20 recuadros. Referencia=mediana de altura. Estimación=1,5×altura_referencia/altura_actual. Rechaza bordes, pérdidas y saltos>25%; mediana de tres observaciones, reinicio tras pérdida. Marca tomada al recibir frame, no timestamp del sensor; el búfer de cámara puede aportar latencia adicional.

Para validar, seguir el asistente sin movimiento:

```bash
python herramientas/validar_distancia_robot.py
```

Solicita tres tomas por cada1,2/1,5/1,8/2,2m, cada una3s, y dos casos de oclusión/ausencia. Distancias/escenarios los establece el operador; no se usan predicciones como verdad. Exige al menos20 valores por toma y90% con error≤0,2m; oclusiones con≥10frames y ningún avance hipotético indebido. Guarda informe en datos/procesados y lo somete al NUC. Un booleano de aprobación no basta: se verifican muestras e ID de calibración.

Solo con informe aceptado se habilita avance automático en perfilpotencia. Simulación y seco permiten observar consignas para ensayar el controlador. Nueva galería/geometría/resolución o recalibración invalida la aprobación; un cambio físico de ángulo no detectable por resolución debe provocar recalibración manual.

Distancia≤1,2m, inválida o fuera de1,2–2,2m→cero; no retrocede automáticamente. Objetivo lateral y distancia válida→giro sobre eje; centrado→avanza al superar1,8m y deja de avanzar al llegar a1,5m. Perder identidad/ambigüedad o edad visual≥350ms desarma, incluso si siguen llegando heartbeats de procesos. Estos límites no certifican frenado mecánico ni protección contra toda oclusión. IR aún no integrado porque su modelo/niveles no están confirmados.

## Evidencia y pendientes

- Compilación Arduino seca y potencia correctas, sin carga en placa.
- APK0.10 y respaldo0.9 compilados y firmados; comprobación de manifest/firma en entrega.
- Pruebas de protocolo, límites, rearme, caducidad, gesto antiguo, cámara congelada, calibración y HTTP prioritario. Cadena HTTP real→lógica de supervisor→puente→base simulada comprobada; no sustituye DDS real.
- Batería existente preservada; registrar conteo final en resumen de entrega.
- Pendientes en laboratorio: SDK/core del operador, DDS en Ubuntu3.12, instalación en teléfono, latencias/carga reales, enlaceUSB y capacidad de fuente con cuatro motores, sentidos, corte físico, medición de distancias y recorrido.

Registros: visión en datos/enrolamientos/movil-*; supervisor en datos/procesados/control-*; USB en datos/procesados/base-l2-*; launcher en datos/procesados/robot-*. Incluyen consignas, tiempos, feedback y motivos. Las filas de timers no son fotogramas independientes. No se suben datos personales, pesos, galerías ni compilaciones a Git.


### Resultado final local de esta entrega

97 pruebas ejecutadas:96 correctas y1 omitida (CNN sin pesos); incluye pruebas de integración nuevas y la cadena HTTP/base simulada. Perfil seco y potencia compilados con Arduino-ESP32 2.0.17. APK0.10.0 versionCode19 y respaldo0.9.0 versionCode18 compilados; mismo paquete y clave local. Firmware de fábrica combinado a dirección0x0 generado para ambos perfiles. Revisiones de enlaces locales y git diff --check realizadas. Sin prueba DDS, teléfono o robot físicos.

Para cargar un binario de fábrica combinado mediante esptool, con fuente de motores apagada y puerto verificado, usar `python -m esptool --chip esp32s3 --port PUERTO_REAL write_flash 0x0 ARCHIVO_BIN_SECO`. El archivo combinado ya contiene bootloader/particiones/aplicación: no cargarlo a0x10000. Probar primero seco; la variante potencia requiere selección deliberada. No se ejecutó este comando de carga en la entrega. La alternativa es compilar/cargar el sketch desde Arduino IDE.
