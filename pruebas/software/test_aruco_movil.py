import json
import tempfile
import unittest
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
import cv2
import numpy as np
from software.percepcion.servidor_movil import BancoVision
from software.comunicacion.vision_ros import observacion
from software.control.control_operativo import ControlOperativo
from software.comunicacion.protocolo_l2 import BaseSimulada
from software.comunicacion.puente_operativo import PuenteL2


class ArucoMovilTests(unittest.TestCase):
    def test_gateway_usa_marcador_sin_altura_y_pierde_medida_al_ocultarlo(self):
        with tempfile.TemporaryDirectory() as tmp:
            ruta=Path(tmp)
            cal=ruta/'cal.json'
            cal.write_text(json.dumps(dict(giro_camara=90,dimensiones=[480,640],
                K=[[500,0,240],[0,500,320],[0,0,1]],distorsion=[0]*5)))
            args=SimpleNamespace(ros_operativo=True,calibracion_aruco=cal,giro_camara=90,
                aruco_lado_m=.18,aruco_id=0,metodo='histograma',umbral=.45,margen=.08)
            banco=BancoVision(args,ruta)
            banco.identificador=Mock()
            banco.identificador.distancia.return_value=.1
            banco.sesion.registro.estado='siguiendo'
            img=np.full((640,480,3),255,np.uint8)
            marker=cv2.aruco.generateImageMarker(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50),0,60)
            img[290:350,210:270]=cv2.cvtColor(marker,cv2.COLOR_GRAY2BGR)
            for i in range(3):
                snap=banco.procesar(img,[(100,0,380,640)],1+i*.1)
            estado=snap['distancia']
            self.assertTrue(estado['distancia_m_valida'],estado)
            self.assertEqual(estado['fuente_distancia'],'aruco')
            self.assertAlmostEqual(estado['distancia_m'],1.5,delta=.1)
            self.assertIsNone(estado['altura_referencia_px'])
            dato=observacion(snap,banco.prefijo,10_000_000_000,banco.distancia.galeria)
            self.assertTrue(dato['identidad_valida'])
            self.assertTrue(dato['distancia_m_valida'])
            # Llevar la medida calculada por ArUco hasta las consignas del puente.
            ns = 10_000_000_000
            control = ControlOperativo('potencia', ensayo_elevado=True)
            control.observar(dato,ns,0)
            control.feedback({**BaseSimulada().poll(),'dry_run':False},0)
            for accion,extra in [('modo',{'modo':'seguimiento'}),('habilitar',{})]:
                respuesta=control.solicitar(dict(id=uuid.uuid4().hex,accion=accion,
                    sesion_control=control.sesion,emitido_unix_ns=ns,**extra),ns,0)
                self.assertTrue(respuesta['ok'],respuesta)
            control.feedback({**control.base,'armed':True,'rearme_id':control.rearme_id,
                              'rearme_confirmado':True},0)
            for lado, esperado in [(45,(600,600)),(120,(0,0))]:
                foto=np.full_like(img,255)
                m=cv2.aruco.generateImageMarker(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50),0,lado)
                y,x=320-lado//2,240-lado//2
                foto[y:y+lado,x:x+lado]=cv2.cvtColor(m,cv2.COLOR_GRAY2BGR)
                for j in range(5):
                    snap=banco.procesar(foto,[(100,0,380,640)],2+lado*.1+j*.1)
                    control.observar(observacion(snap,banco.prefijo,ns,banco.distancia.galeria),ns,0)
                cmd=control.evaluar(ns,0)
                self.assertEqual((cmd['izquierda'],cmd['derecha']),esperado, (control.estado(0),snap['distancia']))
                link=BaseSimulada();link.state['dry_run']=False
                puente=PuenteL2(link,'potencia')
                for j in range(4):
                    puente.recibir(control.evaluar(ns,0),ns,0)
                    puente.tick(ns,0)
                self.assertEqual((link.state['left'],link.state['right']),esperado)
            sin=img.copy();sin.fill(255)
            snap=banco.procesar(sin,[(100,0,380,640)],1.3)
            self.assertFalse(snap['distancia']['distancia_m_valida'])
            self.assertEqual(snap['distancia']['motivo_distancia'],'sin_marcador')
            with self.assertRaisesRegex(ValueError,'optica'):
                banco.distancia.iniciar(1.4,'g',(480,640))
