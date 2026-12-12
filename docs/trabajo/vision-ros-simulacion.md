# Visión y supervisor ROS: primera integración en simulación

Estado: implementado y probado con datos sintéticos; prueba ROS/cámara en NUC pendiente. Fecha: 2026-12-09.

## Objetivo y alcance

Conectar la cámara/enrolamiento de Android con observaciones ROS y un supervisor que registre intenciones. Una sola captura y galería en el NUC. Este modo no abre puerto USB, no importa el puente de base y no publica `/base/cmd_vel`. Conservar ESP y potencia fuera de esta prueba.

Se implementa la fase sin potencia del [plan de integración](integracion-ros-histograma.md). Histograma operativo; otros identificadores permanecen disponibles en los experimentos históricos. No cambia APK ni hotspot.

## Entradas y salidas

| Tema | Tipo ROS | Contrato |
| --- | --- | --- |
| `/percepcion/objetivo` | `std_msgs/msg/String` | JSON v1: sesión, secuencia, frame_id, captura_unix_ns, galería, estado, identidad_valida, caja, x_normalizada, distancia_histograma, motivo. Distancia métrica nula/inválida |
| `/percepcion/estado` | `std_msgs/msg/String` | JSON v1: estado de sesión, sesión y marca del frame |
| `/simulacion/seguimiento` | `std_msgs/msg/String` | Intención, zona, motivo, edad, referencia al frame, linear_x=0, angular_z simulada y movimiento_habilitado=false |
| `/simulacion/cmd_vel` | `geometry_msgs/msg/TwistStamped` | Solo simulación: avance cero; giro ilustrativo ±0,3 rad/s o cero. No calibrado ni destinado al puente real |

JSON es un contrato provisional para verificar el flujo sin generar paquetes de mensajes. Validación explícita, profundidad 1 y durabilidad volátil. Nodos `lumi_vision` y `lumi_supervisor_simulado`.

La marca se toma al terminar de recibir el frame de OpenCV, antes de inferencia; no es un timestamp del sensor ni mide por sí sola la antigüedad acumulada en cámara/driver. No activar `use_sim_time`: esta primera versión utiliza reloj UNIX del mismo NUC para edad y reloj monotónico para timeout desde recepción. No renovar tiempo de captura al publicar desde el temporizador. Rechazar futuro, secuencia repetida, valores no finitos y contrato incorrecto.

Caducidad inicial de observaciones 0,35 s, parametrizable en el supervisor con `--max-edad`. Se comprueba a 20 Hz; el tiempo de respuesta incluye hasta un periodo nominal de 50 ms más planificación del SO. Es un parámetro de simulación, no modifica los límites del protocolo USB ni equivale a frenado físico validado.

## Preparación en el NUC

Primero sincronizar los archivos de esta entrega. Si todavía no están publicados en GitHub, `git pull` no los descarga; utilizar el paquete suministrado o publicar el cambio revisado con el flujo del equipo. El ZIP preserva rutas relativas; no incluye datos, pesos, entornos ni firmware.

En cada terminal:

```bash
cd /home/lumi/Desktop/Lumi
source /opt/ros/jazzy/setup.bash
source .venv-practica/bin/activate
```

El operador ya comprobó creación de nodo, importaciones OpenCV/OpenVINO/rclpy y `pip check` correcto tras instalar PyYAML y setuptools. Para reproducir dependencias en otra instalación compatible:

```bash
python -m pip install -r software/percepcion/requirements-ros.txt
python -m pip check
```

ROS se instala por sistema, no con `pip install rclpy`. Mantener intérprete Python 3.12 en Ubuntu 24.04. WebRTC mantiene sus dependencias existentes en `requirements-webrtc.txt`.

## Ejecución

Cerrar el servidor anterior de cámara con Ctrl+C para liberar cámara y puerto 8080. No ejecutar dos capturadores.

Terminal 1, supervisor (arranca detenido aunque todavía no haya visión):

```bash
python -m software.control.supervisor_ros
```

Terminal 2, visión y servidor para la app:

```bash
python -m software.percepcion.servidor_movil --camara 0 --host 0.0.0.0 --webrtc --ros-simulacion
```

Conservar los parámetros calibrados que se usaban en la sesión previa: agregar el mismo `--parametros RUTA` si corresponde. Sin fichero utiliza los valores provisionales históricos, umbral 0,45 y margen 0,08; no presentarlos como nueva calibración. `--descargar-modelo` solo si faltan pesos y hay Internet. No es necesario cambiar APK.

Terminal 3 opcional:

```bash
ros2 topic list
ros2 topic echo /simulacion/seguimiento
```

El supervisor imprime cambios de intención/motivo en su terminal. La app conserva vídeo, selección, revisión y acciones. Esta entrega no añade una superposición de las intenciones ROS al vídeo de Android.

## Prueba guiada

