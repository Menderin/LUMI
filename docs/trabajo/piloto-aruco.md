# Piloto histograma + ArUco en el NUC

Rama `arUco-marker`. Primera entrega de impresión, calibración óptica y prueba de distancia, ejecutada como programa de escritorio en Ubuntu. La aplicación móvil y la integración de motores se incorporarán después de medir la calidad del proveedor. Este ejecutor abre su propia cámara y guarda resultados en directorios nuevos. Cerrar LUMI antes de abrirlo para liberar la cámara.

## Imprimir

Para papel carta, generar con `--papel carta`. También se admite A4. Imprimir en el tamaño de papel elegido, tamaño real 100 %, blanco y negro, sin «ajustar a página». Verificar con regla la línea de 100 mm y las dimensiones siguientes.

| Archivo generado | Medida del patrón |
| --- | --- |
| `marcador-0-150mm.pdf` | Lado negro exterior de 150 mm, ID0 |
| `marcador-0-180mm.pdf` | Lado negro exterior de 180 mm, ID0 |
| `charuco-5x7-30mm.pdf` | Tablero de 150×210 mm, cuadrados de 30 mm y marcadores interiores de 22 mm |

Los marcadores usan DICT_4X4_50. Se eligieron 150/180 mm para imprimir con margen en A4. La investigación proponía explorar 150/200 mm, los 200 mm exigirían revisar los márgenes de impresión. Para empezar basta el marcador de 180 mm y el tablero ChArUco. Pegar ambos sobre soportes planos y rígidos, sin reflejos ni deformación. Conservar margen blanco. No llevar las dos copias del ID0 simultáneamente en escena. Si la impresión cambia de escala, reimprimir antes de calibrar, ya que el tablero está definido con cuadrados de 30 mm.

Recrear los PDF en el NUC requiere ReportLab, solo para el generador.

```bash
cd /home/lumi/Desktop/Lumi
source .venv-practica/bin/activate
python -m pip install -r software/percepcion/aruco/requirements-impresion.txt
python -m software.percepcion.aruco imprimir --papel carta --salida datos/aruco/impresos
```

## Preparación

Publicar los cambios del clon de desarrollo y hacer pull en esta rama del NUC. Comandos desde una terminal de Ubuntu Desktop con acceso a pantalla. Las ventanas OpenCV requieren una sesión gráfica.

```bash
cd /home/lumi/Desktop/Lumi
bash herramientas/lumi.sh detener
git switch arUco-marker
git pull --ff-only
source .venv-practica/bin/activate
python -c "import cv2; print(cv2.__version__); print(cv2.aruco.ArucoDetector)"
```

OpenCV y OpenVINO son los del entorno existente. ReportLab solo se importa al imprimir. El detector de personas utiliza los pesos existentes de person-detection-0202 y dos hilos. Mantener el mismo enfoque y zoom entre calibración y prueba. Registrar si se usa autofocus. Una variación óptica exige revisar la calibración.

## Calibrar la cámara

Con la cámara vertical, usar el giro que dejó las personas derechas. Los ejemplos usan 90, sustituir por 270 en ambos programas si corresponde. Se solicita captura640×480 y se conservan las dimensiones efectivamente recibidas después del giro.

```bash
python -m software.percepcion.aruco calibrar --camara 0 --giro-camara 90 --salida datos/aruco/calibracion-01
```

Mover el tablero por centro y bordes, variando inclinación y distancia, sin doblarlo. Pulsar C para guardar una vista cuando se detecten al menos doce esquinas ChArUco. Espaciar las vistas, sin guardar siempre la misma pose. Tomar 20–30 vistas útiles, el cálculo permite desde quince. Pulsar S para calcular y guardar `calibracion.json`. ESC cancela.

Se guardan las vistas originales, matriz K, distorsión, resolución, giro, RMS y errores por vista. Un ajuste con RMS bajo todavía requiere comprobar distancias independientes. La interfaz conserva los datos para revisar vistas deficientes y repetir en un directorio distinto. El programa rechaza reutilizar parámetros con otra resolución o giro. No mezclar las referencias corporales antiguas con esta calibración óptica.

## Prueba geométrica primero

Fijar el marcador de180mm plano y visible. Medir con cinta desde la lente al centro de la tarjeta en línea recta. El valor `--real-m` es la distancia de referencia de esa toma, sin cambiarla durante la grabación. Probar por separado las marcas1,2/1,5/1,8/2,0/2,2m y repetir tres veces, cada vez en una carpeta nueva.

