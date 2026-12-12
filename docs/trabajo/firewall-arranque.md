# Reparación automática del acceso al NUC

2026-12-12. Petición: evitar repetir arreglos de firewall al iniciar LUMI. Implementado en código; instalación/prueba real en NUC pendiente. GitHub feat/pipeline-percepcion7595a49 y HU integración consultados. No se cambió el firewall del equipo desde herramientas.

## Comportamiento

Elegida la opción de aplicar permisos al arrancar, manteniendo el resto del firewall. El instalador es permanente; las reglas de ejecución se reconstruyen en cada arranque. No desactivar INPUT, UFW/nftables, SSH ni reglas de NetworkManager.

Permiso fijo: tráfico entrante por wlo1 desde10.42.0.0/24 a10.42.0.1, TCP8080 y UDP50000–50009. La cadena propia LUMI_010_IN recibe un salto en primera posición de INPUT; permite solo esos puertos y retorna para los demás paquetes. Se eliminan/recolocan exclusivamente las entradas exactas creadas por este reparador para evitar duplicados y corregir reglas situadas después de un DROP. No se vacía ninguna cadena ni se cambia la política global.

El fallo anterior incluía un permiso cuyo origen era10.42.0.1, la IP del NUC. El nuevo origen es la subred del móvil. Un permiso existente después de un DROP tampoco sirve: por eso se verifica posición, no solo existencia. [Semántica de inserción de iptables](https://man7.org/linux/man-pages/man8/iptables.8.html).

## Instalación única en el NUC

Copiar/sincronizar esta entrega y ejecutar:

```bash
cd /home/lumi/Desktop/Lumi
sudo bash herramientas/instalar_red_lumi.sh
```

El usuario beneficiario se obtiene de SUDO_USER. Si se ejecuta desde una sesión root, indicar explícitamente la cuenta normal:

```bash
sudo bash herramientas/instalar_red_lumi.sh lumi
```

Requiere los comandos sudo/visudo, iproute2 e iptables, presentes en las pruebas anteriores del NUC. Instala únicamente:

- /usr/local/sbin/lumi-red: copia protegida por root, modo0755, Python de sistema aislado con -I, sin argumentos ni parámetros libres.
- /etc/sudoers.d/lumi-red: modo0440, permite al usuario normal ejecutar solo ese reparador sin argumentos, sin contraseña. La sintaxis se comprueba con visudo antes de instalar.

No concede sudo sobre el Python del repo, shell general o iptables con argumentos libres. La copia privilegiada no importa módulos del repositorio ni usa PYTHONPATH del usuario. Las rutas/comandos/reglas son fijos. La restricción de argumentos usa la sintaxis documentada de [sudoers](https://www.sudo.ws/docs/man/1.9.14/sudoers.man.pdf). Las carpetas y archivo ejecutable deben estar protegidos por root, o el arranque se niega a ejecutarlo.

## Arranque habitual

Activar el mismo hotspot Lumi, con wlo1=10.42.0.1/24. Después, como usuario lumi:

```bash
source /opt/ros/jazzy/setup.bash
source .venv-practica/bin/activate
python herramientas/iniciar_robot.py --perfil simulacion
```

Cambiar a perfil seco/potencia según la guía de integración; preparar red no habilita movimiento. No ejecutar el programa con sudo. El launcher llama al reparador antes de crear procesos y registra su resultado. El proceso de visión recibe --sin-preparar-red porque su padre ya lo hizo.

La entrada directa también prepara la red automáticamente:

```bash
python -m software.percepcion.servidor_movil --camara 0 --host 0.0.0.0 --webrtc --ros-operativo
```

Esta entrada no arranca supervisor ni puente: sigue siendo necesario iniciarlos o utilizar el launcher. --preparar-red del launcher queda como alias de compatibilidad. --sin-preparar-red permite diagnóstico sin reparación y no ofrece garantía de acceso.

La entrada directa exige host0.0.0.0 y puerto8080 con reparación automática; para otro bind/puerto usar la omisión de diagnóstico y configurar su acceso expresamente.

En Windows se omite la modificación de red. En Linux, si falta instalación, autorización o dirección del hotspot, no continúa silenciosamente: muestra el problema antes de abrir el servicio. No intenta adivinar otras interfaces, abrir todas las redes o cambiar el AP.

## Comprobación después de instalar

Al iniciar debe aparecer: Firewall LUMI preparado: wlo1 TCP8080 y UDP50000-50009 desde10.42.0.0/24.

En NUC:

```bash
curl --max-time 3 http://127.0.0.1:8080/api/estado
sudo iptables -nvL INPUT --line-numbers
sudo iptables -nvL LUMI_010_IN --line-numbers
```

Desde navegador del móvil conectado al hotspot: http://10.42.0.1:8080/api/estado. Después probar vídeo en la app. JSON local correcto no demuestra acceso desde móvil. Las reglas TCP y UDP cumplen funciones distintas.

Tras reiniciar el NUC, volver a activar AP y arrancar programa: no debe necesitar otro comando de permisos. Repetir arranque no duplica reglas. Si se modifica el firewall/AP después de iniciado el programa, reiniciar LUMI vuelve a colocar su salto.

Esta reparación cubre la cadena INPUT de iptables/iptables-nft observada en el NUC. No demuestra que no existan bloqueos en otras cadenas nativas nftables con otro orden, filtros de red externos, IP incorrecta, aislamiento Wi-Fi o servidor caído. Si persiste el fallo, conservar los contadores y comprobar desde teléfono; no desactivar todos los filtros para ocultar la causa.

## Verificación local y cambios

Pruebas con modelo de iptables: permiso antes de DROP, conservación de SSH/política/reglas ajenas, reinicios/repeticiones sin duplicados, AP ausente sin cambios, rechazo de cadena ajena y error de bloqueo. Pruebas de arranque: sin Linux/omisión no ejecuta sudo, falta instalación da instrucción y reparador editable por usuario se rechaza. Se comprueba que solo se invoca el helper fijo sin argumentos. Instalador comprobado con bash -n; visudo y kernel Linux quedan por verificar durante la instalación real.

No requiere otro APK ni firmware: cambian arranque y preparación del NUC. Una actualización del reparador exige repetir el instalador para actualizar la copia root-owned. No hay systemd/daemon ni automatización que mantenga reglas cuando LUMI no arranca. La reversión debe retirar la autorización/helper y únicamente reglas/cadena propias; no se ejecuta automáticamente.


Resultado de regresión local:108 pruebas,107 correctas y1 omitida por pesos CNN;11 casos específicos de red. Instalador pasa bash -n. No se ejecutaron iptables, sudoers ni instalación del helper en un NUC real desde este equipo.
