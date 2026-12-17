import unittest
import uuid
import numpy as np

from software.control.control_operativo import ControlOperativo
from software.control.distancia_visual import DistanciaVisual
from software.comunicacion.protocolo_l2 import BaseSimulada
from software.comunicacion.puente_operativo import PuenteL2
from software.comunicacion.vision_ros import observacion
from software.percepcion.experimentos import Identificador,recortar
from software.percepcion.practica import resolver

NS=10_000_000_000


class SeguimientoElevadoTests(unittest.TestCase):
    def preparar(self,elevado=True,calibracion='cal',fuente='altura'):
        c=ControlOperativo('potencia',ensayo_elevado=elevado)
        o=dict(v=1,metodo='histograma',sesion='v',secuencia=1,captura_unix_ns=NS,
            galeria='g',fuente_distancia=fuente,identidad_valida=True,x_normalizada=.5,estado='siguiendo',
            distancia_m_valida=True,distancia_m=1.5,distancia_instantanea_m=1.5,
            distancia_validada=False,calibracion_id=calibracion)
        c.observar(o,NS,0);c.feedback({**BaseSimulada().poll(),'dry_run':False},0)
        for accion,extra in [('modo',{'modo':'seguimiento'}),('habilitar',{})]:
            r=c.solicitar(dict(id=uuid.uuid4().hex,accion=accion,sesion_control=c.sesion,
                emitido_unix_ns=NS,**extra),NS,0)
            self.assertTrue(r['ok'],r)
        c.feedback({**c.base,'armed':True,'rearme_id':c.rearme_id,'rearme_confirmado':True},0)
        return c,o

    def actualizar(self,c,o,**extra):
        o.update(secuencia=o['secuencia']+1,**extra)
        c.observar(o,NS,0)
        cmd=c.evaluar(NS,0)
        return cmd['izquierda'],cmd['derecha']

    def test_objetivo_distancia_histeresis_y_no_retroceso(self):
        c,o=self.preparar()
        for d,esperado in [(1.5,(0,0)),(1.8,(0,0)),(1.81,(600,600)),
                           (1.6,(600,600)),(1.5,(0,0)),(1.19,(0,0))]:
            self.assertEqual(self.actualizar(c,o,distancia_m=d,distancia_instantanea_m=d),esperado)

    def test_lados_corrigen_y_al_centrarse_paran_el_giro(self):
        c,o=self.preparar()
        self.assertEqual(self.actualizar(c,o,x_normalizada=.39),(0,600))
        self.assertEqual(self.actualizar(c,o,x_normalizada=.5),(0,0))
        self.assertEqual(self.actualizar(c,o,x_normalizada=.61),(600,0))
        self.assertEqual(c.estado(0)['intencion'],'Girar derecha')
        self.assertEqual(self.actualizar(c,o,x_normalizada=.5,distancia_m=2.,
                                        distancia_instantanea_m=2.),(600,600))
        self.assertEqual(self.actualizar(c,o,distancia_instantanea_m=2.3),(0,0))
        self.assertEqual(c.estado(0)['motivo'],'objetivo_fuera_de_rango')

    def test_vuelve_a_avanzar_al_centrarse_despues_de_un_giro(self):
        c, o = self.preparar()
        self.assertEqual(self.actualizar(c,o,x_normalizada=.7,distancia_m=2.,
                                        distancia_instantanea_m=2.),(600,0))
        self.assertEqual(self.actualizar(c,o,x_normalizada=.5,distancia_m=1.7,
                                        distancia_instantanea_m=1.7),(600,600))
        self.assertEqual(self.actualizar(c,o,x_normalizada=.5,distancia_m=1.7,
                                        distancia_instantanea_m=1.5),(0,0))

    def test_elevado_no_elude_calibracion_ni_rango(self):
        for cambios in ({'calibracion_id':None},{'distancia_m_valida':False},
                        {'distancia_instantanea_m':1.2},{'distancia_instantanea_m':2.3},
                        {'distancia_m':None},{'recorte_lateral':True}):
            c,o=self.preparar()
            datos={'distancia_m':2.,'distancia_instantanea_m':2.,**cambios}
            self.assertEqual(self.actualizar(c,o,**datos),(0,0))

    def test_en_suelo_se_conserva_el_bloqueo_de_validacion(self):
        c,o=self.preparar(False)
        self.assertEqual(self.actualizar(c,o,distancia_m=2.,distancia_instantanea_m=2.),(0,0))
        self.assertEqual(c.motivo,'validacion_distancia_pendiente')

    def test_perdida_y_ambiguedad_detienen_sin_rearme_automatico(self):
        for motivo in ('ausencia','ambiguedad'):
            c,o=self.preparar()
            self.assertEqual(self.actualizar(c,o,distancia_m=2.,distancia_instantanea_m=2.),(600,600))
            self.assertEqual(self.actualizar(c,o,identidad_valida=False,estado='perdido',motivo=motivo),(0,0))
            self.assertFalse(c.habilitado)
            self.assertEqual(self.actualizar(c,o,identidad_valida=True,estado='siguiendo'),(0,0))
            self.assertFalse(c.habilitado)

    def test_aruco_zona_amplia_histeresis_y_cambio_de_calibracion(self):
        c,o = self.preparar()
        # Cambiar proveedor invalida la habilitacion previa.
        self.actualizar(c,o,fuente_distancia='aruco')
        self.assertFalse(c.habilitado)
        import uuid
        for accion,extra in [('modo',{'modo':'seguimiento'}),('habilitar',{})]:
            resultado=c.solicitar(dict(id=uuid.uuid4().hex,accion=accion,
                sesion_control=c.sesion,emitido_unix_ns=NS,**extra),NS,0)
            self.assertTrue(resultado['ok'],resultado)
        c.feedback({**c.base,'armed':True,'rearme_id':c.rearme_id,'rearme_confirmado':True},0)
        for x,esperado in [(.5,(600,600)),(.69,(600,600)),(.71,(600,0)),
                           (.68,(600,0)),(.64,(600,600)),(.31,(600,600)),
                           (.29,(0,600)),(.32,(0,600)),(.36,(600,600))]:
            self.assertEqual(self.actualizar(c,o,x_normalizada=x,distancia_m=2.,
                distancia_instantanea_m=2.),esperado)
        self.actualizar(c,o,calibracion_id='otra')
        self.assertFalse(c.habilitado)

    def test_pwm_aruco_progresivo_distancia_instantanea_y_giro(self):
        c,o = self.preparar(fuente='aruco')
        for d, pwm in [(1.19,0),(1.2,0),(1.3,0),(1.35,60),(1.5,240),(1.65,420),
                       (1.8,600),(2.0,600),(2.21,0)]:
            self.assertEqual(self.actualizar(c,o,distancia_m=d,distancia_instantanea_m=d),
                             (pwm,pwm))
        self.assertEqual(self.actualizar(c,o,distancia_m=1.8,distancia_instantanea_m=1.35),
                         (60,60))
        self.assertEqual(self.actualizar(c,o,x_normalizada=.75,distancia_m=1.65,
                                        distancia_instantanea_m=1.65),(420,0))
        self.assertEqual(self.actualizar(c,o,distancia_m_valida=False),(0,0))

    def test_bandera_solo_en_perfil_potencia(self):
        for perfil in ('seco','simulacion'):
            with self.assertRaises(ValueError):ControlOperativo(perfil,ensayo_elevado=True)

    def test_histograma_calibracion_observacion_y_orden_real_de_control(self):
        caja_ref=(270,60,370,380)
        muestra=np.full((320,100,3),(30,70,180),np.uint8)
        modelo=Identificador([muestra.copy() for _ in range(24)],{'metodo':'histograma'},None)
        distancia=DistanciaVisual();distancia.iniciar(0,'g',(640,480))
        for n in range(31):distancia.actualizar(caja_ref,640,480,n*.1,'g')
        caja=(270,80,370,320) # altura240: referencia320 -> 2m
        frame=np.zeros((480,640,3),np.uint8);frame[80:320,270:370]=(30,70,180)
        for n in range(3):distancia.actualizar(caja,640,480,3.1+n*.1,'g')
        distancias=[modelo.distancia(recortar(frame,caja))]
        indice,motivo=resolver(distancias,.45,.08)
        self.assertEqual(indice,0)
        self.assertAlmostEqual(distancia.estado()['distancia_m'],2.)
        snapshot=dict(frame_id='v:2',candidato_identidad=indice,cajas=[caja],ancho=640,
            estado={'metodo':'histograma','estado':'siguiendo'},distancias=distancias,
            motivo=motivo,distancia=distancia.estado())
        dato=observacion(snapshot,'v',NS,'g')
        c,_=self.preparar(calibracion=dato['calibracion_id']);c.observar(dato,NS,0)
        cmd=c.evaluar(NS,0)
        self.assertTrue(cmd['habilitar']);self.assertEqual((cmd['izquierda'],cmd['derecha']),(600,600))
        link=BaseSimulada();link.state['dry_run']=False
        puente=PuenteL2(link,'potencia')
        for _ in range(3):
            cmd=c.evaluar(NS,0);puente.recibir(cmd,NS,0);puente.tick(NS,0)
        self.assertEqual((link.state['left'],link.state['right']),(600,600))

        # Misma altura a la derecha, con recorte lateral. El histograma
        # sigue identificando y el puente recibe solo rueda izquierda.
        caja = (540, 80, 640, 320)
        frame.fill(0)
        frame[80:320,540:640] = (30,70,180)
        puntuacion = modelo.distancia(recortar(frame, caja))
        indice, motivo = resolver([puntuacion], .45, .08)
        self.assertEqual(indice, 0)
        for n in range(3):
            distancia.actualizar(caja, 640, 480, 3.5+n*.1, 'g')
        snapshot.update(frame_id='v:3', candidato_identidad=indice, cajas=[caja],
                        distancias=[puntuacion], motivo=motivo, distancia=distancia.estado())
        c.observar(observacion(snapshot, 'v', NS, 'g'), NS, 0)
        puente.recibir(c.evaluar(NS, 0), NS, 0)
        puente.tick(NS, 0)
        self.assertEqual((link.state['left'], link.state['right']), (600, 0))

        snapshot.update(frame_id='v:4', candidato_identidad=None, cajas=[], motivo='ausencia')
        snapshot['estado']['estado'] = 'perdido'
        c.observar(observacion(snapshot, 'v', NS, 'g'), NS, 0)
        puente.recibir(c.evaluar(NS, 0), NS, 0)
        puente.tick(NS, 0)
        self.assertFalse(link.state['armed'])
        self.assertEqual((link.state['left'], link.state['right']), (0, 0))


if __name__=='__main__':unittest.main()