```bash
python -m software.percepcion.aruco distancia --camara 0 --giro-camara 90 --calibracion datos/aruco/calibracion-01/calibracion.json --solo-aruco --lado-m 0.18 --id 0 --real-m 1.5 --salida datos/aruco/geometria-15-toma1
```

Esta opción aísla la geometría. Se muestran ID, esquinas, ejes y distancia al centro de tarjeta. También se registra profundidad óptica, ángulo y reproyección. Si se usa la hoja de150mm, pasar `--lado-m 0.15`. Medir el lado exterior negro real y ajustar el valor si existe una pequeña diferencia de impresión. ESC termina y guarda el resumen.

La prueba rechaza el ID duplicado, esquinas cerca del borde, marcadores con lado observado menor de20px, pose detrás de la cámara o reproyección mayor de3px. Son parámetros iniciales del piloto, no criterios de precisión demostrados. PnP plano puede tener soluciones ambiguas, el CSV de reproyección no acredita por sí solo una medida correcta. Validar con las marcas y con distintas inclinaciones. El movimiento rápido, oclusión, reflejos y papel deformado pueden invalidar la medición.

## Prueba híbrida

Usar una galería aprobada que el servidor móvil ya guardó en `datos/enrolamientos/.../galeria-1`. El parámetro debe apuntar a la carpeta con `galeria.json` y los recortes. Conviene tomar un enrolamiento con ropa y tarjeta del piloto para evitar que el añadido blanco cambie el descriptor. Se reutilizan el histograma HSV, Bhattacharyya mínimo y la decisión por umbral/margen existentes. Valores iniciales0,45/0,08, configurables por línea de comandos. Conservar los mismos parámetros al comparar tomas.

```bash
python -m software.percepcion.aruco distancia --camara 0 --giro-camara 90 --calibracion datos/aruco/calibracion-01/calibracion.json --galeria datos/enrolamientos/SESION/galeria-1 --lado-m 0.18 --id 0 --real-m 1.5 --salida datos/aruco/hibrido-15-toma1
```

Sustituir SESION por el directorio real. Solo se acepta el marcador si su centro pertenece inequívocamente al recuadro del usuario reconocido. El recuadro puede ser parcial. Cuando hay solapamiento de personas, identidad ambigua o marcador ajeno, se registra rechazo. Primer piloto con ID0 y una tarjeta a la vez. Para seguir a alguien alejándose se coloca en la espalda, para la prueba frontal se coloca delante. Una tarjeta oculta deja de aportar distancia.

## Resultados y siguiente etapa

Cada corrida conserva `ejecucion.json`, `mediciones.csv` y `resumen.json`. El CSV registra cada frame aceptado o rechazado y su motivo. El resumen incluye disponibilidad, error medio/p95, proporción con error≤0,2m y latencia p95. El error solo se calcula si se pasó `--real-m`. Si la persona camina durante una toma con referencia fija, ese error pierde validez. Para recorridos sin referencia por frame, omitir `--real-m`.

Las medidas son lente–tarjeta. El siguiente paso es comprobar el ajuste de cámara a base del robot y la convención de separación de1,5m antes de alimentar el supervisor. Este ejecutor no publica órdenes ROS ni abre el puerto de motores. El servidor y la app actuales siguen disponibles para su flujo habitual.

Comprobaciones locales: pose sintética con distorsión y laterales, rechazo de asociación a distractor/solapamiento, incompatibilidad de giro/resolución y geometría del tablero. Los PDFs fueron generados y revisados visualmente tras renderizarlos. Falta ejecutar calibración y medición con la C925e real en el NUC. La investigación de referencia se encuentra en `investigacion-aruco.md`.
## App 0.10.6 y gateway

La app0.10.6 recibe medidas ArUco del servidor, dibuja el contorno e ID en WebRTC y muestra el motivo de rechazo. El proveedor se selecciona al arrancar el NUC mediante --calibracion-aruco, --aruco-lado-m y --aruco-id. Conservar --giro-camara90 o270 según el montaje calibrado. Sin el parámetro de calibración ArUco se utiliza el proveedor corporal existente.

Primer arranque para verificar vídeo y enrolamiento, con base simulada:

```bash
bash herramientas/lumi.sh iniciar --perfil simulacion --camara 0 --giro-camara 90 --calibracion-aruco datos/aruco/calibracion-01/calibracion.json --aruco-lado-m 0.18 --aruco-id 0
```

