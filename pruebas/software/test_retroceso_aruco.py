import json
import tempfile
import unittest
import uuid
from pathlib import Path

import cv2
import numpy as np

from software.control.control_operativo import ControlOperativo
from software.comunicacion.protocolo_l2 import BaseSimulada
from software.comunicacion.puente_operativo import PuenteL2
from software.percepcion.aruco.proveedor import DistanciaAruco
from software.comunicacion.vision_ros import observacion


class RetrocesoTests(unittest.TestCase):
    def preparar(self, enabled=True):
        c=ControlOperativo('potencia',1000,ensayo_elevado=True,retroceso_aruco=enabled)
        self.ns=10_000_000_000;self.seq=0
        self.base={**BaseSimulada().poll(),'dry_run':False,'max_duty':1000}
        self.c=c
        self.enviar(1.5,True,0)
        for accion,extra in [('modo',{'modo':'seguimiento'}),('habilitar',{})]:
            self.assertTrue(c.solicitar(dict(id=uuid.uuid4().hex,accion=accion,sesion_control=c.sesion,
                emitido_unix_ns=self.ns,**extra),self.ns,0)['ok'])
        self.base.update(armed=True,rearme_id=c.rearme_id,rearme_confirmado=True)
        c.feedback(self.base,0)
        return c

    def enviar(self,d,identity=False,t=.1,**extra):
        self.seq+=1;ns=self.ns+round(t*1e9)
        p=dict(valida=True,vinculado=True,marker_id=0,galeria='g',calibracion_id='cal',
               distancia_m=d,distancia_instantanea_m=d)
        p.update(extra.pop('prox',{}))
        o=dict(v=1,metodo='histograma',fuente_distancia='aruco',sesion='v',secuencia=self.seq,
               captura_unix_ns=ns,galeria='g',identidad_valida=identity,x_normalizada=.5 if identity else None,
               estado='siguiendo' if identity else 'perdido',distancia_m=d if identity else None,
               distancia_instantanea_m=d if identity else None,distancia_m_valida=identity,
               distancia_validada=False,calibracion_id='cal',marker_id=0,aruco_proximidad=p)
        o.update(extra)
        self.c.feedback(self.base,t);self.c.observar(o,ns,t)
        return self.c.evaluar(ns,t)

    def test_marker_sin_cuerpo_retrocede_y_llega_hasta_usb_simulado(self):
        c=self.preparar();cmd=self.enviar(1.1)
        self.assertFalse(c.obs['identidad_valida'])
        self.assertEqual((cmd['izquierda'],cmd['derecha']),(-600,-600))
        link=BaseSimulada();link.state.update(dry_run=False,max_duty=1000)
        bridge=PuenteL2(link,'potencia')
        for _ in range(4):
            bridge.recibir(c.evaluar(self.ns+100_000_000,.1),self.ns+100_000_000,.1)
            bridge.tick(self.ns+100_000_000,.1)
        self.assertEqual((link.state['left'],link.state['right']),(-600,-600))

    def test_histeresis_y_parada_13_sin_avanzar_sin_histograma(self):
        self.preparar();self.assertLess(self.enviar(1.1)['izquierda'],0)
        self.assertLess(self.enviar(1.25,t=.2)['izquierda'],0)
        cmd=self.enviar(1.3,t=.3)
        self.assertEqual((cmd['izquierda'],cmd['derecha']),(0,0))
        self.assertFalse(self.c.habilitado)

    def test_cuerpo_se_pierde_antes_del_umbral_y_no_corta_el_retroceso_posterior(self):
        c=self.preparar()
        self.assertEqual(self.enviar(1.4)['izquierda'],0)
        self.assertTrue(c.habilitado)
        self.assertEqual(self.enviar(1.1,t=.2)['izquierda'],-600)
        self.assertEqual(self.enviar(1.6,t=.3)['izquierda'],0)
        self.assertFalse(c.habilitado)

    def test_recuperar_cuerpo_permitira_rearme_normal_de_app(self):
        c=self.preparar();self.enviar(1.4)
        self.assertTrue(c.habilitado)
        self.enviar(1.4,True,t=.2,estado='perdido')
        self.assertFalse(c.habilitado)
        self.assertEqual(c.modo,'perdido')

    def test_no_entra_a_12_ni_mas_lejos(self):
        for d in (1.2,1.25,1.3,1.8):
            self.preparar();self.assertEqual(self.enviar(d)['izquierda'],0)

    def test_opt_in_y_datos_incorrectos_no_autorizan(self):
        self.preparar(False);self.assertEqual(self.enviar(1.1)['izquierda'],0)
        for p in ({'valida':False},{'vinculado':False},{'marker_id':1},{'calibracion_id':'otro'},
                  {'galeria':'otra'},{'distancia_m':float('nan')},{'distancia_instantanea_m':.1}):
            self.preparar();self.assertEqual(self.enviar(1.1,prox=p)['izquierda'],0,p)

    def test_timeout_y_stop_no_se_rearman_con_marcador(self):
        c=self.preparar();self.enviar(1.1)
        self.assertEqual(self.enviar(1.1,t=2.2)['izquierda'],0)
        self.assertEqual(c.motivo,'limite_retroceso_aruco')
        self.assertFalse(c.habilitado)
        self.assertEqual(self.enviar(1.1,t=2.3)['izquierda'],0)
        c=self.preparar();self.enviar(1.1);c.parar('operador')
        self.assertEqual(self.enviar(1.1,t=.2)['izquierda'],0)

    def test_sin_marker_o_usb_o_camara_caducada_para(self):
        c=self.preparar();self.enviar(1.1)
        self.assertEqual(self.enviar(1.1,t=.2,prox={'valida':False})['izquierda'],0)
        c=self.preparar();self.enviar(1.1)
        self.assertEqual(c.evaluar(self.ns+500_000_000,.5)['izquierda'],0)
        self.assertFalse(c.habilitado)

    def test_manual_no_usa_proximidad_y_cambio_galeria_desarme(self):
        c=self.preparar();c.modo='manual'
        self.assertEqual(self.enviar(1.1)['izquierda'],0)
        c=self.preparar();self.enviar(1.1)
        self.assertEqual(self.enviar(1.1,t=.2,galeria='nueva')['izquierda'],0)

    def test_no_arranca_ni_rearma_solo_con_id(self):
        c=self.preparar();c.parar('operador')
        self.enviar(1.1)
        reply=c.solicitar(dict(id=uuid.uuid4().hex,accion='habilitar',sesion_control=c.sesion,
                              emitido_unix_ns=self.ns+100_000_000),self.ns+100_000_000,.1)
        self.assertFalse(reply['ok'])


