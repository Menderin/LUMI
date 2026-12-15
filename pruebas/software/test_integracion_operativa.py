import binascii
import importlib.util
import json
import math
import tempfile
import time
import unittest
import uuid
from pathlib import Path
from types import SimpleNamespace
from http.server import ThreadingHTTPServer
from urllib.request import Request,urlopen
from urllib.error import HTTPError
import threading
import numpy as np

from software.comunicacion.protocolo_l2 import frame,validar_estado,BaseSimulada,LinkL2
from software.comunicacion.puente_operativo import PuenteL2
from software.control.control_operativo import ControlOperativo
from software.control.distancia_visual import DistanciaVisual
from software.percepcion.servidor_movil import BancoVision,manejador

NS=10_000_000_000

def observation(**extra):
    return dict(v=1,metodo='histograma',sesion='vision',secuencia=1,captura_unix_ns=NS,
        galeria='g',identidad_valida=True,x_normalizada=.5,estado='siguiendo',
        distancia_m_valida=True,distancia_m=2.,distancia_instantanea_m=2.,
        distancia_validada=True,**extra)


class L2Tests(unittest.TestCase):
    def test_frame_crc_unidades_y_limites(self):
        body,crc=frame(1,2,180,2,-600,600).strip().rsplit(b' ',1)
        self.assertEqual(body,b'L2 1 2 180 2 -600 600')
        self.assertEqual(int(crc,16),binascii.crc_hqx(body,0xffff))
        for args in ((1,2,180,2,601,0),(1,2,180,1,1,0),(1,2,180,2,True,0)):
            with self.assertRaises(ValueError): frame(*args)

    def test_incompatibilidad_y_potencia_dry_run(self):
        for d in ({'v':1},{'v':2},{**BaseSimulada().poll(),'applied_left':10}):
            with self.assertRaises(ValueError): validar_estado(d)

    def test_link_reinicio_no_reanuda(self):
        class Serial:
            def __init__(self): self.data=b'';self.written=[]
            def read(self,n): d=self.data;self.data=b'';return d
            def write(self,d): self.written.append(d);return len(d)
            def close(self): pass
        s=Serial();l=LinkL2('',serial_port=s)
        s.data=json.dumps(BaseSimulada().poll()).encode()+b'\n';l.poll();l.send(1)
        self.assertTrue(s.written[-1].startswith(b'L2 '))
        s.data=json.dumps({**l.state,'boot':2}).encode()+b'\n'
        with self.assertRaises(RuntimeError): l.poll()

    def test_bridge_rearme_y_caducidad_sin_autorearme(self):
        link=BaseSimulada();b=PuenteL2(link,'simulacion')
        def send(seq,enabled=True,arm='a'):
            b.recibir(dict(v=2,sesion='c',secuencia=seq,emitido_unix_ns=NS,
                habilitar=enabled,rearme_id=arm,izquierda=600,derecha=-600),NS,0)
        send(1);b.tick(NS,0);self.assertTrue(link.state['armed'])
        send(2);b.tick(NS,0)
        send(3);b.tick(NS,0);self.assertEqual(link.state['left'],600)
        b.tick(NS+200_000_000,.2);self.assertFalse(link.state['armed'])
        send(4);b.tick(NS,0);self.assertFalse(link.state['armed'])
        send(5,arm='b');b.tick(NS,0);self.assertTrue(link.state['armed'])

    def test_bridge_rechaza_perfil_y_replay(self):
        link=BaseSimulada();b=PuenteL2(link,'potencia')
        b.tick(NS,0);self.assertFalse(link.state['armed'])
        d=dict(v=2,sesion='s',secuencia=1,emitido_unix_ns=NS,habilitar=True,rearme_id='a',izquierda=0,derecha=0)
        b.recibir(d,NS,0);b.tick(NS,0);self.assertFalse(link.state['armed'])
        b=PuenteL2(link,'simulacion');b.recibir(d,NS,0);b.recibir(d,NS,0)
        self.assertIsNone(b.command)


