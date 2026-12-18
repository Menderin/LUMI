# Verificación y evidencia

Para documentación, comprobar enlaces locales, consistencia de estados, fuentes, unidades y git diff --check. Para código, ejecutar pruebas pertinentes al comportamiento cambiado; no agregar pruebas que solo repliquen la implementación.

## Niveles

| Nivel | Ubicación | Evidencia |
| --- | --- | --- |
| Lógica de IA y control | pruebas/software/ | Casos deterministas, entradas inválidas y resultados observables |
| Comunicación | pruebas/integracion/ | Tramas, caducidad, desconexión y recuperación |
| Experimento de identificación | herramientas/ y docs/validacion/ | Protocolo, configuración y métricas por secuencia |
| Robot físico | pruebas/integracion/ y docs/validacion/ | Condiciones, operador, referencia de distancia, fallos y paradas |

Leer docs/validacion/protocolo-preliminar.md antes de evaluar aceptación. No inventar framework, cobertura ni resultados. Hay app, pruebas unittest y una demostración del MVP comunicada por el equipo. Especificar qué versión, escenario y tipo de prueba respaldan cada afirmación. Informar qué no pudo probarse y por qué.

Una casilla terminada necesita evidencia observada. Validación por stakeholder, prueba técnica y estado de Trello son cosas distintas. Si una regla cambia, reabrir únicamente los resultados afectados.

## Comprobación de entrega

Ejecutar git diff --check y verificar enlaces de las guías modificadas. El empaquetador genera hashes y comprueba el ZIP. Para la entrega desde main usar las opciones --exigir-main y --exigir-limpio. Una prueba de instalación limpia debe ejecutarse en Ubuntu con ROS y se registra por separado.
