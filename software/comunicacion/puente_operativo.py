"""ROS /base/consigna -> USB L2; perfiles separados del banco L1."""
import argparse
import json
import time
from pathlib import Path
from datetime import datetime

from .protocolo_l2 import LinkL2, BaseSimulada


class PuenteL2:
    def __init__(self, link, perfil='seco'):
        self.link, self.perfil = link, perfil
        self.command = None
        self.received = -1e9
        self.sesion = None
        self.retired = set()
        self.seq = 0
        self.arm_id = None
        self.arm_seq = None
        self.arm_at = -1e9
        self.blocked = set()
        self.fault = 'arranque'

    def detener(self, motivo):
        if self.arm_id: self.blocked.add(self.arm_id)
        self.arm_id=self.arm_seq=None
        self.command=None
        self.fault=motivo
        if self.link.fresh(): self.link.send(0)

    def recibir(self, d, ahora_ns, ahora):
        from software.control.control_operativo import entero
        try:
            if not isinstance(d,dict) or d.get('v')!=2:
                raise ValueError('contrato_base')
            sesion,seq=d.get('sesion'),d.get('secuencia')
            if not isinstance(sesion,str) or not sesion or sesion in self.retired or not entero(seq,1,2**63-1):
                raise ValueError('sesion_base')
            if not entero(d.get('emitido_unix_ns'),1,2**63-1) or not 0 <= (ahora_ns-d['emitido_unix_ns'])/1e9 < .15:
                raise ValueError('consigna_caducada')
            if sesion != self.sesion:
                if self.sesion: self.retired.add(self.sesion)
                self.detener('nuevo_supervisor'); self.sesion=sesion; self.seq=0
            if seq<=self.seq: raise ValueError('secuencia_base')
            self.seq=seq
            if type(d.get('habilitar')) is not bool:
                raise ValueError('habilitacion_base')
            for k in ('izquierda','derecha'):
                if not entero(d.get(k),-1000,1000): raise ValueError('duty_base')
            if d['habilitar'] and (not isinstance(d.get('rearme_id'),str) or not d['rearme_id']):
                raise ValueError('sin_rearme_id')
            self.command=dict(d); self.received=ahora
        except (ValueError,TypeError,KeyError) as e:
            self.detener(str(e))

    def tick(self, ahora_ns, ahora):
        state=self.link.poll()
        if state is None or not self.link.fresh():
            self.detener('telemetria_caducada')
            return None
        if (self.perfil=='potencia') == state['dry_run']:
            self.detener('perfil_firmware_incompatible')
        c=self.command
        if c is None or not 0 <= ahora-self.received < .15 or not 0 <= (ahora_ns-c['emitido_unix_ns'])/1e9 < .15:
            self.detener('supervisor_caducado')
        elif not c['habilitar']:
            self.detener('supervisor_detenido')
        elif c['rearme_id'] in self.blocked:
            self.fault='requiere_nuevo_rearme'
            self.link.send(0)
        elif c['rearme_id'] != self.arm_id:
            if self.arm_id: self.blocked.add(self.arm_id)
            self.link.send(0)
            self.arm_id=c['rearme_id']
            self.arm_seq=self.link.send(1)
            self.arm_at=ahora
            self.fault='esperando_rearme'
        elif self.arm_seq is not None:
            if state['seq'] >= self.arm_seq:
                self.arm_seq=None
                if not state['armed']: self.detener('rearme_rechazado')
                else:
                    # Renovar con cero al confirmar, sin dejar un ciclo vacio de vigencia.
                    self.link.send(2,0,0); self.fault='none'
            elif ahora-self.arm_at>=.25:
                self.detener('rearme_sin_ack')
        elif not state['armed']:
            self.detener('desarmado_por_esp')
        else:
            i,r=c['izquierda'],c['derecha']
            if max(abs(i),abs(r)) > state['max_duty']:
                self.detener('limite_firmware')
            else:
                self.link.send(2,i,r); self.fault='none'
        return {**state,'bridge_fault':self.fault,'rearme_id':self.arm_id,
                'rearme_confirmado':bool(self.arm_id and self.arm_seq is None and state['armed']
                                          and self.fault == 'none')}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--puerto',default='/dev/ttyACM0')
    p.add_argument('--perfil',choices=('simulacion','seco','potencia'),default='simulacion')
    args=p.parse_args()
    import rclpy
    from std_msgs.msg import String
    from rclpy.qos import QoSProfile
    rclpy.init(args=[])
    node=rclpy.create_node('lumi_puente_serie_l2')
    link=BaseSimulada() if args.perfil=='simulacion' else LinkL2(args.puerto)
    if args.perfil=='simulacion':link.state['max_duty']=1000
    bridge=PuenteL2(link,args.perfil)
    pub=node.create_publisher(String,'/base/estado',QoSProfile(depth=1))
    ruta=Path(__file__).resolve().parents[2]/'datos/procesados'/datetime.now().strftime('base-l2-%Y%m%d-%H%M%S-%f')
    ruta.mkdir(parents=True)
    failed=False
    with (ruta/'telemetria.jsonl').open('w',encoding='utf-8') as log:
        def receive(msg):
            try: d=json.loads(msg.data) if len(msg.data)<8192 else None
            except ValueError: d=None
            bridge.recibir(d,time.time_ns(),time.monotonic())
        def tick():
            nonlocal failed
            if failed: return
            try:
                state=bridge.tick(time.time_ns(),time.monotonic())
                if state:
                    state['recibido_unix_ns']=time.time_ns()
                    pub.publish(String(data=json.dumps(state)))
                    log.write(json.dumps(state)+'\n'); log.flush()
            except Exception as error:
                failed=True
                try: bridge.detener('fallo_enlace')
                except Exception: pass
                node.get_logger().error(f'Enlace detenido: {error}. Reiniciar puente y rearmar.')
        node.create_subscription(String,'/base/consigna',receive,QoSProfile(depth=1))
        node.create_timer(.05,tick)
        try: rclpy.spin(node)
        except KeyboardInterrupt: pass
        finally:
            link.close(); node.destroy_node(); rclpy.try_shutdown()


if __name__=='__main__': main()