class ControlTests(unittest.TestCase):
    def setup_control(self,perfil='simulacion'):
        c=ControlOperativo(perfil)
        c.observar(observation(),NS,0)
        d=BaseSimulada().poll();d['dry_run']=perfil!='potencia'
        c.feedback(d,0)
        return c

    def request(self,c,accion,now=0,confirmar=True,**data):
        d=dict(id=uuid.uuid4().hex,sesion_control=c.sesion,emitido_unix_ns=NS,accion=accion,**data)
        r=c.solicitar(d,NS,now)
        if accion=='habilitar' and r['ok'] and confirmar:
            c.feedback({**c.base,'armed':True,'rearme_id':c.rearme_id,'rearme_confirmado':True},now)
        return r

    def test_arranque_detenido_y_manual_completo(self):
        c=self.setup_control();self.assertFalse(c.evaluar(NS,0)['habilitar'])
        self.assertTrue(self.request(c,'modo',modo='manual')['ok'])
        self.assertTrue(self.request(c,'habilitar')['ok'])
        r=self.request(c,'manual',gesto='g',seq=1,rearme_id=c.rearme_id,izquierda=600,derecha=0)
        self.assertTrue(r['ok']);self.assertEqual(c.evaluar(NS,0)['izquierda'],600)
        self.request(c,'manual',gesto='g',seq=2,rearme_id=c.rearme_id,izquierda=0,derecha=0)
        self.assertEqual(c.evaluar(NS,0)['izquierda'],0)
        self.assertFalse(self.request(c,'manual',gesto='g',seq=3,rearme_id=c.rearme_id,izquierda=600,derecha=0)['ok'])

    def test_gesto_caduca_y_conexion_no_rearma(self):
        c=self.setup_control();self.request(c,'modo',modo='manual');self.request(c,'habilitar')
        token=c.rearme_id
        self.request(c,'manual',gesto='g',seq=1,rearme_id=token,izquierda=600,derecha=600)
        c.feedback(BaseSimulada().poll(),.31)
        c.observar({**observation(),'secuencia':2,'captura_unix_ns':NS+310_000_000},NS+310_000_000,.31)
        self.assertFalse(c.evaluar(NS+310_000_000,.31)['habilitar'])
        self.assertFalse(self.request(c,'manual',gesto='g',seq=2,rearme_id=token,izquierda=600,derecha=600)['ok'])

    def test_renovar_control_no_renueva_imagen(self):
        c=self.setup_control();self.request(c,'modo',modo='manual');self.request(c,'habilitar')
        c.feedback(BaseSimulada().poll(),.4)
        self.assertFalse(c.evaluar(NS+400_000_000,.4)['habilitar'])

    def test_galeria_y_calibracion_desarman(self):
        for cambios in ({'galeria':'otra'},{'calibrando':True},{'estado':'revision'}):
            c=self.setup_control();self.request(c,'modo',modo='manual');self.request(c,'habilitar')
            c.observar({**observation(),'secuencia':2,**cambios},NS,0)
            self.assertFalse(c.habilitado)

    def test_seguimiento_histeresis_giros_perdida_y_reanudacion(self):
        c=self.setup_control();self.request(c,'modo',modo='seguimiento');self.request(c,'habilitar')
        self.assertEqual(c.evaluar(NS,0)['izquierda'],600)
        c.observar({**observation(),'secuencia':2,'distancia_m':1.6,'distancia_instantanea_m':1.6},NS,0)
        self.assertEqual(c.evaluar(NS,0)['izquierda'],600)
        c.observar({**observation(),'secuencia':3,'distancia_m':1.5},NS,0)
        self.assertEqual(c.evaluar(NS,0)['izquierda'],0)
        c.observar({**observation(),'secuencia':4,'x_normalizada':.2},NS,0)
        self.assertEqual((c.evaluar(NS,0)['izquierda'],c.evaluar(NS,0)['derecha']),(0,600))
        c.observar({**observation(),'secuencia':5,'identidad_valida':False},NS,0)
        self.assertFalse(c.habilitado);self.assertEqual(c.modo,'perdido')
        c.observar({**observation(),'secuencia':6},NS,0)
        self.assertFalse(c.evaluar(NS,0)['habilitar'])

    def test_potencia_bloqueada_sin_validacion_y_cerca(self):
        for cambios in ({'distancia_validada':False},{'distancia_instantanea_m':1.1},{'distancia_m':2.3}):
            c=self.setup_control('potencia')
            c.observar({**observation(),'secuencia':2,**cambios},NS,0)
            self.request(c,'modo',modo='seguimiento');self.request(c,'habilitar')
            d=c.evaluar(NS,0);self.assertEqual((d['izquierda'],d['derecha']),(0,0))

    def test_rearme_sin_confirmacion_no_queda_habilitado(self):
        c=self.setup_control();self.request(c,'modo',modo='manual');self.request(c,'habilitar',confirmar=False)
        c.feedback(BaseSimulada().poll(),.6)
        c.observar({**observation(),'secuencia':2,'captura_unix_ns':NS+600_000_000},NS+600_000_000,.6)
        self.assertFalse(c.evaluar(NS+600_000_000,.6)['habilitar'])
        self.assertEqual(c.motivo,'rearme_no_confirmado')

    def test_stop_prioritario_y_idempotente(self):
        c=self.setup_control();self.request(c,'modo',modo='manual');self.request(c,'habilitar')
        d=dict(id='stop',accion='parar')
        self.assertTrue(c.solicitar(d,NS,0)['ok']);self.assertTrue(c.solicitar(d,NS,0)['ok'])
        self.assertFalse(c.evaluar(NS,0)['habilitar'])