Enrolar y confirmar la galería como antes, llevando la tarjeta para que los recortes representen la ropa del piloto. En ArUco se oculta la recalibración corporal, la referencia procede del tablero. El ID0 debe quedar inequívocamente dentro de la caja del usuario reconocido. Marcador ausente, duplicado, sin asociación o con pose rechazada produce distancia inválida de inmediato. Tres mediciones consecutivas permiten estabilizar la distancia. En la observación ROS se conserva identidad histograma y se añade fuente_distancia=aruco.

Para repetir el ensayo físico autorizado con ruedas elevadas se utiliza perfil potencia, puerto de la ESP y --ensayo-elevado, además de los parámetros de cámara y ArUco. Primero comprobar distancia real con las pruebas de esta guía. La medida sigue siendo lente–tarjeta y la validación en suelo permanece pendiente. El rango del controlador se conserva en1,2–2,2m. No se aprueba validación física ni se habilita perfil de suelo por cargar una calibración óptica.

Comprobación local adicional: 28 pruebas correctas de proveedor, marcador sintético real, asociación, gateway/observación ROS, regresión del proveedor corporal y WebRTC. APK0.10.6 compilado, versionCode25, firma compatible con la entrega anterior. La cámara y los motores reales requieren prueba en el NUC.
## Seguimiento ArUco y motores — 2026-12-17

El equipo informa buena precisión en las comprobaciones a1,5/2m y autoriza probar su conexión al movimiento. Es una observación de laboratorio comunicada por usuario, pendiente de revisar sus resúmenes. El proveedor ya alimenta /percepcion/objetivo y el supervisor. Se comprueba fuente_distancia=aruco y se mantiene histograma como identidad.

Para imagen vertical, el centro del recuadro del usuario entre30% y70% permite avance recto. Al salir a izquierda gira avanzando solo el lado derecho; al salir a derecha avanza solo el izquierdo. Un giro a izquierda termina al volver a35%, uno a derecha al volver a65%. La demanda longitudinal se conserva durante la corrección de rumbo. Al superar1,8m comienza avance centrado y al volver a1,5m se detiene; a1,2m o menos también se detiene. No hay retroceso automático. El rango superior existente sigue en2,2m. Estas fronteras se aplican a las medidas del proveedor y su mediana, con vigilancia de la instantánea.

Cambiar fuente, galería, sesión de cámara o identificador de calibración invalida la habilitación previa. Marcador ausente o medida rechazada produce cero sin reutilizar la última distancia. Pérdida de identidad exige reanudación explícita. El perfil de suelo continúa bloqueado hasta validar su geometría y separación. El ensayo autorizado utiliza ruedas elevadas.

```bash
bash herramientas/lumi.sh iniciar --perfil potencia --puerto /dev/serial/by-id/usb-1a86_USB_Single_Serial_5B8F034182-if00 --camara 0 --giro-camara 90 --ensayo-elevado --calibracion-aruco datos/aruco/calibracion-01/calibracion.json --aruco-lado-m 0.18 --aruco-id 0
```

Se conserva APK0.10.6. Publicar esta rama y actualizar NUC antes del ensayo. Enrolar llevando el marcador, aprobar y después pulsar Iniciar seguimiento. Probar centrado a2m, desplazamiento lateral y retorno al centro, acercamiento a1,5m y ocultación del marcador. Revisar valores ROS y ESP en la app.

Pruebas locales observadas:46 correctas. El caso ampliado usa imágenes de un ID0 renderizado y cajas de identidad simuladas, convierte medidas ArUco a observación ROS, comprueba avance/parada y consignas del puente L2 simulado. Las pruebas de zona ejercitan histéresis, retorno al avance y cambio de calibración. El marcador frontal centrado evidenció soluciones IPPE con reproyección inaceptable; se añadió resolución ITERATIVE de respaldo, sujeta a profundidad positiva y al mismo límite de reproyección. Cámara, motores y respuesta física no se han ejecutado desde este PC.
## Curva progresiva ArUco — actualización del ensayo

El usuario modifica la consigna longitudinal. Se aplica su última descripción: en1,5m avanza con PWM normal, por debajo reduce progresivamente y en1,2m o menos detiene. Este apartado sustituye la regla anterior de esperar hasta1,8m en modo ArUco. La zona30–70% y el retorno35/65% se conservan.

