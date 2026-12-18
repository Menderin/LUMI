# Carga de ESP e inicio del NUC por scripts

Entrega del 14/12/2026. Firmware y APK mantienen version 0.10.0. Agrega herramientas de operacion; no cambia reconocimiento, protocolo ni pines. Codigo preparado, no release fisica final validada.

## Flujo recomendado: todo desde el NUC

No se necesita Arduino IDE para cargar los binarios compilados. Se conserva como alternativa para modificar o recompilar el firmware. El PC puede utilizar el script Python con esptool4.8.1; el wrapper bash es para Ubuntu.

El paquete incluye `codigo/` con archivos para copiar sobre el clon existente en `/home/lumi/Desktop/Lumi`, conservando cambios locales. No reemplazar todo el directorio ni borrar datos, pesos o .venv. Revisar `git status -sb` antes de copiar. Son cambios locales hasta que el equipo haga commit/push; git pull no descarga modificaciones no publicadas.

### 1. Preparar dependencias una vez

```bash
cd /home/lumi/Desktop/Lumi
bash herramientas/lumi.sh preparar
```

Usa el entorno existente `.venv-practica`, instala requisitos de integracion y esptool==4.8.1, y ejecuta pip check. Necesita Internet para descargar dependencias. No reinstala Ubuntu, ROS ni el entorno. Si falta el venv, crearlo con Python3.12 antes. No instala el reparador de red: el NUC del usuario ya lo tiene y lo probo correctamente.

### 2. Identificar la placa y cargar perfil seco

Apagar la fuente de motores, desconectar su 5V y conectar la ESP solo por USB nativo al NUC. Cerrar Arduino Monitor Serie y detener LUMI con Ctrl+C para liberar el puerto.

```bash
bash herramientas/lumi.sh puertos
bash herramientas/lumi.sh flashear --perfil seco --confirmar-sin-potencia
```

Solo autodetecta cuando hay una unica ESP de USB nativo (VID303A). Si hay ambiguedad o se usa un puente USB-UART, indicar `--puerto /dev/ttyACM0` o la ruta real. No selecciona por descarte un dispositivo desconocido.

El script verifica SHA256 y tamano, confirma chip ESP32-S3 y flash suficiente mediante esptool, respalda los sectores que va a sobrescribir y carga la imagen combinada en **0x0**. No usa erase-all ni force. El paquete actual exige **16 MB de flash**, como el perfil compilado; si el modulo es menor, se detiene y hay que recompilar para su capacidad. No modificar el manifiesto para saltar ese control.

El respaldo cubre solo la region reescrita, no toda la flash. Puede incluir datos privados anteriores; permanece bajo datos/procesados fuera de Git. No equivale a un respaldo completo de la placa.

Despues de cargar, espera telemetria L2, comprueba perfil y arranque detenido. No envia consignas de movimiento. Si falla al conectar: mantener BOOT, pulsar y soltar RESET, soltar BOOT y repetir. Si escribe pero no vuelve la telemetria, pulsar RESET sin BOOT y revisar puerto/USB nativo. Un fallo de comprobacion no debe interpretarse como carga exitosa completa.

### 3. Probar USB seco

Usar el puerto indicado por el cargador:

```bash
bash herramientas/lumi.sh probar --puerto /dev/ttyACM0
```

Comprueba rearme, consignas, caducidad, CRC y replay con aplicados cero. No ejecutar simultaneamente con monitor o launcher. Si hay permisos insuficientes, agregar usuario a dialout y volver a iniciar sesion; no lanzar Python con sudo.

### 4. Iniciar la cadena integrada

```bash
bash herramientas/lumi.sh iniciar --perfil seco --puerto /dev/ttyACM0
```

Carga automaticamente `/opt/ros/jazzy/setup.bash`, activa `.venv-practica` y ejecuta el launcher existente. Este prepara la regla limitada de red e inicia vision/gateway, supervisor y puenteUSB. No reprograma la ESP, no crea el hotspot y no mata procesos anteriores silenciosamente. Si TCP8080 esta ocupado, cerrar primero el servidor viejo. Abre la app0.10.0 en el Wi-Fi del NUC y utiliza la direccion10.42.0.1:8080.

Verificar modo manual, habilitacion, gesto, soltar y DETENER. En seco las consignas solicitadas cambian y seq avanza, pero applied_left/right permanecen0. Confirmar enrolamiento deja Listo, sin marcha.

Para simulacion sin ESP:

```bash
bash herramientas/lumi.sh iniciar --perfil simulacion
```

Ctrl+C detiene los tres procesos. Los registros de carga estan en datos/procesados/carga-esp-* y los del launcher en robot-*, ademas de los registros propios de control/USB/vision.

### 5. Paso posterior al perfil de potencia

Solo despues de superar seco, preparar prueba con ruedas elevadas, fuente de motores apagada durante la carga y corte fisico accesible:

```bash
bash herramientas/lumi.sh flashear --perfil potencia --confirmar-sin-potencia
bash herramientas/lumi.sh iniciar --perfil potencia --puerto /dev/ttyACM0
```

No confundir cargar potencia con autorizar motores: el firmware arranca detenido y exige habilitacion desde app. Mantener fuente apagada hasta completar la preparacion del ensayo. Maximo inicial60%, sin limitar corriente por software. Seguimiento automatico fisico requiere validacion de distancia; no se elude con estos scripts. No cambiar a potencia para esconder un fallo de comunicaciones.

## Windows opcional

El script `herramientas/flashear_esp.py` tambien admite `--puerto COM5` con Python, pyserial3.5 y esptool4.8.1 instalados en su entorno. Requiere el mismo paquete de binarios y el modulo protocolo_l2.py para comprobar el arranque. Cargar desde el NUC reduce pasos y evita mover la placa entre equipos.

## Comprobacion sin hardware

```bash
python herramientas/flashear_esp.py --perfil seco --solo-verificar
python herramientas/flashear_esp.py --perfil potencia --solo-verificar
```

No abren puerto ni alteran placa. Las pruebas locales verifican integridad, rutas, capacidad de flash y bloqueo de carga sin confirmacion. No sustituyen la carga fisica, la prueba DDS en el NUC ni la respuesta mecanica. No se flasheo una ESP al preparar esta entrega.

Referencias: [esptool4, operaciones de flash](https://docs.espressif.com/projects/esptool/en/release-v4/esp32s3/esptool/basic-commands.html), [version fijada4.8.1](https://pypi.org/project/esptool/4.8.1/), guia del repo `docs/trabajo/integracion-010.md`.