class DistanciaTests(unittest.TestCase):
    def calibrada(self):
        d=DistanciaVisual();d.iniciar(0,'g',(640,480))
        for k in range(30):d.actualizar((100,50,250,350),640,480,k*.1,'g')
        d.actualizar((100,50,250,350),640,480,3.,'g')
        self.assertEqual(d.referencia,300)
        return d

    def test_calibrar_filtrar_y_perdida_inmediata(self):
        d=self.calibrada()
        for k in range(3): r=d.actualizar((100,50,250,300),640,480,3.1+k*.1,'g')
        self.assertAlmostEqual(r['distancia_m'],1.8)
        self.assertFalse(d.actualizar(None,640,480,4,'g')['distancia_m_valida'])
        self.assertFalse(d.actualizar((100,50,250,300),640,480,4.1,'g')['distancia_m_valida'])

    def test_insuficiente_truncado_salto_y_cambio(self):
        d=DistanciaVisual();d.iniciar(0,'g',(640,480));d.actualizar(None,640,480,3,'g')
        self.assertIsNone(d.referencia)
        d=self.calibrada()
        for k in range(3):d.actualizar((100,50,250,350),640,480,4+k*.1,'g')
        self.assertFalse(d.actualizar((100,50,250,150),640,480,5,'g')['distancia_m_valida'])
        self.assertFalse(d.actualizar((0,50,250,350),640,480,6,'g')['distancia_m_valida'])
        corte = d.actualizar((100,50,250,480),640,480,6.1,'g')
        self.assertFalse(corte['distancia_m_valida'])
        self.assertEqual(corte['motivo_distancia'],'pies_al_borde')
        d.actualizar((100,50,250,350),640,480,7,'otra')
        self.assertIsNone(d.referencia)

    def test_informes_malformados_no_interrumpen_vision(self):
        d=self.calibrada()
        for report in (None,{},dict(calibracion_id=d.id,tomas=[None]*12),
                       dict(calibracion_id=d.id,tomas=[{'real_m':[],'repeticion':1}]*12)):
            with self.assertRaises(ValueError):d.aceptar_validacion(report)
            self.assertFalse(d.validada)

    def test_validacion_no_basta_booleano(self):
        d=self.calibrada()
        with self.assertRaises(ValueError): d.aceptar_validacion({'calibracion_id':d.id,'aprobada':True})
        report=dict(calibracion_id=d.id,tomas=[dict(real_m=x,repeticion=r,estimaciones=[x]*20)
            for x in (1.2,1.5,1.8,2.2) for r in (1,2,3)],
            oclusiones=[dict(frames=20,avances_indebidos=0)]*2)
        self.assertTrue(d.aceptar_validacion(report))
        report['tomas'][0]['estimaciones']=[9]*20
        with self.assertRaises(ValueError): d.aceptar_validacion(report)


class HTTPTests(unittest.TestCase):
    def test_operativo_no_entrena_pca_al_aprobar(self):
        args=SimpleNamespace(ros_operativo=True,metodo='histograma',umbral=.45,margen=.08)
        with tempfile.TemporaryDirectory() as ruta:
            b=BancoVision(args,Path(ruta))
            b.sesion.registro.estado='revision'
            b.sesion.registro.intentos=1
            b.sesion.registro._muestras=[np.full((100,50,3),80,np.uint8) for _ in range(24)]
            b.accion({'accion':'confirmar'},0)
            self.assertEqual(b.sesion.registro.estado,'listo')
            self.assertEqual(b.identificador.metodo,'histograma')
            self.assertEqual(json.loads((Path(ruta)/'galeria-1/galeria.json').read_text(encoding='utf-8'))['metodos'],['histograma'])

    def test_stop_no_espera_lock_camara_y_compatibilidad(self):
        args=SimpleNamespace(ros_operativo=True,metodo='histograma',umbral=.45,margen=.08)
        with tempfile.TemporaryDirectory() as ruta:
            b=BancoVision(args,Path(ruta))
            seen=[]
            b.publicador_ros=SimpleNamespace(estado_control=lambda:{'movimiento_habilitado':False},
                solicitar=lambda d:seen.append(d) or {'ok':True},detener_y_confirmar=lambda:None)
            server=ThreadingHTTPServer(('127.0.0.1',0),manejador(b))
            server.daemon_threads=True
            t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
            try:
                with b.lock:
                    req=Request(f'http://127.0.0.1:{server.server_port}/api/control/parar',data=b'{}',headers={'Content-Type':'application/json'})
                    with urlopen(req,timeout=1) as res:self.assertTrue(json.load(res)['ok'])
                self.assertEqual(seen[0]['accion'],'parar')
            finally:server.shutdown();server.server_close();t.join()


if __name__=='__main__':unittest.main()
