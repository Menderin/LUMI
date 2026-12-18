# Revisión de entrega del 18 de diciembre de 2026

Petición del usuario, revisar repositorio, README, dependencias, estructura y manual para empaquetado académico.

Se reescribieron README e instalación con la plataforma NUC actual. La instalación Raspberry se preservó como histórica. Se agregó manual con captura, enrolamiento multizona, ArUco, perfiles, firmware y diagnóstico, además de empaquetador con APK y manifiesto verificable. No se cambiaron algoritmos ni se movió hardware.

Se encontró que el launcher no descarga modelos, el hotspot requiere creación previa y la calibración está fuera de Git. La guía indica cada preparación. Se documenta también el bloqueo de validación de suelo presente en el código. La prueba elevada no se recomienda para el piso.

No se eliminaron directorios reservados referenciados en documentación. El único directorio totalmente vacío encontrado fuera del entorno virtual estaba dentro de un build `.pio`, que se excluye de la entrega. Los .gitkeep reservan rutas de datos documentadas.

La lista de versiones informada por el NUC se guarda como evidencia, sin convertirla en un lock falsamente verificado. Se añadió Pillow explícitamente a las dependencias opcionales de impresión. Las pruebas y comprobaciones finales se informan en la respuesta de entrega. Instalación limpia Ubuntu, descarga de paquetes, compilación física ESP y nueva prueba NUC/móvil quedan fuera de las comprobaciones ejecutables en este PC.

## Revisión de Agents y cierre desde main
Se revisaron las diez guías de Agents. No se encontraron peticiones genéricas del tipo haz todo tú. Se corrigieron contexto, estructura, desarrollo, pruebas e instrucciones de hardware e IA desactualizadas. AGENTS.md quedó como índice breve. Se agregó docs/README.md y un resumen actual en arquitectura conservando las propuestas fechadas. El empaquetador incorpora --exigir-main y --exigir-limpio, y registra la rama. El clon inspeccionado permanecía en arUco-marker; el usuario realizará la integración final. El ZIP preliminar anterior debe regenerarse desde main.

