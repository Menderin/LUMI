# Firmware integrado Arduino L2

Ver [guía de arranque y contrato](../../../docs/trabajo/integracion-010.md).

Pines: izquierdo17/16/15/7 y derecho9/18/11/12 (RPWM/LPWM/R_EN/L_EN).

Arduino IDE: abrir integrado_l2.ino. Por defecto LUMI_ENABLE_POWER=0. No confundir una compilación seca con prueba de motores. Para potencia definir explícitamente1, cargar con fuente de motores apagada y efectuar primero pruebas elevadas autorizadas. Versión compilada aquí Arduino-ESP32 2.0.17 con USB CDC nativo; APIs3/4 presentes pero no compiladas en este turno.

PlatformIO: `pio run -e seco` o `pio run -e potencia` desde esta carpeta. Core Espressif6.12.0 fijado; flash16MB. Binarios de fábrica separados en la entrega; no se cargan automáticamente.

No usar monitor serie para WASD: este firmware solo recibe tramas L2. Para ensayo sin potencia usar herramientas/probar_l2.py, que comprueba dry_run antes de enviar consignas.

No hay firmware de control ROS antiguo ni AP Wi-Fi en esta entrada. BOOT0 es parada de software; se requiere corte de potencia físico accesible. El CRC verifica integridad, no autenticación criptográfica del puerto.
