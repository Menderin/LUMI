"""Comprobacion de arranque. No ejecuta codigo del repo con sudo."""
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

HELPER=Path('/usr/local/sbin/lumi-red')


def preparar_red(aplicar=True):
    if sys.platform!='linux':return {'estado':'no_linux'}
    if not aplicar:
        print('Aviso: reparacion de firewall omitida expresamente.')
        return {'estado':'omitido'}
    try:
        s=HELPER.lstat(); parent=HELPER.parent.stat()
    except FileNotFoundError:
        raise RuntimeError('Instalar acceso automatico UNA VEZ: sudo bash herramientas/instalar_red_lumi.sh') from None
    if not stat.S_ISREG(s.st_mode) or s.st_uid!=0 or s.st_mode & 0o022 or parent.st_uid!=0 or parent.st_mode & 0o022:
        raise RuntimeError('Reparador no protegido por root; reinstalar instalar_red_lumi.sh')
    cmd=[HELPER.as_posix()] if os.geteuid()==0 else ['sudo','-n','--',HELPER.as_posix()]
    try:
        r=subprocess.run(cmd,capture_output=True,text=True,timeout=30)
    except (OSError,subprocess.TimeoutExpired) as error:
        raise RuntimeError('No se pudo preparar red: '+str(error)) from error
    if r.returncode:
        raise RuntimeError('No se preparó el acceso del movil: '+(r.stderr.strip() or 'reinstalar permisos de red'))
    try:d=json.loads(r.stdout)
    except ValueError:raise RuntimeError('Respuesta inesperada del reparador de red') from None
    if not isinstance(d,dict) or d.get('preparado') is not True:raise RuntimeError('No se confirmó el permiso del hotspot')
    print('Firewall LUMI preparado: wlo1 TCP8080 y UDP50000-50009 desde 10.42.0.0/24.',flush=True)
    return d
