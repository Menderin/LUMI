# Guía de entrada para agentes de LUMI

## Integración vigente — 2026-12-12

Leer el [plan operativo app–ROS–ESP](docs/trabajo/integracion-operativa-app-ros-esp.md) antes de adaptar movimiento. Cableado confirmado por usuario: izquierdo RPWM17/LPWM16/R_EN15/L_EN7; derecho RPWM9/**LPWM18**/R_EN11/L_EN12. GPIO10 derecho queda histórico. Plan: Python/rclpy en NUC, Java Android, C++ Arduino en ESP y USB con versión de contrato explícita. Implementado en código local; ver guía0.10.0 al final. Validación física pendiente.

## Prioridad vigente — 2026-12-09

Leer primero el [plan de integración ROS con histograma](docs/trabajo/integracion-ros-histograma.md). El equipo adopta histograma HSV para integración y conserva PCA/CNN como experimentos históricos. NUC + ESP32-S3 + dos drivers azules; L298N retirado. Pines nuevos son propuesta pendiente de comprobación. Validar pérdida/recuperación sin movimiento y mantener rearme físico explícito; no trasladar recuperación automática simulada a motores.

Leer [estructura del repositorio](Agents/estructura-repo.md) antes de añadir archivos.
Este archivo es un índice: cargar las guías relevantes según el trabajo, sin duplicarlas aquí.

| Trabajo | Lectura requerida |
| --- | --- |
| Comenzar o retomar | [Contexto](Agents/contexto.md), [flujo ODD](Agents/ODD.md) y [fuentes](docs/fuentes-y-pendientes.md) |
| Requisitos y prioridades | [Gestión y alcance](Agents/gestion-y-alcance.md), [alcance](docs/alcance.md) |
| Operación por consola, cámara y vídeo ROS en Pi 3B | [Plan de vídeo](docs/video-ros-pi3.md), [instalación](docs/instalacion.md) y [decisiones vigentes](docs/decisiones.md) |
| Código e interfaces | [Desarrollo](Agents/desarrollo.md), [arquitectura](docs/arquitectura.md), [decisiones](docs/decisiones.md) |
| Datos y enrolamiento | Ver la sección específica de datos y enrolamiento de este archivo |
| Plan de percepción acordado | [Dataset, experimentos y estados del robot](docs/plan-percepcion.md) |
| IA y experimentos | [Investigación de IA](Agents/investigacion-ia.md), [evaluación de IA](docs/evaluacion-ia.md) |
| Banco Wi-Fi de motores y diagnóstico de la app | [Conexión y límites](hardware/conexiones/banco-wifi-motores.md), [evidencia y fallos](docs/trabajo/banco-wifi-motores.md), [contrato vigente V3](docs/trabajo/banco-protocolo-v3.md), [diagnóstico de joystick/enlace](docs/trabajo/diagnostico-joystick-enlace.md), [tolerancia de ACK](docs/trabajo/tolerancia-ack-udp.md), [recuperación de datos vigente](docs/trabajo/recuperacion-canal-datos.md) |
| Motores, sensores y firmware | [Hardware y seguridad](Agents/hardware-y-seguridad.md), [componentes](hardware/componentes.md) |
| Ramas, commits y colaboración | [Guía de Git y ramas](Agents/git-y-ramas.md), propuesta para revisión del equipo |
| Verificar o entregar | [Pruebas](Agents/pruebas.md), [protocolo preliminar](docs/validacion/protocolo-preliminar.md) |

Las guías son específicas de este repositorio. No instalar herramientas, configurar otros repositorios ni activar delegación por el mero hecho de leerlas. El pedido del usuario y los acuerdos de alcance gobiernan el trabajo.

## Datos, construcción del dataset y enrolamiento

Antes de construir o modificar este flujo, leer [el protocolo de construcción](docs/construccion-dataset.md), [las instrucciones de investigación de IA](Agents/investigacion-ia.md) y [la organización de datos locales](datos/README.md).

| Trabajo o contenido | Ubicación y referencia |
| --- | --- |
| Captura, extracción, anotación y particiones | Código en [software/percepcion/dataset/](software/percepcion/dataset/README.md) |
| Registro del usuario durante la operación | Código en [software/percepcion/enrolamiento/](software/percepcion/enrolamiento/README.md) |
| Secuencias fuente y metadatos de adquisición | datos/originales/ |
| Frames, recortes y anotaciones derivados | datos/procesados/ |
| Manifiestos de ajuste, calibración y evaluación | datos/particiones/ |
| Galerías y representaciones por sesión | datos/enrolamientos/ |
| Protocolos, resultados agregados y limitaciones | docs/validacion/; seguir [evaluación de IA](docs/evaluacion-ia.md) |

