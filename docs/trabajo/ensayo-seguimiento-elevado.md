# Ensayo de seguimiento con ruedas elevadas

Fecha: 15/12/2026. Autorizado por el operador para el robot elevado sobre un soporte con ruedas libres. Movimiento manual validado por el usuario. Enrolamiento y modelo HSV se conservan.

## Conducta acordada

El usuario confirma: corregir el giro mientras la persona siga visible y detenerse si desaparece completamente. No se agrega rotacion automatica de busqueda. Identidad ambigua tambien provoca parada y exige reanudacion explicita tras volver a confirmar al enrolado.

Arquitectura en uso: camara C925e -> detector OpenVINO person-detection-0202 -> recorte -> histograma HSV/Bhattacharyya -> galeria fija -> observacion ROS -> supervisor -> puente USB L2 -> ESP32-S3 -> dos IBT-2/BTS7960. La app0.10.1 mantiene seleccion, captura12s, revision y aprobacion. No se agregan otros identificadores ni se aprende la galeria durante seguimiento.

El seguimiento ya estaba conectado en codigo. Esta entrega agrega una seleccion explicita de ensayo elevado para probar consignas con la calibracion visual, y observabilidad del supervisor sobre el video WebRTC. No afirma validacion fisica del seguimiento ni precision metrica por haber probado el movimiento manual.

Para montar la cámara en vertical, añade `--giro-camara 90` al mismo inicio. Si la imagen queda cabeza abajo, usa `--giro-camara 270`. El giro se aplica antes del detector, el enrolamiento, la estimación y la transmisión. Con el montaje definitivo, vuelve a enrolar y comprueba el cuerpo entero a 1,5 m antes de calibrar. Si el montaje solo permite verlo completo a 1,8 m o más, ajusta el encuadre antes de tomar la referencia de 1,5 m.

## Modo de ensayo elevado

El arranque normal con perfil potencia requiere que la calibracion de distancia haya superado su validacion supervisada antes de emitir movimiento automatico. Para este ensayo de ruedas libres se admite:

```text
--perfil potencia --ensayo-elevado
```

La bandera se registra en ejecucion.json y en /control/estado. El supervisor solo permite esta bandera con perfil potencia. No se activa desde la app ni por detectar una ESP de potencia. El video WebRTC muestra ENSAYO ELEVADO. No utilizar esta bandera con el robot apoyado sobre sus ruedas.

La excepcion solo omite exigir un informe aprobado de precision para el ensayo elevado. **Sigue exigiendo calibracion del usuario, identidad valida, imagen reciente, distancia valida dentro del rango, rearme confirmado y telemetria reciente.** No cambia el campo distancia_validada a true ni fabrica un informe.

Sin esa bandera el bloqueo de validacion en suelo permanece activo. No se cambiaron firmware, pines, limite60%, watchdogs ni firewall. Se utiliza la app0.10.1 existente; no requiere instalar otro APK para esta entrega.

## Reglas de distancia y direccion

| Situacion | Consigna esperada |
| --- | --- |
| Objetivo centrado y distancia <=1,8m, partiendo detenido | Mantenerse detenido |
| Objetivo centrado y distancia >1,8m hasta2,2m | Avanzar |
| Ya avanzando, distancia entre1,5 y1,8m | Continuar hasta alcanzar1,5m; histeresis longitudinal |
| Al llegar a1,5m | Detener avance |
| A1,2m o menos | Detener ambos lados, sin retroceso automatico |
| Objetivo visible a izquierda, distancia valida >1,2m y hasta2,2m | Izquierdo en cero, derecho adelante, para recentrar |
| Objetivo visible a derecha, distancia valida >1,2m y hasta2,2m | Izquierdo adelante, derecho en cero, para recentrar |
| Alineado tras un giro | Finalizar giro y aplicar regla longitudinal |
| Cabeza o pies fuera del cuadro, estimacion invalida, distancia >2,2m | Cero |
| Objetivo ausente, identidad rechazada o ambigua | Parada/desarme, camara sigue buscando desde posicion detenida |
| Objetivo recuperado | Tras tres coincidencias se ofrece Reanudar; el operador autoriza |
| DETENER ROBOT | Cero y deshabilitacion, sin reanudacion automatica |

Zona central dibujada40–60% del ancho. Se conserva la histeresis horizontal existente de3 puntos porcentuales alrededor de esos limites. Solo se usa el centro del recuadro de la identidad aceptada, no el de cualquier persona detectada.

Distancia estimada por altura: d=1,5*altura_referencia/altura_actual. Mediana de tres medidas validas, rechazo de saltos de altura>25%, cuerpo completo y reinicio del filtro tras perdida. Se comprueban tanto distancia filtrada como instantanea para que una mediana anterior no autorice avanzar al acercarse a1,2m o superar2,2m.

## Procedimiento en el NUC

Publicar estos cambios del repositorio local y hacer pull en el NUC, conservando cambios locales. El hub cambio la numeracion de la ESP; usar su identificador estable confirmado:

