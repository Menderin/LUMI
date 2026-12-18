import importlib.util
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch, Mock
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

ROOT=Path(__file__).resolve().parents[2]


def cargar(nombre, archivo):
    spec=importlib.util.spec_from_file_location(nombre,ROOT/archivo)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    return m


inicio=cargar('herramientas.inicio_cierre','herramientas/iniciar_robot.py')
detener=cargar('herramientas.detener_cierre','herramientas/detener_robot.py')
vision=cargar('software.percepcion.servidor_cierre','software/percepcion/servidor_movil.py')
vision_main=vision.main


class CierreTests(unittest.TestCase):
    def test_arranque_serializa_ruta_aruco_antes_de_lanzar_nodos(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'datos/procesados').mkdir(parents=True)
            cal=root/'calibracion.json'
            argv=['lumi','--perfil','simulacion','--sin-preparar-red',
                  '--sin-webrtc','--calibracion-aruco',str(cal)]
            with patch.object(inicio,'ROOT',root), \
                 patch.object(sys,'argv',argv), \
                 patch.object(inicio.importlib.util,'find_spec',return_value=object()), \
                 patch.object(inicio,'comprobar_puerto'), \
                 patch.object(inicio,'preparar_red',return_value={}), \
                 patch.object(inicio.subprocess,'run',return_value=Mock(stdout='commit')), \
                 patch.object(inicio.subprocess,'Popen',side_effect=KeyboardInterrupt) as proceso, \
                 patch.object(inicio,'cerrar_procesos'):
                inicio.main()
            ficha=list((root/'datos/procesados').glob('robot-*/ejecucion.json'))
            self.assertEqual(len(ficha),1)
            self.assertEqual(json.loads(ficha[0].read_text())['calibracion_aruco'],str(cal))
            proceso.assert_called_once()

    def test_no_confunde_servicio_ajeno(self):
        self.assertIsNone(detener.rol_lumi([sys.executable,'-m','http.server','8080'],str(ROOT)))
        self.assertIsNone(detener.rol_lumi([sys.executable,'-m','software.percepcion.servidor_movil'],str(ROOT.parent)))
        self.assertEqual(detener.rol_lumi([sys.executable,'-m','software.percepcion.servidor_movil'],str(ROOT)),'hijo')
        self.assertEqual(detener.rol_lumi([sys.executable,str(ROOT/'herramientas/iniciar_robot.py')],str(ROOT)),'launcher')

    def test_puerto_realmente_ocupado_se_rechaza(self):
        with socket.socket() as s:
            s.bind(('127.0.0.1',0));s.listen()
            with self.assertRaises(OSError):inicio.comprobar_puerto(s.getsockname()[1])

    def test_reinicio_tras_conexion_http_cerrada(self):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200);self.end_headers();self.wfile.write(b'ok')
            def log_message(self,*a):pass
        from urllib.request import urlopen
        s=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        port=s.server_address[1];h=threading.Thread(target=s.handle_request);h.start()
        with urlopen(f'http://127.0.0.1:{port}',timeout=2) as r:self.assertEqual(r.read(),b'ok')
        h.join(2);s.server_close()
        inicio.comprobar_puerto(port)

    def test_hijo_real_se_cierra(self):
        p=subprocess.Popen([sys.executable,'-c','import time; time.sleep(60)'],
            stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=sys.platform!='win32')
        try:
            inicio.cerrar_procesos([p]);self.assertIsNotNone(p.poll())
        finally:
            if p.poll() is None:p.kill();p.wait()

    def test_escala_si_hijo_no_responde_a_int_ni_term(self):
        class Colgado:
            pid=999999
            muerto=False
            def poll(self):return 0 if self.muerto else None
            def wait(self,timeout):
                if not self.muerto:raise subprocess.TimeoutExpired('simulado',timeout)
        hijo=Colgado();avisos=[]
        def matar(grupo,signo):
            avisos.append(signo)
            if signo==99:hijo.muerto=True
        with patch.object(inicio.os,'name','posix'), \
             patch.object(inicio.os,'getpgid',return_value=hijo.pid,create=True), \
             patch.object(inicio.os,'killpg',side_effect=matar,create=True), \
             patch.object(inicio.signal,'SIGKILL',99,create=True):
            inicio.cerrar_procesos([hijo])
        self.assertEqual(avisos,[inicio.signal.SIGINT,inicio.signal.SIGTERM,99])

    def test_error_camara_libera_http_y_sale_con_error(self):
        with socket.socket() as s:
            s.bind(('127.0.0.1',0));port=s.getsockname()[1]
        with tempfile.TemporaryDirectory() as carpeta, \
             patch.object(vision,'REPO',Path(carpeta)), \
             patch.object(vision,'abrir_camara',side_effect=ValueError('Camara desconectada')), \
             patch('software.percepcion.detector_openvino.DetectorOpenVINO'), \
             patch.object(sys,'argv',['vision','--host','127.0.0.1','--puerto',str(port),'--sin-preparar-red']):
            with self.assertRaises(SystemExit) as err:vision_main()
            self.assertEqual(err.exception.code,1)
        inicio.comprobar_puerto(port)


if __name__=='__main__':unittest.main()