La curva lineal usa la menor distancia entre mediana e instantánea. Desde1,2m el PWM sube de cero al máximo al llegar a1,8m. Para limite600 los puntos son1,35m=150,1,5m=300,1,65m=450 y1,8m=600, equivalentes a15/30/45/60%. Entre1,8y2,2m mantiene el máximo. Por encima de2,2m se conserva la parada de rango. En giro se aplica el mismo PWM al lado exterior. No se estima velocidad física de ruedas. Los valores bajos pueden resultar insuficientes para vencer el rozamiento del motor.

Es una curva para el ensayo solicitado con ruedas elevadas. A1,5m ordena avance, así que la separación puede disminuir si la persona está quieta. Las funciones de pérdida, medida inválida, rearme y STOP permanecen comprobadas. La aprobación de la calibración óptica por sí sola no valida movimiento en suelo.

Verificaciones observadas:43 pruebas correctas, incluida curva monotónica por tramos, corte inferior y superior, giro escalado, distancia instantánea más cercana, medida inválida y cadena del marcador al puente simulado. APK0.10.6 y comando previo. Actualizar y reiniciar el NUC tras publicar los cambios.

## Corrección de arranque por ruta ArUco

El parámetro calibracion_aruco usa Path. Se convierte a texto al escribir ejecucion.json del launcher y configuracion.json del hilo de cámara. Antes provocaba TypeError PosixPath is not JSON serializable. Trece pruebas correctas de cierre, gateway y ArUco, con regresiones para ambos guardados de configuración. Publicar, actualizar el NUC y repetir el mismo comando. APK0.10.6.

## Avisos de calibración en modo ArUco

El arranque distingue la calibración óptica guardada de la calibración corporal a1,5m. La app0.10.7 muestra la preparación indicada por el proveedor y evita la instrucción corporal fija durante el enrolamiento ArUco. La óptica ya calibrada se reutiliza mientras se conserve su configuración. Trece pruebas de arranque, servidor y proveedor correctas. El APK0.10.6 es compatible con el seguimiento, la actualización0.10.7 corrige los textos.
## Enrolamiento multizona y recuperación en app0.10.8

Solicitud del operador: cubrir laterales y automatizar la reanudación después de pérdida visual. En modo ArUco la captura dura36s después de3s de preparación. Tramos guiados de12s en centro, izquierda y derecha. Desplazarse suavemente y girar sin salir del encuadre ni superponerse con otra persona. Se conservan24recortes, ocho por tramo. Si una zona carece de ocho cajas completas, falla el intento con mensaje y se puede repetir. El servidor continúa abierto. Una mayor diversidad puede mejorar el histograma, su resultado debe verificarse con tomas independientes. Enrolar de nuevo para obtener la galería multizona.

Al iniciar seguimiento en la app0.10.8 queda activa la recuperación automática para ArUco. Se consulta estado cada100ms y el temporizador comprueba condiciones a ese ritmo. Solo se solicita reanudar si el controlador está perdido por identidad, hay tres coincidencias consecutivas y una medida vigente dentro de1,2–2,2m, con vídeo reciente y misma sesión/calibración. La acción HTTP queda en una sola operación en vuelo. La recuperación reanuda movimiento sin otra pulsación del operador.

DETENER, cambio a manual, nuevo enrolamiento, recalibración, segundo plano y error de conexión cancelan la recuperación. También se cancela por cambio de sesión/calibración. Después se requiere volver a iniciar seguimiento expresamente. Habilitar y STOP comparten orden FIFO y una generación de cancelación para descartar habilitaciones pendientes. Ante fallo HTTP durante reanudación se solicita parada y se requiere nueva intervención manual. No se añaden giros de búsqueda mientras falta identidad o marcador.

Mismo comando de arranque ArUco y APK0.10.8. Pruebas locales:26 correctas, incluidas extracción por zona y rechazo de cobertura incompleta, más regresiones del gateway y seguimiento. APK compilado. La recuperación debe verificarse en Android/NUC real con ruedas elevadas, incluyendo oclusión, retorno, STOP y segundo plano. La compilación no acredita ese comportamiento físico.
## Perfil de ropa y máscara ArUco — app0.10.9

