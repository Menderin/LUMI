import unittest
import uuid
from software.control.control_operativo import ControlOperativo
from software.comunicacion.protocolo_l2 import BaseSimulada,frame
from software.comunicacion.puente_operativo import PuenteL2


class Pwm100Tests(unittest.TestCase):
    def prueba(self,maximo):
        c=ControlOperativo('potencia',1000,ensayo_elevado=True)
        ns=10_000_000_000
        o=dict(v=1,metodo='histograma',fuente_distancia='aruco',sesion='v',secuencia=1,
               captura_unix_ns=ns,galeria='g',identidad_valida=True,x_normalizada=.5,
               estado='siguiendo',distancia_m=2.,distancia_instantanea_m=2.,
               distancia_m_valida=True,distancia_validada=False,calibracion_id='cal')
        c.observar(o,ns,0)
        link=BaseSimulada();link.state.update(dry_run=False,max_duty=maximo)
        c.feedback(link.poll(),0)
        def solicitar(accion,**extra):
            return c.solicitar(dict(id=uuid.uuid4().hex,accion=accion,
                sesion_control=c.sesion,emitido_unix_ns=ns,**extra),ns,0)
        self.assertTrue(solicitar('modo',modo='seguimiento')['ok'])
        resultado=solicitar('habilitar')
        return c,o,link,resultado

    def test_cadena_100_y_parada_13(self):
        c,o,link,r=self.prueba(1000)
        self.assertTrue(r['ok'],r)
        c.feedback({**link.poll(),'armed':True,'rearme_id':c.rearme_id,'rearme_confirmado':True},0)
        puente=PuenteL2(link,'potencia')
        ns=10_000_000_000
        for n in range(4):
            puente.recibir(c.evaluar(ns,0),ns,0);puente.tick(ns,0)
        self.assertEqual((link.state['left'],link.state['right']),(1000,1000))
        self.assertIn(b' 1000 -1000 ',frame(1,1,100,2,1000,-1000,limit=1000))
        c.observar({**o,'secuencia':2,'distancia_m':1.3,'distancia_instantanea_m':1.3},ns,0)
        cmd=c.evaluar(ns,0)
        self.assertEqual((cmd['izquierda'],cmd['derecha']),(0,0))

    def test_firmware_anterior_requiere_carga_o_limite_menor(self):
        c,o,link,r=self.prueba(600)
        self.assertFalse(r['ok'])
        self.assertIn('Firmware limita',r['error'])
        self.assertFalse(c.habilitado)
