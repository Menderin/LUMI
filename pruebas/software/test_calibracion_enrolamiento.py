"""Calibracion sin giro y confirmacion de reposo sin ACK duplicado."""
import tempfile
import threading
import time
import unittest
import uuid
from pathlib import Path
from unittest.mock import Mock

from software.control.distancia_visual import DistanciaVisual
from software.control.control_operativo import ControlOperativo
from software.comunicacion.vision_ros import observacion
from software.comunicacion.protocolo_l2 import BaseSimulada
from software.comunicacion.gateway_ros import GatewayOperativo
from software.percepcion.servidor_movil import BancoVision
from pruebas.software.test_servidor_movil import argumentos, imagen, CAJAS


class CalibracionEnrolamientoTests(unittest.TestCase):
    def test_referencia_solo_preparacion_aprobada_y_cancelar_limpia(self):
        with tempfile.TemporaryDirectory() as carpeta:
            b=BancoVision(argumentos(),Path(carpeta))
            snap=b.procesar(imagen(),CAJAS,0)
            b.accion({'accion':'iniciar'},.1)
            b.accion({'accion':'seleccionar','frame_id':snap['frame_id'],'candidato':0},.2)
            b.accion({'accion':'capturar'},.3)
            # Toda la preparacion usa altura 360. El giro usa altura 340.
            for i in range(30):
                b.procesar(imagen(i),CAJAS,.3+i*.1)
            self.assertIsNone(b.distancia.referencia)
            giro=[(60,50,200,390),CAJAS[1]]
            for i in range(126):
                b.procesar(imagen(i),giro,3.3+i*.1)
            self.assertEqual(b.sesion.registro.estado,'revision')
            self.assertIsNone(b.distancia.referencia)
            b.accion({'accion':'confirmar'},16)
            self.assertEqual(b.distancia.referencia,360)
            self.assertGreaterEqual(len(b.distancia.alturas),20)
            self.assertFalse(b.distancia.validada)
            self.assertEqual(b.distancia.origen,'preparacion_enrolamiento_1.5m')
            self.assertTrue((Path(carpeta)/'calibracion-distancia.json').exists())
            for i in range(3): b.procesar(imagen(),CAJAS,16.1+i*.1)
            self.assertAlmostEqual(b.distancia.estado()['distancia_m'],1.5)
            # La galeria aprobada y su referencia llegan al controlador automatico.
            b.accion({'accion':'iniciar_seguimiento'},16.4)
            snap=b.procesar(imagen(),CAJAS,16.5)
            ns=10_000_000_000
            control=ControlOperativo('potencia',ensayo_elevado=True)
            control.observar(observacion(snap,b.prefijo,ns,b.distancia.galeria),ns,0)
            control.feedback({**BaseSimulada().poll(),'dry_run':False},0)
            for accion,extra in [('modo',{'modo':'seguimiento'}),('habilitar',{})]:
                result=control.solicitar(dict(id=uuid.uuid4().hex,accion=accion,
                    sesion_control=control.sesion,emitido_unix_ns=ns,**extra),ns,0)
                self.assertTrue(result['ok'],result)
            control.feedback({**control.base,'armed':True,'rearme_id':control.rearme_id,
                              'rearme_confirmado':True},0)
            cmd=control.evaluar(ns,0)
            self.assertEqual((cmd['izquierda'],cmd['derecha']),(-600,600))
            b.accion({'accion':'cancelar'},17)
            self.assertIsNone(b.distancia.referencia)
            self.assertEqual(b.alturas_preparacion,[])

    def test_calibrar_retorna_a_listo_y_conserva_galeria(self):
        with tempfile.TemporaryDirectory() as carpeta:
            args = argumentos()
            args.ros_operativo = True
            banco = BancoVision(args, Path(carpeta))
            registro = banco.sesion.registro
            registro.estado = "siguiendo"
            registro.intentos = 1
            registro.galeria = (imagen(),)
            galeria = registro.galeria
            banco.identificador = Mock()
            banco.identificador.distancia.return_value = .1
            banco.procesar(imagen(), CAJAS[:1], 1)
            banco.accion({"accion": "calibrar_distancia"}, 1.1)
            self.assertEqual(registro.estado, "listo")
            self.assertIs(registro.galeria, galeria)
            with self.assertRaisesRegex(ValueError, "calibracion"):
                banco.accion({"accion": "iniciar_seguimiento"}, 1.2)
            for i in range(35):
                banco.procesar(imagen(), CAJAS[:1], 1.2 + i*.1)
            self.assertEqual(banco.distancia.referencia, 360)
            self.assertEqual(registro.estado, "listo")
            banco.accion({"accion": "iniciar_seguimiento"}, 4.8)
            self.assertEqual(registro.estado, "siguiendo")

    def test_insuficientes_y_truncados_no_calibran(self):
        d=DistanciaVisual()
        self.assertIsNone(d.altura_usable((0,10,100,470),640,480))
        self.assertFalse(d.aprobar_enrolamiento([360]*19,'g',(640,480)))
        self.assertIsNone(d.referencia)
        self.assertFalse(d.aprobar_enrolamiento([float('nan')]*24,'g',(640,480)))

    def test_cambio_de_galeria_borra_referencia(self):
        d=DistanciaVisual();d.aprobar_enrolamiento([360]*24,'g',(640,480))
        d.actualizar(CAJAS[0],640,480,1,'otra')
        self.assertIsNone(d.referencia)


class ConfirmacionParadaTests(unittest.TestCase):
    def gateway(self,detenido=True):
        g=GatewayOperativo.__new__(GatewayOperativo)
        g.guard=threading.Condition();g.control_t=time.monotonic()
        g.control=dict(modo='detenido' if detenido else 'manual',habilitado=not detenido,
                      base=dict(armed=not detenido,applied_left=0,applied_right=0))
        return g

    def test_reposo_confirmado_no_duplica_stop(self):
        g=self.gateway();g.solicitar=Mock(side_effect=AssertionError('STOP duplicado'))
        g.detener_y_confirmar();g.solicitar.assert_not_called()

    def test_ack_perdido_pero_estado_posterior_confirma(self):
        g=self.gateway(False)
        def solicitar(d):
            with g.guard:
                g.control.update(modo='detenido',habilitado=False,
                                 base=dict(armed=False,applied_left=0,applied_right=0))
                g.control_t=time.monotonic();g.guard.notify_all()
            raise RuntimeError('ACK perdido')
        g.solicitar=solicitar;g.detener_y_confirmar()

    def test_no_confunde_armado_pendiente_con_reposo(self):
        g=self.gateway();g.control['habilitado']=True
        self.assertFalse(g._detenido_confirmado())
        g.control['habilitado']=False;g.control_t-=1
        self.assertFalse(g._detenido_confirmado())

    def test_sin_estado_posterior_no_da_parada_por_confirmada(self):
        g=self.gateway(False);g.solicitar=Mock(side_effect=RuntimeError('ACK perdido'))
        with self.assertRaisesRegex(RuntimeError,'No se confirmo parada'):
            g.detener_y_confirmar()


if __name__=='__main__':unittest.main()
