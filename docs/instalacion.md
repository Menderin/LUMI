# Instalación actual · NUC con Ubuntu 24.04

Revisión del 18 de diciembre de 2026. La guía de Raspberry anterior se conserva en `instalacion-raspberry-historica.md`.

## 1. Sistema y código

Plataforma utilizada por el equipo, NUC x86_64 i3-1115G4, 8 GB RAM, Ubuntu Desktop 24.04, Python 3.12, ROS 2 Jazzy y Logitech C925e. Preparar conexión a Internet para paquetes, pesos y compilación inicial. La operación posterior se realiza por red local.

Instalar Git, Python y herramientas de cámara y red.

```bash
sudo apt update
sudo apt install git python3.12-venv python3-pip v4l-utils network-manager iptables sudo curl libgl1 libglib2.0-0 libxcb-cursor0
mkdir -p ~/Desktop
git clone --branch main https://github.com/Menderin/LUMI.git ~/Desktop/Lumi
cd ~/Desktop/Lumi
```

La entrega final se toma de main después de integrar estas modificaciones. Para revisar cambios todavía no integrados, utilizar la rama arUco-marker.

Si se recibió el ZIP, extraerlo en `~/Desktop/` y entrar a la carpeta `LUMI` extraída. No clonar encima. Si ya existe un clon, revisar `git status -sb` y actualizar con `git pull --ff-only` después de conservar los cambios propios.

## 2. ROS 2 Jazzy

Si `/opt/ros/jazzy/setup.bash` existe, cargarlo. Para una instalación nueva configurar los repositorios y locale siguiendo la [guía oficial de Jazzy para Ubuntu](https://docs.ros.org/en/jazzy/Installation/Ubuntu-Install-Debs.html). Con el repositorio ROS configurado, instalar los componentes siguientes.

```bash
sudo apt update
sudo apt install ros-jazzy-ros-base ros-jazzy-rclpy ros-jazzy-std-msgs ros-jazzy-geometry-msgs
source /opt/ros/jazzy/setup.bash
```

Los nodos de esta entrega son módulos Python ejecutados desde la raíz del proyecto. No necesitan un workspace colcon para su arranque actual. `rclpy` procede de ROS y no se instala con pip.

## 3. Entorno y dependencias

```bash
cd ~/Desktop/Lumi
python3.12 -m venv .venv-practica
bash herramientas/lumi.sh preparar
source /opt/ros/jazzy/setup.bash
source .venv-practica/bin/activate
python -c "import cv2, openvino, rclpy, yaml, aiortc, serial; print(cv2.__version__); print(cv2.aruco.ArucoDetector); print('Vision y ROS disponibles')"
python -m pip check
```

El manifiesto `software/percepcion/requirements-robot.txt` reúne visión, ROS auxiliar, WebRTC y serie. `herramientas/requirements-carga.txt` agrega esptool para carga opcional. `requirements-impresion.txt` agrega ReportLab/Pillow para imprimir. No instalar simultáneamente diferentes distribuciones OpenCV, como headless, contrib y opencv-python, en este entorno.

Las versiones comunicadas por el NUC se conservan en `docs/dependencias-nuc-reportadas.txt`. Son evidencia del entorno informado, no un lock verificado mediante instalación limpia. Los manifiestos operativos mantienen sus rangos existentes para no convertir una lista no resuelta en requisito imposible de instalar. Guardar las versiones efectivas de una nueva instalación con `python -m pip freeze > datos/procesados/dependencias-locales.txt` después de crear ese directorio.

## 4. Pesos del detector

Descargar antes de cambiar del acceso a Internet al hotspot. El launcher no descarga pesos automáticamente.

```bash
python -c "from software.percepcion.detector_openvino import descargar; print(descargar('modelos/pesos/person-detection-0202'))"
```

Se requieren los archivos XML y BIN de `person-detection-0202` FP16. El descargador usa el alojamiento de Open Model Zoo indicado en el código. Para una instalación sin Internet, copiar ambos archivos previamente obtenidos a esa misma carpeta. CNN Re-ID es opcional para experimentos y no se descarga para operar HSV.

## 5. USB y cámara

```bash
sudo usermod -aG dialout "$USER"
v4l2-ctl --list-devices
bash herramientas/lumi.sh puertos
ls -l /dev/serial/by-id/
```

Cerrar sesión y volver a entrar tras modificar el grupo. Preferir el enlace USB persistente. En el equipo del laboratorio era `/dev/serial/by-id/usb-1a86_USB_Single_Serial_5B8F034182-if00`. El número ttyACM puede cambiar con un hub. `/dev/ttyS31` no fue el puerto funcional de la ESP. El índice de cámara se confirma con v4l2, independientemente del puerto serie.

## 6. Red del móvil

Crear una vez el hotspot desde Ubuntu, o usar el siguiente comando cambiando la clave y la interfaz si corresponde. `nmcli device status` permite identificar la interfaz Wi-Fi. El reparador actual está configurado para `wlo1` y `10.42.0.0/24`.

```bash
nmcli device status
sudo nmcli device wifi hotspot ifname wlo1 con-name Lumi ssid Lumi password 'CambiarEstaClave123'
ip -4 addr show wlo1
sudo bash herramientas/instalar_red_lumi.sh
```

Verificar que el NUC usa `10.42.0.1`. En arranques posteriores activar el perfil con `nmcli connection up Lumi`. El programa abre únicamente el acceso previsto a TCP8080 y UDP50000–50009 mediante el reparador instalado. No desactiva el firewall. Cambiar la interfaz o subred requiere adaptar el reparador, no ampliar permisos de todo el sistema.

Instalar `distribucion/LUMI-0.10.13.apk` del ZIP en Android, permitir la instalación desde la aplicación que abra ese APK y conectarse a Lumi. Usar «Ver tu robot», «Conectar», dirección `http://10.42.0.1:8080`. Si Android abandona redes sin Internet, mantener esa Wi-Fi y desactivar temporalmente datos móviles para el diagnóstico.

## 7. Firmware y primera ejecución

La [guía del firmware](../firmware/controlador/integrado_l2/README.md) y el [manual de usuario](manual-usuario.md) completan el procedimiento. No copiar un entorno virtual entre Windows y Linux. Windows permite compilar la app y cargar la ESP, pero la cadena ROS de esta entrega está preparada para Ubuntu.

Para reconstruir Android en Windows, instalar JDK21 y Android SDK, revisar las rutas requeridas en `software/panel_movil/android/compilar.ps1` y ejecutar ese script con `-Salida` a una carpeta local. La descarga del SDK WebRTC usa la versión y comprobación fijadas en el script. La clave de firma privada no forma parte del ZIP. Una compilación con otra clave no actualiza directamente la app firmada anterior.
