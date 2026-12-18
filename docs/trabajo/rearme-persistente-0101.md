# Mando persistente y confirmacion de rearme — 0.10.1

Fecha: 14/12/2026. Cambios en app y NUC; firmware L2 sin cambios. No se modifican pines, potencia maxima, firewall, identificador ni plazos de caducidad.

## Observacion y alcance del diagnostico

El operador informa un unico estado armed=true seguido de desarme. La captura disponible muestra motivo=operador, bridge_fault=supervisor_detenido y vision_estado=seleccionando. Eso prueba una solicitud de parada por la API, pero no identifica quien pulso un boton ni la primera causa: app, enrolamiento y otras rutas automaticas tambien enviaban STOP bajo la misma etiqueta. No se atribuye una causa fisica definitiva sin el registro de la transicion en el NUC.

La habilitacion ya era una accion de pulsacion unica. Esta entrega refuerza la persistencia, distingue confirmacion de solicitud y mejora la trazabilidad de los desarmes.

## Comportamiento esperado

| Accion o condicion | Consigna / habilitacion |
| --- | --- |
| Pulsar Habilitar mando una vez | Solicita rearme nuevo. No hay que mantener pulsado |
| Esperar confirmacion | Consignas cero; la app indica Habilitando |
| Rearme confirmado y joystick sin tocar | Permanece habilitado; supervisor y puente renuevan cero |
| Mantener joystick o boton de giro | Renueva el gesto a10Hz y envia las consignas permitidas |
| Soltar joystick | Envia cero, cierra el gesto y conserva la habilitacion normal |
| Plegar el panel manual | Suelta el gesto; no desarma por plegar la interfaz |
| Reabrir el mismo modo manual | No reinicia la habilitacion ni cambia el ID de rearme |
| DETENER ROBOT | Cero, deshabilitacion y modo detenido, tanto en manual como seguimiento |
| Enrolamiento, revision o calibracion | Motores deshabilitados |
| Perdida real de camara/USB, gesto caducado, fallo o app en segundo plano | Parada y rearme explicito; se conservan las comprobaciones |
| Reconectar o recuperar identidad | No reanuda motores automaticamente |

DETENER no es la unica causa admisible de parada: no se eliminan protecciones de comunicacion ni de vision para sostener el armado artificialmente.

## Cambios de confirmacion

El puente agrega al estado ROS `rearme_id` y `rearme_confirmado`; no cambia la trama USB ni la telemetria del firmware. Marca confirmacion solo despues de observar una secuencia que reconoce el rearme actual y estado armado. Al confirmar renueva inmediatamente una consigna cero, evitando un ciclo vacio de renovacion.

El supervisor no toma un armed=true aislado como confirmacion del nuevo rearme. Exige que el ID coincida y que el puente declare confirmacion. Las consignas permanecen cero hasta entonces. Se mantienen el plazo de confirmacion de500ms y los watchdogs anteriores.

Esto elimina una condicion posible de confusion con telemetria de un rearme anterior; no demuestra por si solo que fuera la causa exclusiva del caso del laboratorio.

## Trazabilidad de las paradas

Las solicitudes de parada admiten origenes conocidos: boton_detener, desconexion_app, app_segundo_plano, error_estado_app, video_no_reciente, conexion_no_disponible, error_mando, error_seguimiento, calibracion y enrolamiento. Las solicitudes anteriores sin origen conservan operador por compatibilidad.

`motivo_desarme` conserva el motivo de la primera deshabilitacion de la autorizacion activa; paradas posteriores no lo sustituyen. Una habilitacion nueva lo reinicia. La app muestra ese campo junto al modo, confirmacion, pedidos por lado, aplicados y secuencia.

Con STOP durante seguimiento se detienen los motores pero la camara puede continuar reconociendo. La app ofrece reanudar explicitamente cuando la sesion visual sigue activa y el control esta deshabilitado. No vuelve a enrolar ni reinicia motores por recibir otra imagen.

## Instalacion y prueba en laboratorio

Publicar los cambios revisados del repositorio del PC y hacer pull en NUC conservando cambios locales. Instalar APK0.10.1 sobre0.10.0, firmado con la misma clave. Actualizar ambos extremos: la app nueva espera el campo de confirmacion del supervisor nuevo.

Mantener fuente de motores apagada y firmware seco ya comprobado:

```bash
cd /home/lumi/Desktop/Lumi
git pull --ff-only
bash herramientas/lumi.sh detener
bash herramientas/lumi.sh iniciar --perfil seco --puerto /dev/ttyACM0 --camara 0
```

1. Conectar app y camara; cancelar enrolamiento pendiente para aislar la prueba.
2. Abrir manual y pulsar Habilitar una vez. Esperar Habilitado/rearme confirmado.
3. Esperar cinco segundos sin joystick: armado debe persistir con pedidos cero.
4. Mover joystick, comprobar Pedido I/D, soltar y comprobar cero sin desarme.
5. Plegar y reabrir panel: debe conservar habilitacion, con cero mientras no haya gesto.
6. Pulsar DETENER: habilitado y armado deben pasar a false.
7. Volver a habilitar y comprobar app en segundo plano y perdida de camara/comunicacion: deben detener/desarmar, con causa visible y sin marcha automatica al volver.

En seco applied_left/right siempre0, aunque left/right cambien. No cargar firmware de potencia para resolver un fallo de armado. Si vuelve a caer, registrar motivo_desarme, motivo, base.fault y base.bridge_fault; no eliminar watchdogs.

## Evidencia local y limites

Pruebas con ACK diferido y telemetria por copia, cinco segundos de habilitacion sin gesto, movimiento/soltar sin desarme, rechazo de ACK de otro ID, ordenes cero antes de confirmar, STOP en manual y seguimiento, preservacion de causa y reapertura del mismo modo. Pruebas sinteticas: no equivalen a latencia real del NUC/Android/USB. Falta repetir el caso con el hardware del laboratorio.
