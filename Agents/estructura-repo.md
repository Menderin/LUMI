# Organización del repositorio

Actualizado el 18 de diciembre de 2026. El árbol y las funciones actuales están en el [README](../README.md). El [índice documental](../docs/README.md) orienta la lectura.

- Agents/ contiene instrucciones de mantenimiento, convenciones y una plantilla de registro. No contiene conversaciones ni tareas genéricas para ejecutar.
- docs/ contiene instalación, manual, arquitectura, decisiones, evaluación y protocolos. docs/trabajo/ conserva la evolución con fechas.
- software/percepcion/ contiene captura, modelos, enrolamiento, ArUco y experimentos. software/control/ decide consignas. software/comunicacion/ administra ROS y USB. software/panel_movil/android/ contiene la app Java.
- firmware/controlador/integrado_l2/ es la entrada vigente de motores. Los otros bancos son antecedentes y pruebas.
- hardware/ conserva componentes y conexiones. pruebas/ conserva pruebas de software e integración.
- herramientas/ contiene arranque, parada, red, carga y empaquetado. modelos/ documenta pesos, descargados localmente. datos/ es almacenamiento local excluido de Git salvo README y .gitkeep.

Conservar carpetas vacías que tengan referencias o sean destinos de datos. Retirar marcadores .gitkeep redundantes solo al revisar el directorio concreto. No reorganizar carpetas sin comprobar imports, scripts y enlaces. Evitar duplicar instrucciones operativas en numerosos documentos.

El proyecto actual ejecuta módulos Python desde la raíz, sin exigir colcon. Los entornos virtuales, compilaciones, claves, galerías y capturas no se distribuyen como código fuente. El APK se incorpora expresamente al ZIP mediante el empaquetador.
