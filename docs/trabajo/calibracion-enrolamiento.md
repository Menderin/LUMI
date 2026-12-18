# Calibración durante enrolamiento y diagnóstico del seguimiento

Fecha: 2026-12-15. App 0.10.2; firmware L2 existente sin cambios.

## Problema observado y diagnóstico

El usuario informa error «Sin confirmacion del supervisor» al calibrar y ausencia de giro/avance automático con mando manual operativo. El supervisor es el nodo software ROS `/lumi_supervisor`, no una persona ni un aprobador adicional. Mantiene la autoridad única de movimiento.

En código se encontró una duplicación: Android enviaba STOP por un ejecutor y la petición de calibración por otro; el servidor volvía a enviar STOP y exigía su ACK incluso cuando la telemetría ya confirmaba reposo. Es una ruta vulnerable a respuestas perdidas/concurrentes. Sin logs del NUC no se atribuye de forma concluyente el incidente a esa carrera.

El seguimiento mantiene consignas cero si falta calibración, la distancia es inválida, el objetivo se pierde o, en perfil potencia, falta la validación de distancia en suelo. Para la prueba autorizada con ruedas elevadas existe `--ensayo-elevado`; no se debe confundir reconocimiento visual activo con motores habilitados.

## Cambios implementados

- Un solo STOP desde el servidor al recalibrar. Si el estado ROS vigente ya confirma control deshabilitado, modo detenido, base desarmada y salidas aplicadas cero, no se solicita otro ACK redundante.
- Si no llega el ACK de STOP, se admite únicamente una confirmación posterior y vigente del estado detenido. Sin esa evidencia se rechaza la operación.
- Durante los tres segundos de preparación del enrolamiento, el usuario permanece erguido, quieto y a **1,5 m medidos**. Se recogen alturas de la caja corporal seleccionada, completa y sin tocar bordes. Después gira durante los doce segundos habituales.
- Al aprobar la galería se usa la mediana de al menos veinte alturas previas al giro. Las imágenes del giro construyen el histograma, pero no la referencia de distancia.
- Si faltan veinte muestras completas, el enrolamiento puede aprobarse para identidad, pero no se inventa distancia. Usar «Recalibrar distancia» quieto a 1,5 m o repetir enrolamiento.
- Cancelar, repetir, cambiar galería o cambiar geometría invalida la referencia correspondiente. Una referencia a 1,5 m no acredita la validación de distancia en suelo.
- App 0.10.2 muestra siempre el estado de control y su intención, incluso con mando manual cerrado; informa si falta referencia o el perfil elevado antes de solicitar habilitación automática. El botón de recalibración queda como alternativa.

## Arranque para este ensayo

Publicar los cambios de este clon a la rama y después actualizar el NUC; `git pull` no transporta modificaciones locales sin publicar.

```bash
cd /home/lumi/Desktop/Lumi
bash herramientas/lumi.sh detener
git pull --ff-only
bash herramientas/lumi.sh iniciar --perfil potencia --puerto /dev/serial/by-id/usb-1a86_USB_Single_Serial_5B8F034182-if00 --camara 0 --ensayo-elevado
```

Instalar APK 0.10.2 sobre la versión anterior. Conectar al Wi-Fi del NUC y a la app. Ruedas en el aire durante todo este ensayo.

1. Enrolar y seleccionar a la persona situada a 1,5 m. Pulsar captura, permanecer quieto tres segundos y girar después durante doce segundos.
2. Revisar recortes y confirmar. Esto deja Listo y no mueve motores.
3. Pulsar Iniciar seguimiento. Comprobar modo seguimiento, habilitado y rearme confirmado, además de la referencia de distancia.
4. A unos 1,5 m, desplazarse lateralmente conservando cuerpo completo: debe ordenar giro para centrar al objetivo. Centrado, alejarse progresivamente por encima de 1,8 m y dentro del rango hasta 2,2 m: debe ordenar avance; detenerlo al volver a 1,5 m. A 1,2 m o menos, detener sin retroceso.
5. Desaparecer de imagen: detener y continuar buscando desde reposo. Recuperar tres coincidencias y pulsar Reanudar. No hay búsqueda con giros automáticos.

No se gira con distancia inválida ni por desaparición completa; se conserva la regla acordada. Si la caja se recorta al acercarse a un borde de imagen, la distancia puede quedar inválida. Para probar zonas, cruzar los límites centrales del 40/60 % manteniendo el cuerpo completo visible.

## Evidencia y límites

Sesión y referencia bajo `datos/enrolamientos/movil-*/calibracion-distancia.json` y `galeria-*/galeria.json`, fuera de Git. Se registra origen, número de muestras, altura mediana y referencia declarada de 1,5 m. Consignas y causas del supervisor en `datos/procesados/control-*/decisiones.jsonl`.

Pruebas de software: 139 ejecutadas, 138 correctas y una omitida. Siete casos nuevos comprueban preparación frente al giro, confirmación, cancelación, muestras insuficientes/truncadas, cambio de galería, reposo ya confirmado, ACK perdido con estado posterior y ausencia de confirmación. Se mantienen las pruebas previas de HSV, distancia, giro, avance, pérdida, rearme y cadena HTTP/puente simulada.

Android compilado: versionName0.10.2, versionCode21; firma verificada y coincidente con0.10.1. SHA256 APK: F746FDB87A0E4096FCF146A586CEE60DEF43434E2BF2A3CA526BD0CB79EA9523. La prueba de enrolamiento completo también verifica que su observación produce giro I=-600/D=600 después del rearme. No se ha ejecutado cámara, ROS/DDS ni motores físicos desde este PC: la validación real corresponde a la prueba en el NUC. No se garantiza que todos los incidentes de conexión o identificación queden resueltos sin observar esa ejecución.
