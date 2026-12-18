# LUMI · Robot seguidor de personas

Entrega académica, diciembre de 2026. LUMI permite ver la cámara desde Android, seleccionar y enrolar una persona, conducir manualmente y seguir al usuario mediante reconocimiento de ropa y distancia ArUco. El equipo informó una demostración y aceptación del MVP el 17 de diciembre. Las comprobaciones automatizadas y los ensayos físicos tienen alcances diferentes.

## Comenzar

La entrega final se genera desde `main` después de integrar la rama `arUco-marker`. El [índice documental](docs/README.md) reúne las guías vigentes.

1. Seguir [instalación en el NUC](docs/instalacion.md).
2. Continuar con el [manual de usuario](docs/manual-usuario.md), que explica app, enrolamiento, calibración, movimiento y diagnóstico.
3. Para la entrega comprimida, consultar [empaquetado y contenido](docs/entrega-proyecto.md).

La plataforma actual es **NUC i3-1115G4, Ubuntu 24.04, Python 3.12 y ROS 2 Jazzy**, con cámara Logitech C925e, ESP32-S3 y dos drivers IBT-2/BTS7960. Android 0.10.13 ofrece vídeo WebRTC y acciones HTTP. La Raspberry y el L298N pertenecen a etapas anteriores.

## Arquitectura actual

```text
Android ── HTTP / WebRTC ── NUC
                           ├─ visión/gateway · OpenVINO + HSV + ArUco
                           ├─ supervisor ROS · decide las consignas
                           └─ puente USB L2 ── ESP32-S3 ── dos drivers ── cuatro motores
```

El detector es `person-detection-0202` en OpenVINO, CPU, dos hilos y 10 FPS. La identidad usa histograma HSV, con perfil `ropa` que excluye marcadores y representa ropa negra, gris y blanca. ArUco mide distancia a una tarjeta de tamaño conocido con cámara calibrada. PCA, CNN Re-ID y CC-PPCA se conservan como experimentos del informe. Las métricas del piloto original corresponden al histograma clásico.

La ESP ejecuta C++ Arduino con protocolo USB L2 a 115200. ROS se ejecuta en el NUC. El supervisor es la autoridad de movimiento. Los temas principales son `/percepcion/objetivo`, `/percepcion/estado`, `/control/estado`, `/base/consigna` y `/base/estado`.

## Arranque rápido, después de instalar

Desde la raíz del proyecto, con hotspot y cámara preparados, la simulación de base funciona sin ESP, pero utiliza una cámara real.

```bash
bash herramientas/lumi.sh iniciar --perfil simulacion --camara 0 --giro-camara 90 --perfil-histograma ropa
```

Abrir la app conectada al Wi-Fi del NUC y usar `http://10.42.0.1:8080`. El launcher prepara el acceso de red previamente instalado. No crea el hotspot. Para cerrar, usar Ctrl+C o `bash herramientas/lumi.sh detener`.

El [manual](docs/manual-usuario.md) contiene los comandos completos para USB seco y ensayo de motores con ArUco. El arranque siempre queda detenido. En el código entregado, el seguimiento de potencia conserva un bloqueo de validación de distancia para suelo. `--ensayo-elevado` corresponde exclusivamente a ruedas en el aire.

## Carpetas

| Carpeta | Contenido |
| --- | --- |
| `software/percepcion/` | Cámara, detector, histogramas, enrolamiento, ArUco y experimentos |
| `software/control/` | Supervisor, estados y consignas por lado |
| `software/comunicacion/` | ROS, puente serie y protocolo L2 |
| `software/panel_movil/android/` | App nativa Java y compilación |
| `firmware/controlador/integrado_l2/` | Firmware vigente de la ESP32-S3 |
| `hardware/` | Componentes, conexiones y montaje |
| `herramientas/` | Arranque, parada, carga, red y empaquetado |
| `modelos/` | Documentación de modelos y pesos descargados localmente |
| `pruebas/` | Pruebas automatizadas y procedimientos |
| `datos/` | Capturas, galerías, calibración y registros locales excluidos de Git |
| `docs/` | Manuales, arquitectura, decisiones y evidencia histórica |
| `Agents/`, `AGENTS.md` | Contexto e instrucciones para agentes |

Conservar los documentos históricos para interpretar la evolución. Para operar, comenzar por este README y los dos manuales actuales. El ZIP de entrega incorpora el APK bajo `distribucion/` cuando se suministra al empaquetador.

## Evaluación y límites

El piloto clásico obtuvo 30/39 aciertos con objetivo visible y 30/31 con caja asociada, con una falsa aceptación entre 16 fotogramas sin objetivo. No incluía distractores anotados y no demuestra una tasa general de reconocimiento. Ver [evaluación](docs/evaluacion-ia.md) y [registros](docs/trabajo/).

El sistema depende del encuadre, iluminación, ropa y visibilidad del marcador. No incorpora evasión de obstáculos. PWM es una consigna eléctrica, no una velocidad medida ni un límite de corriente. El retroceso cercano es una opción experimental, documentada en el manual.
