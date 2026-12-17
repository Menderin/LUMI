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


if __package__:
    from .red_robot import preparar_red
else:
    from red_robot import preparar_red



def comprobar_puerto(puerto=8080):
    # HTTPServer reutiliza direcciones; la comprobacion debe tolerar tambien TIME_WAIT.
    with socket.socket() as s:
        if os.name == 'nt':
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(('0.0.0.0', puerto))


def cerrar_procesos(procesos):
    def avisar(proceso, signo):
        if proceso.poll() is not None:
            return
        try:
            if os.name != 'nt' and os.getpgid(proceso.pid) == proceso.pid:
                os.killpg(proceso.pid, signo)
            else:
                proceso.send_signal(signo)
        except ProcessLookupError:
            pass
    def esperar(segundos):
        fin = time.monotonic() + segundos
        for proceso in procesos:
            try:
                proceso.wait(timeout=max(0, fin-time.monotonic()))
            except subprocess.TimeoutExpired:
                pass
    for proceso in reversed(procesos):
        if os.name == 'nt':
            if proceso.poll() is None: proceso.terminate()
        else:
            avisar(proceso, signal.SIGINT)
    esperar(3)
    for proceso in procesos:
        avisar(proceso, signal.SIGTERM)
    esperar(2)
    for proceso in procesos:
        if proceso.poll() is None:
            if os.name == 'nt': proceso.kill()
            else: avisar(proceso, signal.SIGKILL)
    esperar(2)
    if any(p.poll() is None for p in procesos):
        raise RuntimeError('Un proceso no termino; revisar PIDs registrados antes de reiniciar')


def solicitar_cierre(signum, frame):
    raise KeyboardInterrupt


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--perfil',choices=('simulacion','seco','potencia'),default='simulacion')
    p.add_argument('--puerto',help='Puerto ESP, preferir /dev/serial/by-id/...')
    p.add_argument('--camara',type=int,default=0)
    p.add_argument('--giro-camara',type=int,choices=(0,90,180,270),default=0,
                   help='Rotacion horaria de la imagen antes de detectar y transmitir')
    p.add_argument('--perfil-histograma',choices=('clasico','ropa'),default='clasico')
    p.add_argument('--calibracion-aruco',type=Path)
    p.add_argument('--aruco-lado-m',type=float,default=.18)
    p.add_argument('--aruco-id',type=int,choices=range(50),default=0)
    p.add_argument('--retroceso-aruco',action='store_true',help='Ensayo de retroceso cercano, requiere calibracion ArUco')
    p.add_argument('--limite',type=int,default=1000)
    p.add_argument('--parametros')
    p.add_argument('--sin-webrtc',action='store_true')
    p.add_argument('--ensayo-elevado',action='store_true',help='Confirmacion de ruedas elevadas: seguimiento de banco tras calibracion, sin validacion en suelo')
    red=p.add_mutually_exclusive_group()
    red.add_argument('--preparar-red',dest='preparar_red',action='store_true',help='Compatibilidad: ahora es automatico')
    red.add_argument('--sin-preparar-red',dest='preparar_red',action='store_false',help='Omitir reparacion solo para diagnostico')
    p.set_defaults(preparar_red=True)
    args=p.parse_args()
    if args.retroceso_aruco and not args.calibracion_aruco:p.error('--retroceso-aruco requiere --calibracion-aruco')
    if not 1<=args.limite<=1000:p.error('Limite de duty 1..1000')
    if args.ensayo_elevado and args.perfil!='potencia':p.error('Ensayo elevado requiere perfil potencia')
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
    try: comprobar_puerto()
    except OSError: p.error('8080 ocupado: ejecutar bash herramientas/lumi.sh detener; no se cerraran servidores ajenos')
    try:red_estado=preparar_red(args.preparar_red)
    except RuntimeError as error:p.error(str(error))
    ruta=ROOT/'datos/procesados'/datetime.now().strftime('robot-%Y%m%d-%H%M%S-%f')
    ruta.mkdir(parents=True)
    config={k:str(v) if isinstance(v,Path) else v for k,v in vars(args).items()}
    config['red']=red_estado
    config['python']=sys.version
    config['commit']=subprocess.run(['git','rev-parse','HEAD'],cwd=ROOT,capture_output=True,text=True).stdout.strip()
    (ruta/'ejecucion.json').write_text(json.dumps(config,indent=2),encoding='utf-8')
    comandos=[['software.control.supervisor_operativo','--perfil',args.perfil,'--limite',str(args.limite)],
              ['software.comunicacion.puente_operativo','--perfil',args.perfil],
              ['software.percepcion.servidor_movil','--ros-operativo','--host','0.0.0.0','--camara',str(args.camara),'--sin-preparar-red']]
    comandos[2] += ['--giro-camara', str(args.giro_camara),'--perfil-histograma',args.perfil_histograma]
    if args.calibracion_aruco:
        comandos[2] += ['--calibracion-aruco',str(args.calibracion_aruco),'--aruco-lado-m',str(args.aruco_lado_m),'--aruco-id',str(args.aruco_id)]
    if args.ensayo_elevado:comandos[0].append('--ensayo-elevado')
    if args.retroceso_aruco:comandos[0].append('--retroceso-aruco')
    if args.puerto:comandos[1]+=['--puerto',args.puerto]
    if not args.sin_webrtc:comandos[2].append('--webrtc')
    if args.parametros:comandos[2]+=['--parametros',args.parametros]
    procesos=[];logs=[]
    anterior_term=signal.signal(signal.SIGTERM,solicitar_cierre)
    try:
        for cmd,nombre in zip(comandos,('supervisor','usb','vision')):
            log=(ruta/f'{nombre}.log').open('w',encoding='utf-8');logs.append(log)
            procesos.append(subprocess.Popen([sys.executable,'-u','-m']+cmd,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,start_new_session=(os.name!='nt')))
        print(f'Perfil {args.perfil}. Arranque detenido. Registros: {ruta}',flush=True)
        print('App: http://10.42.0.1:8080. Ctrl+C detiene toda la cadena.',flush=True)
        if args.ensayo_elevado:
            referencia = ('ArUco: se utiliza la calibracion optica guardada.' if args.calibracion_aruco
                          else 'Calibrar altura corporal a 1,5 m antes de iniciar seguimiento.')
            print('ENSAYO ELEVADO: solo ruedas en el aire. '+referencia,flush=True)
        while True:
            for proceso,nombre in zip(procesos,('supervisor','usb','vision')):
                if proceso.poll() is not None:
                    detalle=(ruta/f'{nombre}.log').read_text(encoding='utf-8',errors='replace')[-2500:]
                    raise RuntimeError(f'{nombre} termino (codigo {proceso.returncode}). Registro: {ruta / (nombre + '.log')}\n{detalle}')
            time.sleep(.2)
    except KeyboardInterrupt:pass
    finally:
        anterior_int=signal.signal(signal.SIGINT,signal.SIG_IGN)
        signal.signal(signal.SIGTERM,signal.SIG_IGN)
        try:
            if len(procesos)==3 and procesos[2].poll() is None:
                try:
                    req=Request('http://127.0.0.1:8080/api/control/parar',data=b'{}',headers={'Content-Type':'application/json'})
                    with urlopen(req,timeout=.7) as res:res.read()
                except Exception:pass
            cerrar_procesos(procesos)
        finally:
            for log in logs:log.close()
            signal.signal(signal.SIGINT,anterior_int)
            signal.signal(signal.SIGTERM,anterior_term)


if __name__=='__main__':main()
