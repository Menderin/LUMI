"""Cierra solo procesos LUMI de este repositorio y usuario; no mata por numero de puerto."""
from pathlib import Path
import signal
import socket
import sys

import psutil

ROOT = Path(__file__).resolve().parents[1]
MODULOS = {'software.control.supervisor_operativo',
           'software.comunicacion.puente_operativo',
           'software.percepcion.servidor_movil'}


def rol_lumi(cmd, cwd, root=ROOT):
    if not cmd or not cwd or Path(cwd).resolve() != root.resolve():
        return None
    if not Path(cmd[0]).name.lower().startswith('python'):
        return None
    if '-m' in cmd:
        i = cmd.index('-m')
        modulo = cmd[i+1] if len(cmd)>i+1 else ''
        if modulo == 'herramientas.iniciar_robot': return 'launcher'
        return 'hijo' if modulo in MODULOS else None
    if len(cmd)>1 and not cmd[1].startswith('-'):
        archivo = Path(cmd[1])
        if not archivo.is_absolute(): archivo = Path(cwd)/archivo
        if archivo.resolve() == (root/'herramientas/iniciar_robot.py').resolve():
            return 'launcher'
    return None


def avisar(procesos, signo):
    for proceso in procesos:
        try:
            proceso.send_signal(signo)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass


def main():
    if sys.platform != 'linux':
        raise SystemExit('Este comando de cierre esta destinado al NUC Linux.')
    propios = []
    usuario = psutil.Process().username()
    for p in psutil.process_iter(['pid','username','cmdline','cwd']):
        try:
            if p.info['username'] != usuario or p.pid == psutil.Process().pid: continue
            rol = rol_lumi(p.info['cmdline'],p.info['cwd'])
            if rol: propios.append((p,rol))
        except (psutil.NoSuchProcess, psutil.AccessDenied, OSError):
            continue
    if propios:
        print('Cerrando LUMI de este repo: ' + ', '.join(str(p.pid) for p,_ in propios),flush=True)
        leaders = [p for p,rol in propios if rol=='launcher']
        avisar(leaders,signal.SIGINT)
        psutil.wait_procs(leaders,timeout=3)
        vivos = [p for p,_ in propios if p.is_running()]
        avisar(vivos,signal.SIGINT)
        _,vivos = psutil.wait_procs(vivos,timeout=3)
        avisar(vivos,signal.SIGTERM)
        _,vivos = psutil.wait_procs(vivos,timeout=2)
        avisar(vivos,signal.SIGKILL)
        _,vivos = psutil.wait_procs(vivos,timeout=2)
        if vivos: raise SystemExit('No terminaron todos los procesos. Revisar sus PIDs.')
    else:
        print('No hay procesos LUMI reconocidos de este repositorio y usuario.')
    with socket.socket() as s:
        s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
        try: s.bind(('0.0.0.0',8080))
        except OSError:
            raise SystemExit('8080 sigue ocupado por otro proceso o usuario. Consultar sudo ss -ltnp; no se ha cerrado ese servicio.')
    print('LUMI detenido; puerto 8080 disponible. La parada fisica debe comprobarse en el robot.')


if __name__=='__main__':main()