Nueva opción --perfil-histograma ropa en el mismo comando de inicio. El perfil clasico sigue disponible y es el predeterminado. Llevar el marcador durante el enrolamiento y reconocimiento. Se detectan los marcadores DICT_4X4_50 sobre el fotograma completo y se excluye su polígono ampliado1,35veces. Durante la extracción se guardan polígonos en coordenadas del recorte para calcular la galería con esa misma exclusión. Las imágenes originales permanecen en la galería. La máscara permite omitir tarjeta y parte del margen blanco, no reconstruye la ropa oculta. Si el cuaderno sobresale mucho de esa máscara puede seguir aportando color, reducir el soporte al tamaño necesario. Si no se detecta un marcador, no puede generarse su máscara.

El descriptor experimental conserva dos regiones centrales y combina128bins H-S para píxeles con S>=32 y V>=50 con tres grupos acromáticos de luminosidad, separados en V64/192. Se normaliza cada región con sus píxeles disponibles y se rechaza si queda menos del10% o menos de16píxeles útiles. Los umbrales son iniciales y deben compararse con distractores y transiciones de luz. El nuevo tratamiento reduce dependencia del tono en negros, blancos y grises; la luminosidad continúa afectada por iluminación y exposición. No se declara una mejora física por las pruebas sintéticas.

App0.10.9 muestra el perfil activo. Publicar y actualizar NUC, instalar APK y realizar nuevo enrolamiento multizona con la tarjeta. Mantener inicialmente umbral0,45 y margen0,08 como configuración provisional, comprobar falsas aceptaciones además de rechazos. Para volver al respaldo usar --perfil-histograma clasico y repetir el enrolamiento. Las galerías previas siguen guardadas. El formato del nuevo descriptor es distinto, su NPZ indica metodo histograma_ropa y metadata. Los bancos offline históricos continúan usando su descriptor clásico, no comparan automáticamente el nuevo perfil.

Verificación local:22pruebas correctas de descriptor, máscara, colores neutros, aprobación y persistencia de galería, servidor, multizona y seguimiento. APK0.10.9 compilado y firma verificada. Falta comparación en cámara real de ropa oscura/clara y distractores con ropa similar. Primero ensayo con ruedas elevadas.
## Enrolamiento continuo24s — APK0.10.10

Este apartado sustituye la captura multizona36s. En ArUco ahora se graban24s continuos, ocho en centro, ocho a izquierda y ocho a derecha. La pérdida de detección durante preparación/captura no reinicia ni corta el intento. Se omiten las muestras fallidas. Tras perder selección se conserva su última referencia y se exige reasociar el mismo ID ArUco a una única caja antes de seguir aceptando muestras. No aceptar simplemente a la única persona nueva que aparezca.

Cada frame se registra con caja seleccionada, zona, motivo y validez de recorte. Para el perfil ropa, se comprueba que quede suficiente ropa útil tras excluir marcador y margen. La tarjeta puede ocultarse mientras gira si la selección conserva continuidad. El histograma de captura es el descriptor de esa imagen, todavía no una comparación con una identidad entrenada. No se prometen dos vueltas exactas; girar pausado y conservar el encuadre durante cada tramo.

Se guardan enrolamiento-N.avi original, enrolamiento-N-revision.avi anotado con máscara e histograma, y JSON de captura/extracción. Los clips se conservan aunque falle la cobertura final. La galería requiere al menos12 muestras válidas por zona, mínimo36 total. Se conserva el máximo disponible hasta80 por zona, tope240, seleccionando temporalmente si sobran. El filtro original de bordes permanece y la máscara de captura se reutiliza en los recortes. Más frames correlacionados no prueban mejora de identidad; comparar con distractores.

La galería se muestra en páginas de24 recortes con Siguiente página. Confirmar se habilita al haber llegado a la última página. El histograma clásico y el perfil ropa admiten hasta240 muestras en este banco. Los experimentos PCA/re-ID mantienen sus límites. La configuración, las representaciones y los originales quedan guardados para comparación posterior.

Publicar los cambios, actualizar NUC e instalar APK0.10.10. Mismo comando con --perfil-histograma ropa. Hacer nuevo enrolamiento. Pruebas locales:23correctas, incluida captura completa con pérdidas intermedias, recuperación de selección, grabación original/anotada, selección por zona, paginación de galería y aprobación de más de36 recortes. APK compilado y verificado. Interacción de páginas y cámara real pendiente de prueba en el móvil/NUC.
## Ajuste de tiempos con traslados

