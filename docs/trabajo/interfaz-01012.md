# LUMI 0.10.12 — vídeo a altura completa y laterales útiles

Solicitud: aprovechar los bordes vacíos, reducir la separación superior/inferior del vídeo a aproximadamente 3% y ampliar el lateral de navegación/control.

Se sustituye la distribución de 0.10.11 por tres zonas en la misma pantalla: información a izquierda, vídeo al centro y navegación/controles a derecha. El vídeo usa un margen de 3% arriba y abajo del área útil, respetando las barras y zonas seguras de Android. No hay cabecera ni mensajes bajo la imagen. La anchura central sigue la proporción recibida; se conservan WebRTC, JPEG, selección y revisión sin deformar ni recortar.

El lateral derecho ocupa 34% del ancho útil, con mínimo de 248 dp y máximo de 340 dp en las pantallas del piloto. Abrir Ver tu robot o Controla tu robot sustituye las opciones de navegación dentro de esa misma columna. Cerrar panel vuelve a la navegación. Se mantiene una sola sección abierta, desplazamiento interno y Detener robot fijo en la parte inferior. Abrir y cerrar ya no cambia el tamaño del vídeo.

La información de conexión, estado, distancia, instrucciones y confirmación de parada usa el lateral izquierdo con desplazamiento si hace falta. Se elimina el límite de líneas de las instrucciones para permitir leer los mensajes completos. No se modifican transporte, IA, ROS, USB, firmware, enrolamiento ni condiciones de movimiento.

APK 0.10.12 / código31, mismo paquete y firma que 0.10.11; actualización por instalación encima. El arranque del NUC no cambia. Conservar APK0.10.11 como respaldo.

Verificación: prueba Java de márgenes del3%, altura completa en vídeo vertical, conservación de anchuras y espacio para información con vídeo horizontal; compilación y firma; revisión en emulador con servidor de prueba sin hardware. El vídeo real y el móvil se comprueban después en laboratorio.

En el panel de control se combina cerrar con la fila Manual / Auto para ahorrar altura. El joystick usa112 dp en pantallas con menos de400 dp de alto, manteniendo intacta su lógica de gesto.


## Evidencia observada

Compilación y firma correctas: versión0.10.12, código31, certificado SHA256 igual a0.10.11 (7ee718253f55167ba6d721d00cd4f507a6e2c20d7a0646d00ff15ddf15db1604). SHA256 del APK: b0b95148f03485c678c0d1ddfd8194a964bb780b870b81b1c80d0a5c9c7b62a1.

VideoLayoutTest y FrameMappingTest correctas. En emulador con servidor simulado: ventana de vídeo de924px de alto en2400×1080 y586px en1280×720, igual con panel abierto/cerrado; selección por toque, STOP confirmado y STOP sin conexión correctos. La captura amplia de0.10.11 tenía754px de vídeo: en esta comprobación la altura aumenta aproximadamente22,5%. Las dimensiones son evidencia de estos dispositivos simulados, no una promesa para todos los móviles. La prueba final visual confirma joystick completo en la pantalla compacta; los giros adicionales siguen disponibles desplazando su panel.

Capturas y verificacion.json en output/ui-01012 del espacio de este chat, fuera de Git. Imagen sintética rotulada de prueba, sin personas ni robot. Pendiente comprobar WebRTC/cámara reales y móvil físico. No se ha movido ni conectado hardware durante esta tarea.
