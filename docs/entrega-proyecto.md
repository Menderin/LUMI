# Proyecto comprimido de entrega

El ZIP contiene una carpeta LUMI con código Python, firmware Arduino L2, fuentes Android, APK 0.10.13, instrucciones, pruebas y documentación. El empaquetador usa los archivos versionados del clon con su contenido actual y agrega los documentos de entrega. No requiere que se haga commit para incluir modificaciones a archivos ya versionados. Los otros archivos nuevos deben añadirse a Git o a la lista explícita del empaquetador antes de regenerar.

Desde un clon Git, con el APK elegido disponible, generar en Windows o Linux lo siguiente.

```bash
python herramientas/empaquetar_entrega.py --exigir-main --exigir-limpio --apk /ruta/LUMI-0.10.13.apk --salida /ruta/LUMI-proyecto-final.zip
```

El script no sobrescribe entregas existentes. Genera un SHA256 junto al ZIP y un manifiesto interno con hashes individuales, commit de base y estado local. Permite identificar cambios locales respecto a ese commit. El ZIP extraído funciona sin Git para operar; regenerar por este script requiere el clon.

Se excluyen entornos virtuales, cachés, compilaciones, claves de firma y capturas personales. Los pesos se obtienen con el comando del manual de instalación. La calibración se crea en el montaje de destino. El APK incorpora bibliotecas nativas y sus licencias están en `software/panel_movil/android/licenses/`. Los modelos externos conservan las condiciones de su distribuidor.

La entrega requiere Internet durante la preparación de Ubuntu, Python y los pesos. No se presenta como instalación offline completa. El usuario del laboratorio puede respaldar separadamente sus pesos y calibración para su propio NUC. Los registros, galerías y vídeos con personas no se incorporan automáticamente.

Para la plataforma académica entregar además el informe final PDF y la presentación PDF corregidos. Esos documentos son entregables separados y no se sustituyen por la documentación del ZIP.

## Integración y generación desde main

Guardar todos los documentos y herramientas nuevos en el commit de arUco-marker, revisar e integrar en main y actualizar el clon de entrega. Confirmar `git branch --show-current` y `git status -sb`. El comando de arriba comprueba main y ausencia de cambios locales antes de generar. Conservar el APK anterior como entrada externa. Si el ZIP se genera dentro del clon, elegir una carpeta ignorada como dist/ para que no aparezca como cambio pendiente en ejecuciones posteriores.

El ZIP preliminar del 18 de diciembre se generó desde arUco-marker con cambios documentales locales. Regenerar después del merge para obtener el manifiesto y el código exactos de main. No cambiar a mano el commit del manifiesto.