class ProximidadTests(unittest.TestCase):
    def test_asociacion_inicial_sin_falsificar_identidad_y_reset(self):
        with tempfile.TemporaryDirectory() as folder:
            cal=Path(folder)/'cal.json'
            cal.write_text(json.dumps(dict(giro_camara=0,dimensiones=[480,640],
                K=[[500,0,240],[0,500,320],[0,0,1]],distorsion=[0]*5)))
            p=DistanciaAruco(cal,0,.18,0)
            image=np.full((640,480,3),255,np.uint8)
            marker=cv2.aruco.generateImageMarker(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50),0,90)
            image[270:360,195:285]=cv2.cvtColor(marker,cv2.COLOR_GRAY2BGR)
            for n in range(3):p.actualizar_aruco(image,[],None,n*.1,'g')
            self.assertFalse(p.estado()['aruco_proximidad']['valida'])
            for n in range(3):p.actualizar_aruco(image,[(100,30,380,620)],0,1+n*.1,'g')
            self.assertTrue(p.estado()['aruco_proximidad']['valida'])
            p.actualizar_aruco(image,[],None,1.4,'g')
            s=p.estado()
            self.assertTrue(s['aruco_proximidad']['valida'])
            self.assertFalse(s['distancia_m_valida'])
            snap=dict(cajas=[],distancia=s,frame_id='v:1',ancho=480,candidato_identidad=None,
                      motivo='sin_caja',estado=dict(metodo='histograma',estado='perdido'))
            o=observacion(snap,'v',10_000_000_000,'g')
            self.assertFalse(o['identidad_valida']);self.assertTrue(o['aruco_proximidad']['valida'])
            duplicate=image.copy();duplicate[80:170,195:285]=cv2.cvtColor(marker,cv2.COLOR_GRAY2BGR)
            p.actualizar_aruco(duplicate,[],None,1.5,'g')
            self.assertFalse(p.estado()['aruco_proximidad']['valida'])
            p.actualizar_aruco(image,[],None,1.6,'otra')
            self.assertFalse(p.estado()['aruco_proximidad']['valida'])


class EntradaTests(unittest.TestCase):
    def test_supervisor_acepta_help_con_nueva_opcion(self):
        import subprocess,sys
        result=subprocess.run([sys.executable,'-B','-m','software.control.supervisor_operativo','--help'],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertIn('--retroceso-aruco',result.stdout)
