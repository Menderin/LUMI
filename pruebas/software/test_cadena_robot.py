"""Cadena real HTTP y logica integrada; DDS y ESP sustituidos por base seca."""
import json
import tempfile
import threading
import time
import unittest
import uuid
from pathlib import Path
from types import SimpleNamespace
from urllib.request import Request,urlopen
from http.server import ThreadingHTTPServer
import numpy as np

from software.control.control_operativo import ControlOperativo
from software.comunicacion.protocolo_l2 import BaseSimulada
from software.comunicacion.puente_operativo import PuenteL2
from software.comunicacion.vision_ros import observacion
from software.percepcion.servidor_movil import BancoVision,manejador


class CadenaTests(unittest.TestCase):
    def test_http_mando_feedback_y_perdida_camara(self):
        with tempfile.TemporaryDirectory() as ruta:
            control=ControlOperativo('simulacion')
            link=BaseSimulada();bridge=PuenteL2(link,'simulacion')
            guard=threading.RLock();stop=threading.Event();frames=threading.Event();frames.set()
            class Gateway:
                def estado_control(self):
                    with guard:return {**control.estado(time.monotonic()),'disponible':True}
                def publicar(self,d):
                    with guard:control.observar(d,time.time_ns(),time.monotonic())
                def solicitar(self,d):
                    with guard:
                        d=dict(d);d.setdefault('id',uuid.uuid4().hex)
                        d.setdefault('sesion_control',control.sesion);d['emitido_unix_ns']=time.time_ns()
                        r=control.solicitar(d,time.time_ns(),time.monotonic())
                        if not r['ok']:raise ValueError(r['error'])
                        return r
            args=SimpleNamespace(ros_operativo=True,metodo='histograma',umbral=.45,margen=.08)
            banco=BancoVision(args,Path(ruta));banco.publicador_ros=Gateway()
            banco.sesion.registro.estado='listo'
            banco.identificador=SimpleNamespace(distancia=lambda crop:.1)
            imagen=np.zeros((480,640,3),np.uint8)
            def worker():
                while not stop.is_set():
                    if frames.is_set():
                        with banco.lock:banco.procesar(imagen,[(200,50,400,400)],time.monotonic(),captura_ns=time.time_ns())
                    with guard:
                        state=bridge.tick(time.time_ns(),time.monotonic())
                        if state:control.feedback(state,time.monotonic())
                        cmd=control.evaluar(time.time_ns(),time.monotonic())
                        bridge.recibir(cmd,time.time_ns(),time.monotonic())
                        bridge.tick(time.time_ns(),time.monotonic())
                    stop.wait(.03)
            w=threading.Thread(target=worker,daemon=True);w.start()
            server=ThreadingHTTPServer(('127.0.0.1',0),manejador(banco))
            server.daemon_threads=True
            t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
            base=f'http://127.0.0.1:{server.server_port}'
            def post(path,d):
                req=Request(base+path,data=json.dumps(d).encode(),headers={'Content-Type':'application/json'})
                with urlopen(req,timeout=2) as r:return json.load(r)
            try:
                time.sleep(.1)
                post('/api/control/modo',{'modo':'manual'})
                post('/api/control/habilitar',{})
                token=control.rearme_id
                for n in range(1,5):
                    post('/api/control/manual',{'rearme_id':token,'gesto':'prueba','seq':n,'izquierda':600,'derecha':0})
                    time.sleep(.06)
                with guard:
                    self.assertTrue(link.state['armed'])
                    self.assertEqual(link.state['left'],600)
                    self.assertEqual(link.state['right'],0)
                    self.assertEqual(link.state['applied_left'],0)
                frames.clear()
                time.sleep(.45)
                with guard:
                    self.assertFalse(control.habilitado)
                    self.assertFalse(link.state['armed'])
                with urlopen(base+'/api/estado',timeout=2) as r:e=json.load(r)
                self.assertEqual(e['servidor'],'lumi-vision-nuc-v1')
                self.assertFalse(e['control']['movimiento_habilitado'])
                post('/api/control/parar',{})
            finally:
                stop.set();w.join(timeout=2)
                server.shutdown();server.server_close();t.join(timeout=2)


if __name__=='__main__':unittest.main()