### Reglas para futuros agentes

- Comprobar primero qué herramientas y datos existen; las carpetas reservadas no demuestran que haya un dataset disponible. Para trabajo sustancial, seguir [ODD](Agents/ODD.md).
- Preparar un piloto con la cámara a la altura e inclinación previstas; registrar su geometría y repetir la validación cuando esté montada en el robot. No asumir que los datos externos reproducen esa perspectiva.
- Separar construcción del dataset, entrenamiento, calibración, enrolamiento y evaluación. Mantener secuencias independientes y evitar frames vecinos o derivados del mismo original en particiones distintas.
- Conservar originales y trazabilidad de cada recorte, etiqueta y transformación mediante manifiestos locales. Usar identificadores pseudónimos; no convertir predicciones del modelo en etiquetas verificadas sin revisión.
- Versionar código, guías y resultados agregados. Mantener capturas, metadatos personales, galerías y embeddings dentro de las rutas locales excluidas de Git; comprobar .gitignore antes de añadir archivos. No subir esos datos al repositorio.
- Documentar configuración, particiones, comprobaciones y limitaciones. No afirmar capturas, entrenamiento ni métricas que no se hayan ejecutado.
- La documentación no autoriza activar cámaras, capturar personas ni mover hardware; ejecutar esas acciones cuando estén incluidas en el pedido autorizado.

## Piloto de enrolamiento comparable

Antes de cambiar captura, identificacion o zonas, leer [enrolamiento comparable](docs/trabajo/enrolamiento-comparable.md). Usa OpenVINO CPU a 10 FPS, revision humana, acciones comunes de sesion y ordenes simuladas. La comparacion formal usa anotaciones humanas, detecciones compartidas, calibracion separada y evaluacion congelada.

Para la bateria integrada de tres metodos leer [asistente guiado](docs/trabajo/bateria-guiada.md). Los informes sin distractores son exploratorios y no seleccionan ganador de identidad.

Para el cuarto experimento probabilistico leer [CC-PPCA corporal](docs/trabajo/cc-ppca.md). La clase negativa procede de otra galeria aprobada e independiente de calibracion/evaluacion. No fabricar resultados cuando falten clases ni usar la evaluacion para ajustar el modelo.

Para comparar CNN con los mismos recortes leer [CNN Re-ID](docs/trabajo/cnn-reid.md). Encoder preentrenado congelado, pesos oficiales verificados, galeria fija y calibracion separada. La comparacion offline y la opcion explicita --metodo cnn_reid en vivo no habilitan actuacion; histograma sigue siendo el predeterminado.

## Banco de vision movil en NUC (2026-11-23)

La app 0.8.0 selecciona una persona sobre video y controla enrolamiento en el NUC, que administra su Wi-Fi. Movimiento restringido tanto en app como en este servidor, sin conexion ESP/ROS de actuacion. Leer [contrato, arranque y verificacion](docs/trabajo/enrolamiento-movil-nuc.md). La nueva entrada es python -m software.percepcion.servidor_movil, distinta del servidor de simulacion anterior.

## Experimento E1: agregacion de galeria

Ver [minimo frente a mediana de tres distancias](docs/trabajo/experimento-agregacion-galeria.md). Se activa con --comparar-galeria; conserva datos y referencias. Histograma/CNN reciben umbrales separados y el movimiento permanece restringido.

## Video movil 0.8.1

[Mejora de fluidez y mediciones](docs/trabajo/fluidez-video-movil.md): un GET por imagen, periodo100ms, HTTP persistente, entrega de ultimo cuadro y FPS reales dibujados. Actualizar app y reiniciar servidor actualizado para obtener mejora completa. Movimiento sigue restringido.


## Video WebRTC nativo0.9.0

[Transporte, arranque y prueba A/B](docs/trabajo/webrtc-movil-nuc.md): servidor de vision con --webrtc, app nativa VP8 y HTTP para estado/enrolamiento; UDP50000-50009 del hotspot. Comparacion explicita conJPEG. Camara unica y movimiento restringido. Validacion fisica NUC/telefono pendiente.


## D0 y E1 sin nueva captura

[Ejecutor reutilizable y diagnostico](docs/trabajo/experimentos-reutilizables.md): python -m software.percepcion.bateria_reutilizable RUTA acepta sesion guiada etiquetada o cache anterior. Sin camara/GUI, calibra variantes por separado, conserva originales y genera informes en datos/procesados. Para el piloto sin distractores usar --permitir-sin-distractores; no declara ganador.


