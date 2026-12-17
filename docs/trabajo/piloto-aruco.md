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