Por petición del operador, el enrolamiento ArUco se organiza en10s centro,3s traslado a izquierda,10s izquierda,3s traslado a derecha y10s derecha. Total36s de vídeo después de la preparación. Se conserva la grabación continua durante los dos traslados, se anotan como zona=-1 y motivo=transicion, y se excluyen de la galería aunque exista una detección correcta. La app muestra la instrucción y cuenta restante de la fase mediante el mensaje del NUC.

Mínimo12 muestras válidas por zona, tope80 por zona y240 total. Las pérdidas siguen sin reiniciar el intento. APK0.10.10 compatible, cambio en NUC y mismo comando. Actualizar y reiniciar cuando termine la prueba en curso. Catorce pruebas correctas, incluidas fronteras de cada fase y una captura completa que comprueba que ningún recorte seleccionado procede de los traslados.
## Enrolamiento con una sola persona

Se sustituye la exigencia de recuperar por ID durante la captura. Para iniciar enrolamiento ArUco debe detectarse exactamente una persona. Durante preparación y captura se acepta esa única caja aunque cambie de forma o el marcador desaparezca al mostrar la espalda. Con cero o varias cajas se conserva el vídeo, se invalidan las muestras y se espera hasta volver a una sola detección. El operador mantiene solo al objetivo durante toda la grabación; si alguien sustituye al objetivo, este modo no puede demostrar identidad antes de construir la galería. Revisar todos los recortes al confirmar.

Esta regla solo afecta al enrolamiento. El seguimiento operativo conserva histograma, marcador para distancia, asociación y cortes establecidos. Mantiene10s por zona y3s por traslado. APK0.10.10 y mismo comando, actualizar NUC tras publicar.

Veinticuatro pruebas correctas. La captura completa de regresión pierde detecciones, recupera una sola persona sin marcador visible, descarta fotogramas con varias personas y finaliza una galería válida. Falta comprobar el caso con el giro real del participante.

## Intentos de enrolamiento en operación

Por petición del usuario, BancoVision configura limite_intentos=None. Se permiten nuevos intentos sin reiniciar el servidor, conservando el contador y los archivos por intento. Las clases admiten límite opcional para los bancos históricos de evaluación. APK0.10.10 compatible y mismo comando. Regresión observada con ocho capturas iniciadas y canceladas en la misma sesión. Dieciocho pruebas ejecutadas, diecisiete correctas y una omitida.
## PWM100% y parada cercana1,3m

Por petición del operador, el launcher acepta y utiliza por defecto limite1000. El supervisor, puente y validación L2 admiten hasta1000milésimas. La ESP debe anunciar max_duty1000. Si anuncia600, se rechaza habilitar con el límite solicitado y se informa que hay que actualizar la ESP o arrancar con --limite600. La compatibilidad de trama sigue siendo L2/v2. El sketch integrado_l2.ino tiene ahora LUMI_MAX_DUTY1000, manteniendo su configuración de compilación sin potencia por defecto. Para actuación con Arduino IDE, usar Arduino-ESP322.0.17, seleccionar la misma placa y opciones que funcionaron, y definir LUMI_ENABLE_POWER1 antes de compilar y cargar con la fuente de motores apagada. Los binarios antiguos de la entrega0.10.0 siguen limitados a600 y no sirven para habilitar1000.

En ArUco, la parada mínima cambia de1,2a1,3m. La curva toma la menor distancia entre instantánea y mediana: cero hasta1,3,40% a1,5 y100% desde1,8hasta2,2m. Por encima de2,2m conserva la parada de rango. Durante pérdida de identidad o medida inválida, se detiene antes aunque la persona esté más lejos. PWM100% no limita corriente. Las pruebas físicas permanecen con ruedas elevadas.

Dos tarjetas con ID0 funcionan mientras solo una sea visible en cada imagen. Si aparecen dos, se rechaza por ID duplicado. Mantener vertical la cámara con la calibración validada. Pasarla a horizontal cambia el espacio de imagen y requiere una calibración compatible.

Pruebas de Python:36correctas, incluyendo consignas1000 hasta puente simulado, parada a1,3 y rechazo del firmware600. Se intentó compilar con PlatformIO y Arduino-ESP322.0.17 instalados, pero el compilador de este PC falla al lanzar su componente C++ con CreateProcess: No such file or directory. No se entrega un binario100% verificado ni se afirma reflasheo físico. El código fuente queda preparado para Arduino IDE en el equipo de laboratorio. APK0.10.10 compatible.