## Visión ROS en simulación

Leer [arranque y contrato](docs/trabajo/vision-ros-simulacion.md). La opción --ros-simulacion del servidor móvil publica observaciones y exige reanudación manual. El supervisor solo publica /simulacion/*; nunca remapear a /base/cmd_vel para probar. Distancia métrica pendiente.


## Implementación 0.10.0

Leer [arranque, perfiles y evidencia](docs/trabajo/integracion-010.md). El launcher herramientas/iniciar_robot.py conecta visión/gateway, supervisor operativo y puente L2. Arranque por defecto simulado; firmware Arduino seco y potencia separados. APK0.10 incluye mando, calibración y seguimiento; validar en NUC/teléfono/robot. No remapear temas de simulación ni usar L1 para órdenes de600milésimas.


## Acceso al hotspot en cada arranque

[Instalación única y reparación automática](docs/trabajo/firewall-arranque.md). Launcher y servidor de visión preparan red por defecto en Linux. Reparador root-owned fijo, solo TCP8080/UDP50000–50009 desde hotspot. No desactivar firewall ni ampliar sudo a Python/iptables arbitrarios. --sin-preparar-red solo para diagnóstico explícito.


## Carga por script y arranque de laboratorio

Leer [carga y arranque](docs/trabajo/carga-y-arranque.md). `bash herramientas/lumi.sh` centraliza preparar, puertos, flashear, probar e iniciar. La carga es explicita y separada del arranque; firmware seco por defecto, imagen combinada0x0 verificada y flash minima16MB. Artefactos binarios se distribuyen fuera de Git. No afirmar carga fisica ni validacion del robot por compilar los scripts.


## Cierre del launcher y fallo de camara

Leer [cierre y camara](docs/trabajo/cierre-y-camara.md). El fallo de vision debe cerrar HTTP y toda la cadena. `bash herramientas/lumi.sh detener` cierra solo procesos de este usuario y clon; no matar por puerto ni detener servicios ajenos. No se incorpora reconexion en caliente de camara ni rearme automatico.


## Rearme y mando 0.10.1

Leer [rearme persistente](docs/trabajo/rearme-persistente-0101.md). Habilitar es pulsacion unica; conservar cero al soltar y habilitacion normal. Confirmacion ROS requiere ID de rearme actual; no usar armed aislado como ACK. App0.10.1 muestra motivo_desarme original. Mantener watchdogs y STOP global en manual/IA. Firmware L2 no cambia; actualizar app y NUC conjuntamente.


## Ensayo de seguimiento elevado — 2026-12-15

Leer [ensayo con ruedas elevadas](docs/trabajo/ensayo-seguimiento-elevado.md). Usuario confirma movimiento manual correcto y autoriza ensayo IA con ruedas en el aire. `--ensayo-elevado` solo con perfil potencia permite ensayar tras calibrar a1,5m, sin falsificar validacion en suelo. Mantener identidad, distancia valida, ACK y watchdogs. Corregir giro solo mientras el objetivo siga visible; ausencia/ambiguedad detienen y requieren Reanudar. No agregar busqueda con rotaciones. App0.10.1 y firmware existentes se conservan.

## Calibracion en enrolamiento — 2026-12-15

Leer [calibracion y seguimiento 0.10.2](docs/trabajo/calibracion-enrolamiento.md). Usuario quieto a1,5m durante preparacion3s; mediana de20 cajas completas vinculada solo al aprobar galeria. Giro12s separado. Recalibrar es alternativa. Mantener nodo supervisor ROS y confirmacion de reposo; no exigir ACK duplicado si reposo vigente ya confirmado. App0.10.2 muestra bloqueos IA sin abrir mando. Ensayo fisico autorizado solo con ruedas elevadas; no equivale a validacion en suelo.

## Investigación ArUco — 2026-12-17

Leer [investigación y propuesta](docs/trabajo/investigacion-aruco.md). Rama arUco-marker. Estado de investigación. Propuesta híbrida de identidad HSV y distancia mediante marcador con cámara calibrada. El documento define experimentos, montaje y contratos por revisar antes de implementar.

## Piloto ArUco — 2026-12-17

Leer [impresión, calibración y medición](docs/trabajo/piloto-aruco.md). Entrada python -m software.percepcion.aruco. Proveedor experimental con diagnóstico geométrico y asociación HSV. Datos locales en datos/aruco. La integración de actuación queda pendiente de validar geometría y referencia lente–base.