```bash
cd /home/lumi/Desktop/Lumi
bash herramientas/lumi.sh detener
git pull --ff-only
bash herramientas/lumi.sh iniciar \
  --perfil potencia \
  --puerto /dev/serial/by-id/usb-1a86_USB_Single_Serial_5B8F034182-if00 \
  --camara 0 \
  --ensayo-elevado
```

Antes de energizar motores: comprobar que el soporte es estable, que las cuatro ruedas estan libres y que el corte de potencia esta accesible. El operador ya autorizo este ensayo; el programa no puede verificar la colocacion fisica del soporte. Arranca detenido.

### Enrolar, calibrar e iniciar

1. Con fuente de motores apagada y ESP por USB, conectar la app al NUC y pulsar DETENER.
2. Enrolar como antes: seleccionar persona, giro12s, revisar20–24 recortes y confirmar. Debe quedar Listo, sin marcha.
3. Medir1,5m desde la camara hasta el usuario. Permanecer erguido y completamente visible. Pulsar **Calibrar distancia · 1,5m** y permanecer quieto durante3s. Se requieren al menos20 recuadros validos.
4. Esperar una distancia valida y referencia de altura disponible. Si no hay20muestras o el cuerpo toca bordes, corregir encuadre y repetir calibracion. No omitirla.
5. Dejar el control manual sin habilitar. Con ruedas elevadas, encender fuente de motores12V: no debe haber movimiento por ese solo hecho.
6. Pulsar **Iniciar seguimiento del robot**. Es una accion distinta de aprobar la galeria y de calibrar.

La calibracion depende del usuario y del montaje. Cambiar de galeria, angulo, altura o resolucion requiere repetirla. La operacion de prueba de ruedas no mueve la camara, por lo que la persona debe desplazarse respecto a ella para cambiar la distancia aparente; no acredita respuesta del chasis en suelo.

### Secuencia de prueba

- Centrado a1,5m: las ruedas permanecen detenidas.
- Centrado a2,0m: las cuatro reciben avance.
- Acercarse de nuevo a1,5m: se detienen.
- A1,5–1,8m desplazarse a izquierda y derecha: debe ordenar una curva con el lado interior en cero y volver a aplicar la regla de avance al centrarse.
- Acercarse a1,2m o menos: cero en ambos lados, sin retroceso.
- Salir completamente del encuadre u ocultarse: detener y desarmar. Volver, esperar coincidencias y pulsar Reanudar; no mover antes de esa accion.
- Probar DETENER durante avance y giro: consigna cero y deshabilitacion.

## Que observar y guardar

El video WebRTC muestra lineas centrales, intencion del supervisor, estimacion en metros y consigna solicitada de cada lado en milesimas. Es una visualizacion de la decision software, no una medida de velocidad, corriente o frenado mecanico. Los recortes de enrolamiento y frames originales no se modifican por el overlay.

```bash
source /opt/ros/jazzy/setup.bash
ros2 topic echo /control/estado --once --full-length
ros2 topic echo /base/estado --once --full-length
```

Revisar ensayo_elevado, zona, intencion, izquierda/derecha, rearme_confirmado y motivo_desarme. Si no mueve, distinguir falta de calibracion, distancia invalida, perdida de identidad o ausencia de confirmacion/telemetria. No subir PWM ni desactivar cortes para ocultar esas causas.

Registros: datos/enrolamientos/movil-*; datos/procesados/control-*, base-l2-* y robot-*. Anotar fecha, version, referencia medida, escenario, esperado, observado e incidencias. El codigo solo agrega la capacidad; los resultados fisicos deben registrarse despues del ensayo real.

## Verificacion local

Pruebas de limites1,2/1,5/1,8/2,2m, histeresis, giros y centrado, ausencia/ambiguedad y no rearme automatico, prohibicion de ensayo elevado en otros perfiles y conservacion de validacion en suelo. Prueba sintetica de histograma -> seleccion -> calibracion de altura -> observacion -> supervisor -> consignas del puente. Se mantienen las regresiones anteriores de enrolamiento y paradas. No se activaron camara ni motores desde las herramientas al preparar esta entrega.

Resultado de esta entrega: 44 pruebas locales correctas entre seguimiento, enrolamiento, rearme, HTTP, video y cierre. Inspeccion visual del overlay con una imagen sintetica. Ensayo fisico del seguimiento pendiente en el NUC del laboratorio.
La vista WebRTC muestra una cruceta central. La calibracion manual toma un minimo de 3 segundos y puede esperar hasta 8 para reunir 20 cajas completas a 1,5 m. En ensayo elevado se admite corregir hacia un lado si solo se recorta lateralmente la caja y la altura sigue estable y dentro del rango. El recorte lateral bloquea el avance centrado y cualquier movimiento en perfil potencia sin ensayo elevado. Al cambiar entre caja completa y recortada se reinicia el filtro. El pie del video muestra los valores solicitados por ROS y los aplicados que reporta la ESP.