1. Conectar la app al NUC como antes. Enrolar, elegir recuadro, capturar y revisar. Confirmar debe dejar Listo y el supervisor detenido.
2. Pulsar Iniciar seguimiento visual con identidad válida. Moverse hacia ambos lados: observar Girar izquierda, Alineado y Girar derecha en la terminal del supervisor; avance siempre cero.
3. Ocultarse o salir: observar Detener. La cámara sigue procesando y conserva galería. Tras reaparecer, exigir tres coincidencias consecutivas; pulsar Reanudar seguimiento visual en la app. Una pérdida o un hueco entre frames de al menos 0,35 s reinicia la racha. Este botón ya existe en Android.
4. Detener el servidor de visión con Ctrl+C: supervisor debe pasar a observación caducada. Anotar el tiempo observado; no declarar corte de motores porque no hay actuación.
5. Reiniciar visión: nueva sesión sin galería y sin seguimiento. No hereda la autorización anterior. Con compañero, añadir distractor solo, cruces y oclusión; cualquier sustitución debe revisarse antes de integrar potencia.

Sin `--ros-simulacion`, el servidor conserva su comportamiento visual anterior y no requiere ROS. Con la opción, la recuperación es manual tras tres coincidencias. No se cambia la política de los otros ejecutables de práctica.

## Archivos y trazabilidad

- `software/comunicacion/vision_ros.py`: adaptador y publicador optativo, sin inferencia duplicada.
- `software/control/supervision_visual.py`: validación, caducidad e intenciones, independiente de ROS.
- `software/control/supervisor_ros.py`: suscripción y temporizador, temas exclusivos de simulación.
- `software/percepcion/servidor_movil.py`: opción ROS y recuperación explícita.
- `pruebas/software/test_supervision_visual.py`: validación y regresión de enrolamiento/rearme.

Visión conserva vídeos, galerías y decisiones en `datos/enrolamientos/movil-*`. Supervisor guarda cada decisión a 20 Hz en `datos/procesados/ros-simulacion-*/decisiones-simuladas.jsonl`. Esas filas no son frames nuevos ni etiquetas humanas; contienen referencias de sesión/secuencia y no permiten calcular errores de identidad sin anotaciones. El registro de parada conserva el motivo; al cerrar el supervisor deja de publicar, por lo que no debe conectarse a un actuador real.

## Verificación y límites

Pruebas locales: ocho casos nuevos más regresión de servidor móvil, enrolamiento comparable y protocolo base. La prueba real CNN que requiere `LUMI_REID_XML` se omite sin pesos; no afecta al identificador seleccionado. Resultado observado: 24 pruebas ejecutadas, 23 correctas y 1 omitida por falta de pesos CNN. `git diff --check` correcto; ayuda del supervisor comprobada.

Pendiente en NUC: intercambio DDS real, descubrimiento de temas, caducidad bajo carga y sesión completa con Logitech/Android. No se ejecutó cámara, ROS real ni movimiento desde este equipo Windows. La integración USB, el nuevo firmware de dos drivers y la distancia segura siguen pendientes.

## Diagnóstico de conexión Android 0.9 tras integrar ROS

El operador confirmó respuesta local `/api/estado`: espera, histograma, 10 FPS, 33,7 ms, error nulo, cámara activa, WebRTC y ros_simulacion verdaderos. Esto confirma el servicio local, no la accesibilidad desde el teléfono.

Se comparó el commit `d93f8e5` con `7bd4cc7`: conservan host por defecto 0.0.0.0, TCP8080, rutas HTTP y contrato lumi-vision-nuc-v1. Android 0.9 sigue abriendo HTTP sobre Network Wi-Fi y comprobando ese contrato. No requiere APK nuevo para la opción ROS. La inicialización ROS previa al bind puede impedir el arranque si falla, pero ya no explica el intento actual una vez que responde el JSON local.

Prueba local adicional con BancoVision en modo ROS y publicador de observaciones sustituido por un receptor de prueba: servidor HTTP real sobre 0.0.0.0, GET /api/estado 200, contrato esperado por Android, GET JPEG con metadatos 200 y publicación de observación conservada. No prueba DDS, el Wi-Fi real ni el firewall del NUC.

La documentación previa de WebRTC registra INPUT restrictivo y permisos temporales para TCP8080/UDP50000–50009. El mismo hotspot no garantiza conservar esos permisos tras reiniciar. Hipótesis pendiente: bloqueo entrante o red/ruta del teléfono; no afirmar causa confirmada ni conexión resuelta sin prueba desde el móvil.

Comprobar `ss -ltnp | grep ':8080'` en el NUC: debe escuchar en 0.0.0.0:8080 con el comando documentado. Comparar localhost y 10.42.0.1. Si escucha solo en 127.0.0.1, reiniciar con --host 0.0.0.0. Si escucha en todas las interfaces y falla desde el teléfono, inspeccionar `sudo iptables -nvL INPUT --line-numbers` y probar un permiso TCP8080 acotado a wlo1/subred del hotspot como en el documento WebRTC. No desactivar ni vaciar firewall. No guardar reglas permanentemente sin identificar su gestor actual. Si HTTP funciona pero falta vídeo, revisar después el rango UDP; son pruebas diferentes.
