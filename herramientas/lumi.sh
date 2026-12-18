#!/usr/bin/env bash
# Ejecutar con bash herramientas/lumi.sh; no necesita chmod ni sudo.
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
accion="${1:-ayuda}"
if [ "$#" -gt 0 ]; then shift; fi
if [ "$accion" = ayuda ]; then
  echo 'LUMI: preparar | puertos | detener | flashear [opciones] | probar --puerto RUTA | iniciar [--perfil simulacion|seco|potencia]'
  exit 0
fi
case "$accion" in preparar|puertos|detener|flashear|probar|iniciar) ;; *) echo 'Accion desconocida'; exit 2 ;; esac
if [ ! -x .venv-practica/bin/python ]; then
  echo 'Falta .venv-practica. Crear con: python3.12 -m venv .venv-practica'; exit 1
fi
if [ "$accion" = iniciar ]; then
  if [ ! -r /opt/ros/jazzy/setup.bash ]; then echo 'Falta ROS 2 Jazzy'; exit 1; fi
  # Los scripts oficiales de ROS pueden consultar variables opcionales no definidas.
  set +u
  source /opt/ros/jazzy/setup.bash
  set -u
fi
set +u
source .venv-practica/bin/activate
set -u
case "$accion" in
  preparar)
    python -m pip install -r software/percepcion/requirements-robot.txt -r herramientas/requirements-carga.txt
    python -m pip check ;;
  puertos) exec python -m serial.tools.list_ports -v ;;
  detener) exec python herramientas/detener_robot.py ;;
  flashear) exec python herramientas/flashear_esp.py "$@" ;;
  probar) exec python herramientas/probar_l2.py "$@" ;;
  iniciar) exec python herramientas/iniciar_robot.py "$@" ;;
esac
