# LUMI Android 0.10.11 — interfaz compacta

## Resultado y alcance

Refinamiento autorizado de la interfaz Android nativa en la rama arUco-marker. Se consultaron la rama en GitHub y la HU de comparación en Trello antes de implementar. No se modifican ROS, USB L2, firmware, detector, histograma, ArUco, distancias ni PWM.

Paleta: gris #F3F5F7, blanco #FFFFFF, texto #172B3A, azul #167DB7, parada #B42332 y aviso #946200. Tipografía nativa 20/18/14 sp. Controles táctiles de al menos 48 dp. Los iconos principales se dibujan como trazos vectoriales, sin fuentes ni descargas adicionales.

La cámara ocupa todo el espacio disponible entre cabecera y resumen. Se conserva la imagen completa y su proporción en WebRTC, selección JPEG y revisión. Menú fijo de 176 dp desde 800 dp de ancho; 152 dp por debajo. Un único panel lateral desplazable, con máximo de 288 dp, se abre al lado del vídeo. Al abrirlo se redistribuye el espacio para mantener la imagen completa visible, en lugar de tapar personas o marcadores. Cerrar el panel libera el gesto manual sin deshabilitar por sí solo un seguimiento en curso.

## Navegación

- **Ver tu robot:** elegir Wi-Fi, conectar/desconectar, ajustes de dirección y WebRTC/JPEG, detalles técnicos desplegables. Abrir/cerrar no emite órdenes. Cambiar red, destino o transporte conserva la desconexión y parada existentes.
- **Controla tu robot:** Manual y Automático. Elegir otro modo solicita STOP, espera una base desarmada con consignas aplicadas cero y telemetría que avance; selecciona el modo sin habilitarlo. Si no confirma, no cambia de modo. Sin conexión permite explorar el mando, sin enviar órdenes.
- **Manual:** Habilitar mando, joystick y giros. Mantiene renovación, sesión y secuencia existentes. STOP invalida la generación de habilitación/seguimiento pendiente y comparte la cola de las habilitaciones para evitar que una habilitación anterior se aplique después.
- **Automático:** enrolamiento contextual, selección, captura, revisión paginada, confirmación, repetir/cancelar e inicio independiente de seguimiento. Confirmar no inicia motores. Abrir un panel no habilita el robot.
- **Detener robot:** único botón fijo fuera del desplazamiento. Muestra parada solicitada; solo confirma con ACK HTTP y una actualización posterior de ESP desarmada, aplicada a cero. Telemetría caducada no confirma. Sin conexión, error o espera de tres segundos muestra parada sin confirmar.

Se retira de esta UI la acción de recalibración por altura a 1,5 m. La calibración óptica de cámara con tablero y las herramientas anteriores continúan en el repositorio. El perfil ArUco es el utilizado para este piloto.

La pantalla principal conserva conexión, fase, distancia o razón de ausencia y bloqueos de movimiento; el aviso de ruedas elevadas permanece visible. FPS, procesamiento, consignas y fallos detallados están en Ver tu robot → Detalles técnicos. No presentar una solicitud como movimiento medido: sin encoders no hay velocidad física medida.

## Entrega y compatibilidad

Android 0.10.11, versionCode 30. Mismo paquete cl.lumi.panel y misma clave de firma que 0.10.10. Instalar encima de la anterior; conservar el APK 0.10.10 como respaldo. No requiere nuevo firmware ni cambiar el comando de arranque del NUC por este refinamiento.

## Verificación

Compilación y firma verificadas mediante compilar.ps1 y apksigner. Pruebas Java para STOP: ACK sin telemetría no confirma, telemetría antigua no confirma, base armada o consigna distinta de cero no confirma, confirmación completa, desconexión, error, timeout y nueva habilitación. Se conserva la prueba de mapeo de coordenadas de imagen.

El recorrido en emulador usa un servidor HTTP de prueba aislado sin acceso a cámara, ROS, puerto serie ni motores; no equivale a validación física. Se conservan capturas y registros de esa prueba junto al APK, fuera de Git. La prueba real de WebRTC con el NUC, selección de una persona real y actuación se completa en laboratorio: primero sin potencia, después con ruedas elevadas.


### Evidencia observada de la entrega

- APK 0.10.11 / código 30 compilado y firma verificada. Certificado SHA-256 idéntico a 0.10.10: 7ee718253f55167ba6d721d00cd4f507a6e2c20d7a0646d00ff15ddf15db1604.
- SHA-256 del APK: 6f073d0c75abfb95845f3ffe822d9c6ff989085b038a6b70af400a2d4f3e8638.
- Pruebas Java StopFeedbackTest y FrameMappingTest correctas. Mapeo horizontal y vertical, panel abierto/cerrado.
- Recorrido en emulador Android API 37 con servidor simulado: navegación sin solicitudes de movimiento; selección de modo sin habilitación; joystick con renovaciones y cero al soltar; STOP confirmado; primera página sin permiso para confirmar; última página permite aprobar; aprobación sin habilitar motores; inicio de seguimiento independiente; parada al pasar a segundo plano; parada sin confirmar al no haber conexión.
- Capturas de inicio, mando y seguimiento con una imagen sintética rotulada «Vídeo de prueba / Sin robot», en 2400×1080 y 1280×720. Los archivos y registros de prueba se guardan fuera de Git en output/ui-01011 del espacio de trabajo de este chat.
- Comprobación de diseño sin hallazgos mecánicos y git diff --check correcto. Las pruebas con un móvil físico, WebRTC real, participantes y motores siguen pendientes.
- Comprobación adicional a 640 dp de ancho: menú de 152 dp y selección de la persona por toque con el panel abierto, correctos.
