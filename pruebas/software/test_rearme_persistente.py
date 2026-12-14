"""Ciclo de mando con ACK diferido, telemetria por copia y watchdog simulado."""
import unittest
import uuid

from software.control.control_operativo import ControlOperativo
from software.comunicacion.protocolo_l2 import BaseSimulada
from software.comunicacion.puente_operativo import PuenteL2

NS=10_000_000_000


def obs(n,t,modo='espera'):
    return dict(v=1,metodo='histograma',sesion='vision',secuencia=n,
        captura_unix_ns=NS+round(t*1e9),galeria=None,identidad_valida=False,estado=modo)


def pedir(c,accion,t=0,**extra):
    return c.solicitar(dict(id=uuid.uuid4().hex,accion=accion,sesion_control=c.sesion,
        emitido_unix_ns=NS+round(t*1e9),**extra),NS+round(t*1e9),t)


class FirmwareDiferido:
    def __init__(self):
        self.state=dict(BaseSimulada().poll());self.queue=[];self.seq=0;self.now=0;self.deadline=0
    def advance(self,t):
        self.now=t
        if self.state['armed'] and t>=self.deadline:
            self.state.update(armed=False,left=0,right=0,fault='caducidad')
        for seq,modo,i,d,deadline in self.queue:
            self.state['seq']=seq
            if modo==0:self.state.update(armed=False,left=0,right=0,fault='parada')
            elif modo==1:self.state.update(armed=True,left=0,right=0,fault='none');self.deadline=deadline
            elif self.state['armed']:
                self.state.update(left=i,right=d,fault='none');self.deadline=deadline
        self.queue=[];self.state['uptime_ms']=round(t*1000)
    def poll(self):return dict(self.state)
    def fresh(self):return True
    def send(self,modo,left=0,right=0):
        self.seq+=1;self.queue.append((self.seq,modo,left,right,self.now+.18));return self.seq


class RearmePersistenteTests(unittest.TestCase):
    def test_no_acepta_armed_de_otro_rearme(self):
        c=ControlOperativo('seco');c.observar(obs(1,0),NS,0);c.feedback(BaseSimulada().poll(),0)
        pedir(c,'modo',modo='manual');pedir(c,'habilitar')
        token=c.rearme_id
        c.feedback({**c.base,'armed':True,'rearme_id':'anterior','rearme_confirmado':True},.02)
        self.assertFalse(c.rearme_visto)
        c.feedback({**c.base,'armed':False},.04)
        self.assertTrue(c.habilitado)
        pedir(c,'manual',.04,gesto='g',seq=1,rearme_id=token,izquierda=600,derecha=600)
        self.assertEqual(c.evaluar(NS+40_000_000,.04)['izquierda'],0)
        c.feedback({**c.base,'armed':True,'rearme_id':token,'rearme_confirmado':True},.05)
        self.assertTrue(c.rearme_visto)
        self.assertEqual(c.evaluar(NS+50_000_000,.05)['izquierda'],600)

    def test_habilitar_pulsacion_unica_cinco_segundos_y_soltar_no_desarma(self):
        c=ControlOperativo('seco');link=FirmwareDiferido();b=PuenteL2(link,'seco')
        seq_g=0;token=None;vistos=[]
        for n in range(1,141):
            t=n*.05;ns=NS+round(t*1e9);link.advance(t)
            estado=b.tick(ns,t)
            if estado:c.feedback(estado,t)
            c.observar(obs(n,t),ns,t)
            if n==2:
                self.assertTrue(pedir(c,'modo',t,modo='manual')['ok'])
                self.assertTrue(pedir(c,'habilitar',t)['ok']);token=c.rearme_id
            if 104<=n<=112:
                seq_g+=1
                self.assertTrue(pedir(c,'manual',t,gesto='g',seq=seq_g,rearme_id=token,
                    izquierda=600,derecha=-600)['ok'])
            if n==113:
                seq_g+=1
                self.assertTrue(pedir(c,'manual',t,gesto='g',seq=seq_g,rearme_id=token,
                    izquierda=0,derecha=0)['ok'])
            cmd=c.evaluar(ns,t);b.recibir(cmd,ns,t)
            if n>=7:
                self.assertTrue(c.habilitado,c.motivo)
                self.assertTrue(link.state['armed'],link.state['fault'])
                self.assertEqual(c.rearme_id,token)
            vistos.append((link.state['left'],link.state['right']))
        self.assertIn((600,-600),vistos)
        self.assertEqual(vistos[-1],(0,0))
        self.assertTrue(c.rearme_visto)
        self.assertEqual(link.state['applied_left'],0)
        self.assertEqual(link.state['applied_right'],0)

    def test_detener_bloquea_manual_y_seguimiento(self):
        for modo in ('manual','seguimiento'):
            c=ControlOperativo('seco');o=obs(1,0,'siguiendo')
            o.update(identidad_valida=True,x_normalizada=.5,distancia_m_valida=True,
                distancia_m=2.,distancia_instantanea_m=2.,distancia_validada=True)
            c.observar(o,NS,0);c.feedback(BaseSimulada().poll(),0)
            pedir(c,'modo',modo=modo);self.assertTrue(pedir(c,'habilitar')['ok'])
            c.feedback({**c.base,'armed':True,'rearme_id':c.rearme_id,'rearme_confirmado':True},0)
            pedir(c,'parar',origen='boton_detener')
            for n in range(2,12):
                t=n*.05;ns=NS+round(t*1e9)
                c.observar({**o,'secuencia':n,'captura_unix_ns':ns},ns,t)
                cmd=c.evaluar(ns,t)
                self.assertFalse(cmd['habilitar']);self.assertEqual((cmd['izquierda'],cmd['derecha']),(0,0))
            self.assertEqual(c.motivo_desarme,'boton_detener')

    def test_causa_original_no_se_pierde_con_stop_posterior(self):
        c=ControlOperativo('seco');c.observar(obs(1,0),NS,0);c.feedback(BaseSimulada().poll(),0)
        pedir(c,'modo',modo='manual');pedir(c,'habilitar')
        c.feedback({**c.base,'armed':True,'rearme_id':c.rearme_id,'rearme_confirmado':True},0)
        c.parar('camara_caducada')
        pedir(c,'parar',origen='error_estado_app')
        self.assertEqual(c.motivo,'error_estado_app')
        self.assertEqual(c.estado(0)['motivo_desarme'],'camara_caducada')

    def test_reabrir_mismo_modo_no_cancela_rearme(self):
        c=ControlOperativo('seco');c.observar(obs(1,0),NS,0);c.feedback(BaseSimulada().poll(),0)
        pedir(c,'modo',modo='manual');pedir(c,'habilitar');token=c.rearme_id
        c.feedback({**c.base,'armed':True,'rearme_id':token,'rearme_confirmado':True},0)
        pedir(c,'modo',modo='manual')
        self.assertTrue(c.habilitado);self.assertEqual(c.rearme_id,token)
        self.assertTrue(c.rearme_visto)


if __name__=='__main__':unittest.main()
