"""Arranque de los tres procesos. Por defecto simula la base, sin USB."""
import argparse
import importlib.util
import json
import os
import signal
import socket
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.request import Request,urlopen

ROOT=Path(__file__).resolve().parents[1]


def preparar_red(aplicar=False):
    if sys.platform!='linux': return
    r=subprocess.run(['ip','-4','addr','show','wlo1'],capture_output=True,text=True)
    if '10.42.0.1/24' not in r.stdout:
        print('Aviso: hotspot wlo1/10.42.0.1 no confirmado. No se modifica NetworkManager.')
        return
    for protocolo,puerto in [('tcp','8080'),('udp','50000:50009')]:
        regla=['-i','wlo1','-s','10.42.0.0/24','-d','10.42.0.1','-p',protocolo,'--dport',puerto,'-j','ACCEPT']
        if aplicar:
            prefijo=[] if os.geteuid()==0 else ['sudo']
            existe=subprocess.run(prefijo+['iptables','-C','INPUT']+regla,capture_output=True).returncode==0
            if not existe:subprocess.run(prefijo+['iptables','-I','INPUT','1']+regla,check=True)
        else:
            print('Comprobar permiso del hotspot:', 'sudo iptables -C INPUT '+' '.join(regla))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--perfil',choices=('simulacion','seco','potencia'),default='simulacion')
    p.add_argument('--puerto',help='Puerto ESP, preferir /dev/serial/by-id/...')
    p.add_argument('--camara',type=int,default=0)
    p.add_argument('--limite',type=int,default=600)
    p.add_argument('--parametros')
    p.add_argument('--sin-webrtc',action='store_true')
    p.add_argument('--preparar-red',action='store_true',help='Agregar solo permisos del hotspot si faltan')
    args=p.parse_args()
    if not 1<=args.limite<=600:p.error('Limite de duty 1..600')
    requeridos=['rclpy','cv2','openvino','yaml']+([] if args.sin_webrtc else ['aiortc'])
    faltan=[x for x in requeridos if importlib.util.find_spec(x) is None]
    if faltan:p.error('Faltan '+', '.join(faltan)+'. Cargar Jazzy y entorno virtual.')
    if args.perfil!='simulacion':
        if not args.puerto:
            puertos=list(Path('/dev/serial/by-id').glob('*'))
            if len(puertos)!=1:p.error('Indicar --puerto; no hay un unico /dev/serial/by-id')
            args.puerto=str(puertos[0])
        if not Path(args.puerto).exists():p.error('No existe el puerto ESP')
        if importlib.util.find_spec('serial') is None:p.error('Falta pyserial')
    with socket.socket() as s:
        try:s.bind(('0.0.0.0',8080))
        except OSError:p.error('8080 ocupado: cerrar servidor anterior antes de arrancar')
    preparar_red(args.preparar_red)
    ruta=ROOT/'datos/procesados'/datetime.now().strftime('robot-%Y%m%d-%H%M%S-%f')
    ruta.mkdir(parents=True)
    config=vars(args).copy()
    config['python']=sys.version
    config['commit']=subprocess.run(['git','rev-parse','HEAD'],cwd=ROOT,capture_output=True,text=True).stdout.strip()
    (ruta/'ejecucion.json').write_text(json.dumps(config,indent=2),encoding='utf-8')
    comandos=[['software.control.supervisor_operativo','--perfil',args.perfil,'--limite',str(args.limite)],
              ['software.comunicacion.puente_operativo','--perfil',args.perfil],
              ['software.percepcion.servidor_movil','--ros-operativo','--host','0.0.0.0','--camara',str(args.camara)]]
    if args.puerto:comandos[1]+=['--puerto',args.puerto]
    if not args.sin_webrtc:comandos[2].append('--webrtc')
    if args.parametros:comandos[2]+=['--parametros',args.parametros]
    procesos=[];logs=[]
    try:
        for cmd,nombre in zip(comandos,('supervisor','usb','vision')):
            log=(ruta/f'{nombre}.log').open('w',encoding='utf-8');logs.append(log)
            procesos.append(subprocess.Popen([sys.executable,'-u','-m']+cmd,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT))
        print(f'Perfil {args.perfil}. Arranque detenido. Registros: {ruta}',flush=True)
        print('App: http://10.42.0.1:8080. Ctrl+C detiene toda la cadena.',flush=True)
        while True:
            for proceso in procesos:
                if proceso.poll() is not None:raise RuntimeError('Un proceso termino; revisar registros')
            time.sleep(.2)
    except KeyboardInterrupt:pass
    finally:
        try:
            req=Request('http://127.0.0.1:8080/api/control/parar',data=b'{}',headers={'Content-Type':'application/json'})
            with urlopen(req,timeout=.7) as res:res.read()
        except Exception:pass
        for proceso in reversed(procesos):
            if proceso.poll() is None:
                proceso.send_signal(signal.SIGINT) if os.name!='nt' else proceso.terminate()
        for proceso in procesos:
            try:proceso.wait(timeout=3)
            except subprocess.TimeoutExpired:proceso.kill();proceso.wait()
        for log in logs:log.close()


if __name__=='__main__':main()
