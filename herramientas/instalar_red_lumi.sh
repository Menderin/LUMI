#!/bin/bash
# Instalacion unica; no ejecuta el servidor ni habilita motores.
set -euo pipefail
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
umask 022
if [[ ${EUID} -ne 0 ]]; then
  echo 'Ejecutar: sudo bash herramientas/instalar_red_lumi.sh' >&2
  exit 1
fi
if [[ $# -gt 1 ]]; then echo 'Uso: instalar_red_lumi.sh [usuario]' >&2; exit 1; fi
usuario=${1:-${SUDO_USER:-}}
if [[ ! "$usuario" =~ ^[a-z_][a-z0-9_-]*\$?$ ]] || ! id "$usuario" >/dev/null 2>&1 || [[ $(id -u "$usuario") -eq 0 ]]; then
  echo 'Indicar usuario normal del robot, por ejemplo: sudo bash herramientas/instalar_red_lumi.sh lumi' >&2
  exit 1
fi
origen=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
[[ -f "$origen/lumi_firewall.py" ]] || { echo 'Falta lumi_firewall.py junto al instalador' >&2; exit 1; }
command -v visudo >/dev/null || { echo 'Falta visudo del paquete sudo' >&2; exit 1; }
command -v iptables >/dev/null || { echo 'Falta iptables; instalarlo con el administrador' >&2; exit 1; }
if [[ ! -d /usr/local/sbin ]]; then install -d -o root -g root -m 0755 /usr/local/sbin; fi
if [[ $(stat -c %u /usr/local/sbin) -ne 0 ]] || [[ $(stat -c %a /usr/local/sbin) != 755 ]]; then
  echo '/usr/local/sbin debe pertenecer a root y tener modo755' >&2; exit 1
fi
[[ ! -L /usr/local/sbin/lumi-red && ! -L /etc/sudoers.d/lumi-red ]] || { echo 'Destino inesperado: enlace simbolico' >&2; exit 1; }
temporal=$(mktemp)
trap 'rm -f -- "$temporal"' EXIT
printf '# LUMI: solo reparador fijo, sin argumentos.\n%s ALL=(root) NOPASSWD: /usr/local/sbin/lumi-red ""\n' "$usuario" > "$temporal"
visudo -cf "$temporal"
install -o root -g root -m 0755 "$origen/lumi_firewall.py" /usr/local/sbin/lumi-red
install -o root -g root -m 0440 "$temporal" /etc/sudoers.d/lumi-red
echo "Instalado para $usuario. LUMI reparara su acceso al arrancar, sin ejecutar Python como root."
echo 'Activa el hotspot Lumi antes de iniciar el programa.'
