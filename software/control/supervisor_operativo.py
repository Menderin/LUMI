"""Nodo de autoridad de mando, separado del supervisor de simulacion historico."""
import argparse
import json
import time
from datetime import datetime
from pathlib import Path
from .control_operativo import ControlOperativo


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--perfil',choices=('simulacion','seco','potencia'),default='simulacion')
    p.add_argument('--limite',type=int,default=600)
    p.add_argument('--retroceso-aruco',action='store_true',help='Ensayo optativo: retroceso por debajo de1,2m, maximo2s al60 por ciento')
    p.add_argument('--ensayo-elevado',action='store_true',help='Solo ruedas elevadas: permite ensayar tras calibrar, sin aprobar validacion en suelo')
    args=p.parse_args()
    if args.ensayo_elevado and args.perfil!='potencia':p.error('Ensayo elevado requiere --perfil potencia')
    control=ControlOperativo(args.perfil,args.limite,ensayo_elevado=args.ensayo_elevado,retroceso_aruco=args.retroceso_aruco)
    import rclpy
    from std_msgs.msg import String
    from rclpy.qos import QoSProfile
    rclpy.init(args=[])
    node=rclpy.create_node('lumi_supervisor')
    pub=node.create_publisher(String,'/base/consigna',QoSProfile(depth=1))
    statepub=node.create_publisher(String,'/control/estado',QoSProfile(depth=1))
    respuestas=node.create_publisher(String,'/control/respuesta',QoSProfile(depth=10))
    ruta=Path(__file__).resolve().parents[2]/'datos/procesados'/datetime.now().strftime('control-%Y%m%d-%H%M%S-%f')
    ruta.mkdir(parents=True)
    def parse(msg):
        try: return json.loads(msg.data) if len(msg.data)<16384 else None
        except ValueError: return None
    def observar(msg): control.observar(parse(msg),time.time_ns(),time.monotonic())
    def feedback(msg):
        try: control.feedback(parse(msg),time.monotonic())
        except (ValueError,TypeError): control.parar('telemetria_invalida')
    def solicitud(msg):
        d=parse(msg)
        if not isinstance(d,dict): return
        res=control.solicitar(d,time.time_ns(),time.monotonic())
        respuestas.publish(String(data=json.dumps(res)))
    def stop(msg):
        d=parse(msg)
        if not isinstance(d,dict): return
        d['accion']='parar'
        res=control.solicitar(d,time.time_ns(),time.monotonic())
        respuestas.publish(String(data=json.dumps(res)))
    node.create_subscription(String,'/percepcion/objetivo',observar,QoSProfile(depth=1))
    node.create_subscription(String,'/base/estado',feedback,QoSProfile(depth=1))
    node.create_subscription(String,'/control/solicitud',solicitud,QoSProfile(depth=10))
    node.create_subscription(String,'/control/parar',stop,QoSProfile(depth=1))
    anterior=None
    with (ruta/'decisiones.jsonl').open('w',encoding='utf-8') as log:
        def tick():
            nonlocal anterior
            cmd=control.evaluar(time.time_ns(),time.monotonic())
            state=control.estado(time.monotonic())
            pub.publish(String(data=json.dumps(cmd)))
            statepub.publish(String(data=json.dumps(state)))
            log.write(json.dumps({'consigna':cmd,'estado':state})+'\n'); log.flush()
            clave=(state['modo'],state['habilitado'],state['motivo'])
            if clave!=anterior: node.get_logger().info(str(clave)); anterior=clave
        node.create_timer(.05,tick)
        try: rclpy.spin(node)
        except KeyboardInterrupt: pass
        finally:
            control.parar('cierre'); tick()
            node.destroy_node(); rclpy.try_shutdown()


if __name__=='__main__': main()
