# ArUco para LUMI — investigación y propuesta

Fecha de consulta 17/12/2026. Estado de investigación, pendiente de implementación y validación física. El profesor autorizó evaluar marcadores según lo informado por el equipo. La rama activa `arUco-marker` ya existe y parte del mismo commit 2fbbfd8 que `feat/pipeline-percepcion`. Este documento registra propuestas para revisar.

## Qué aporta al problema actual

ArUco es un marcador cuadrado con borde negro, patrón binario e identificador. OpenCV obtiene su ID y cuatro esquinas. Con tamaño físico conocido y cámara calibrada se estima su posición. El usuario llevaría una tarjeta rígida visible para el robot. [Detección oficial](https://docs.opencv.org/4.13.0/d5/dae/tutorial_aruco_detection.html).

Para LUMI, la ventaja es medir respecto de una referencia geométrica fija. Permite evaluar seguimiento aunque los pies queden fuera del encuadre y comparar esa distancia con la estimación actual por altura. El histograma puede seguir identificando al usuario. La carga adicional se medirá en el NUC, con presupuesto inicial de diez imágenes por segundo. La investigación no demuestra todavía precisión, disponibilidad ni rendimiento en nuestro montaje.

## Propuesta del piloto

Usar el modo híbrido como primera integración. OpenVINO detecta personas, el histograma identifica al enrolado y ArUco aporta posición y distancia de la tarjeta asociada. Un marcador aislado que pertenezca a otro usuario no debe autorizar seguimiento. Su centro debe asociarse inequívocamente al recuadro del objetivo y al ID permitido. Si las cajas se solapan, rechazar la asociación dudosa. Basta una caja parcial si permite esa asociación y el marcador es completo.

En un diagnóstico separado y sin potencia, medir ArUco solo para distinguir errores geométricos de errores de identidad. Convertir el marcador en identidad principal sería otra decisión de producto. Un ID impreso puede copiarse y una tarjeta puede transferirse a otra persona.

### Impresión y colocación

Propuesta inicial por probar: diccionario `DICT_4X4_50`, ID0 y tarjetas con lado negro exterior de 15 y 20 cm. Medir la impresión real, incluido el borde negro y excluido el margen blanco. Los centímetros propuestos no garantizan alcance. Usar blanco alrededor, superficie plana, soporte rígido y acabado mate. La API prevista es `cv2.aruco.generateImageMarker`. [Generación y diccionarios](https://docs.opencv.org/4.13.0/d5/dae/tutorial_aruco_detection.html).

Para caminar alejándose del robot, colocar la tarjeta en la espalda o mochila, a una altura visible desde la cámara. Para ensayar de frente, colocarla delante. Una tarjeta a la espalda deja de verse al girar de frente. Una ampliación posible utiliza IDs distintos delante y detrás, asociados al mismo usuario. Con dos tarjetas simultáneas hay que resolver asociación y geometría, evitando promediar posiciones de superficies distintas sin modelo.

El papel doblado, los reflejos, el movimiento rápido, la poca iluminación y la vista casi de canto deben incluirse en las pruebas. Perder esquinas o tapar un marcador puede impedir medir. Un tablero rígido de varios marcadores podría mejorar disponibilidad parcial si se conoce su disposición relativa. Un conjunto repartido sobre ropa flexible no tiene automáticamente esa geometría conocida. [Tableros](https://docs.opencv.org/4.13.0/db/da9/tutorial_aruco_board_detection.html).

## Calibración requerida

La calibración actual toma una referencia corporal a 1,5 m. ArUco requiere otra calibración, la óptica de la cámara. Propuesta de trabajo: capturar 20–30 vistas variadas de un tablero ChArUco o ajedrez medido, cubriendo centro, bordes, inclinaciones y tamaños. Guardar matriz K, distorsión, resolución, giro, enfoque y errores de reproyección. Reservar vistas independientes para comprobar el ajuste. El número de vistas es una propuesta del piloto. [Calibración de cámara](https://docs.opencv.org/4.13.0/dc/dbb/tutorial_py_calibration.html).

ChArUco sirve como patrón de calibración y OpenCV recomienda sus esquinas por precisión. Para seguir a una persona se puede usar después una sola tarjeta ArUco. [Calibración ChArUco](https://docs.opencv.org/4.13.0/da/d13/tutorial_aruco_calibration.html).

Conservar el montaje y modo de captura elegidos. En LUMI la imagen puede rotarse 90 o 270 grados antes del detector. La primera implementación debería calibrar y medir en exactamente ese espacio de imagen, sin mezclar una K horizontal con coordenadas verticales. Una transformación de coordenadas permitiría reutilizar parámetros, pero requiere implementación y comprobación propias. Evitar zoom, recortes o cambios de enfoque entre calibración y prueba. Documentar el enfoque usado y comprobar si puede fijarse en esta C925e.

Calibrar la óptica y validar físicamente a 1,5 m son pasos diferentes. También hay que medir la posición e inclinación de la cámara respecto al robot y definir desde qué punto del chasis se mide la separación.

## Cálculo de posición y distancia

APIs previstas: `cv2.aruco.ArucoDetector`, refinamiento de esquinas y `cv2.solvePnPGeneric` con `SOLVEPNP_IPPE_SQUARE`. Definir las cuatro esquinas 3D con el orden requerido y el lado expresado en metros. Registrar las soluciones candidatas, profundidad positiva, reproyección y coherencia temporal. Las superficies planas pueden producir ambigüedad de pose. Una reproyección pequeña por sí sola no garantiza distancia correcta. [Pose y convenciones](https://docs.opencv.org/4.13.0/d5/d1f/calib3d_solvePnP.html).

OpenCV entrega `rvec` y `tvec`, este último en las unidades del lado declarado. Sus ejes de cámara son X hacia la derecha, Y hacia abajo y Z hacia delante. `tvec.z` mide profundidad óptica y `norm(tvec)` separación espacial hasta el centro del marcador. Para el control del robot se propone transformar el punto al marco de la base y usar distancia horizontal y ángulo de dirección, evitando confundir altura de montaje con separación sobre el suelo. [Modelo PnP](https://docs.opencv.org/4.13.0/d5/d1f/calib3d_solvePnP.html).

La magnitud obtenida corresponde al centro de la tarjeta. Debe quedar definido cómo se relaciona con el requisito de 1,5 m respecto de la persona, teniendo en cuenta tarjeta, torso y posición de cámara. Fijar esa convención en el piloto antes de ajustar umbrales.

## Integración propuesta en el repositorio

```text
C925e y giro configurado
  ├─ OpenVINO → recuadro → histograma → identidad
  └─ ArUco → esquinas + ID → pose + calidad
                ↓ asociación por usuario y tiempo
        observación ROS → supervisor → USB L2 → ESP
```

Conservar el modo actual por altura mediante selección de proveedor. Ubicaciones propuestas para la implementación posterior: `software/percepcion/aruco/` para medición y diagnóstico, herramientas de calibración bajo `herramientas/`, configuración bajo `software/configuracion/`. Calibraciones y capturas reales en `datos/`, fuera de Git.

Revisar `observacion()` en `software/comunicacion/vision_ros.py` y validaciones del supervisor. El contrato actual rechaza métodos distintos de histograma. En modo híbrido la identidad puede mantener `metodo=histograma` y declarar por separado `fuente_distancia=aruco`. Añadir ID, tamaño, pose, calidad, calibración usada y tiempo de captura. Cambiar únicamente el proveedor de distancia no debe exigir cabeza y pies visibles ni activar de nuevo la referencia de altura.

Mantener ROS como autoridad única, rearme confirmado y envío USB periódico. Si falta marcador, identidad, asociación, calibración o medida vigente, ordenar parada con motivo visible. Tras pérdida, conservar recuperación desde reposo y reanudación explícita. La app seleccionaría el modo y mostraría ID vinculado, medida y causa de rechazo. Ajustar el enrolamiento para comprobar la vinculación de tarjeta y persona sin exigir ver la tarjeta durante toda la vuelta.

La cámara sigue compartida con WebRTC. No se añaden cámaras ni nodos ESP para ArUco. Probar primero el proveedor sin actuación, luego consignas registradas y finalmente ruedas elevadas. La actuación en suelo sigue pendiente de la evaluación acordada.

## Experimentos antes de integrar movimiento

| Ensayo | Procedimiento propuesto | Resultado que registrar |
| --- | --- | --- |
| Distancia | Tres tomas independientes a 1,2/1,5/1,8/2,0/2,2 m, con cinta métrica | Error absoluto, p95, sesgo, porcentaje de medidas válidas |
| Dirección | Centro y laterales, inclinaciones 0/15/30/45 grados | Error, rechazos, saltos y signo del giro |
| Tarjeta | Comparar 15/20 cm, frente y espalda | Alcance, tamaño observado, calidad y pérdidas |
| Luz y movimiento | Interior, exterior, transición, caminar y parar | Disponibilidad y tiempo de recuperación |
| Asociación | Distractor con otro ID, cruce, ID duplicado, tarjeta ausente | Aceptaciones indebidas y sustituciones |
| Control | Parada, pérdida y retorno, USB interrumpido | Consigna ROS y estado ESP correlacionados |
| Rendimiento | Diez FPS, CPU, RAM, latencia p50/p95 | Coste adicional y fluidez de app |

Primero calibrar parámetros y después evaluar con tomas independientes. Conservar el criterio previo de al menos 90 % de estimaciones válidas con error absoluto ≤0,2 m para la prueba de distancia y reportar también disponibilidad. Un método que mida bien solo unos pocos fotogramas no permite buen seguimiento. Las oclusiones no deben producir avance indebido.

Hasta comprobar otro alcance, el límite actual de 2,2 m sigue siendo una condición explícita del controlador. Para evaluar precisión más allá de ese rango, grabar sin actuación. Los vídeos antiguos sin marcador permiten la referencia del método por altura, pero requieren nuevas capturas con tarjeta para evaluar ArUco.

## Compatibilidad comprobada y siguiente entrega

En el entorno local de Windows se comprobó OpenCV4.14.0 y disponibilidad de `cv2.aruco.ArucoDetector`. Verificar la API también en el NUC. No deducir necesidad de reinstalar OpenCV por guías antiguas. La investigación no ha probado captura ArUco real en el NUC.

Orden propuesto de implementación: generador e impresión, calibración óptica, medición y diagnóstico sin motores, asociación con histograma, contrato ROS y app, prueba de ruedas elevadas y evaluación final. El primer resultado revisable debe mostrar ID, ejes, distancia y calidad sobre la misma imagen que usa el controlador.
