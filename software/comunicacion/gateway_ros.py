"""Gateway HTTP/ROS del proceso de vision. STOP no espera al hilo de camara."""
import json
import threading
import time
import uuid
from .vision_ros import PublicadorVision


class GatewayOperativo(PublicadorVision):
    def __init__(self):
        super().__init__()
        from rclpy.qos import QoSProfile
        from rclpy.executors import SingleThreadedExecutor
        self.guard=threading.Condition()
        self.control=None
        self.control_t=-1e9
        self.pending={}
        self.requests=self.node.create_publisher(self.String,'/control/solicitud',QoSProfile(depth=10))
        self.stops=self.node.create_publisher(self.String,'/control/parar',QoSProfile(depth=1))
        def estado(msg):
            try: d=json.loads(msg.data)
            except ValueError: return
            if not isinstance(d,dict): return
            with self.guard:
                self.control=d; self.control_t=time.monotonic(); self.guard.notify_all()
        def resultado(msg):
            try: d=json.loads(msg.data)
            except ValueError: return
            if not isinstance(d,dict): return
            with self.guard:
                if d.get('id') in self.pending:
                    self.pending[d['id']]=d; self.guard.notify_all()
        self.node.create_subscription(self.String,'/control/estado',estado,QoSProfile(depth=1))
        self.node.create_subscription(self.String,'/control/respuesta',resultado,QoSProfile(depth=10))
        self.executor=SingleThreadedExecutor(context=self.context)
        self.executor.add_node(self.node)
        self.thread=threading.Thread(target=self.executor.spin,daemon=True)
        self.thread.start()

    def estado_control(self):
        with self.guard:
            if self.control is None or time.monotonic()-self.control_t>=.5:
                return dict(disponible=False,modo='detenido',habilitado=False,
                            movimiento_habilitado=False,motivo='supervisor_no_disponible')
            return {**self.control,'disponible':True}

    def solicitar(self, datos, timeout=.7):
        if not isinstance(datos,dict): raise ValueError('Se requiere objeto JSON')
        estado=self.estado_control()
        d=dict(datos)
        d.setdefault('id',uuid.uuid4().hex)
        d.setdefault('sesion_control',estado.get('sesion_control'))
        d['emitido_unix_ns']=time.time_ns()
        if not isinstance(d['id'],str) or len(d['id'])>128:
            raise ValueError('ID invalido')
        if not estado['disponible'] and d.get('accion')!='parar':
            raise RuntimeError('Supervisor ROS no disponible')
        id_=d['id']
        with self.guard:
            if len(self.pending)>=16: raise RuntimeError('Control ocupado')
            self.pending[id_]=None
            try:
                pub=self.stops if d.get('accion')=='parar' else self.requests
                pub.publish(self.String(data=json.dumps(d,allow_nan=False)))
                fin=time.monotonic()+timeout
                while self.pending[id_] is None and time.monotonic()<fin:
                    self.guard.wait(max(0,fin-time.monotonic()))
                result=self.pending[id_]
                if result is None: raise RuntimeError('Sin confirmacion del supervisor; no reenviar gesto antiguo')
                if not result.get('ok'): raise ValueError(result.get('error','Orden rechazada'))
                return {**result,'control':self.estado_control()}
            finally:
                self.pending.pop(id_,None)

    def _detenido_confirmado(self):
        e=self.estado_control(); b=e.get('base')
        return bool(e.get('disponible') and e.get('habilitado') is False and
                    e.get('modo')=='detenido' and b and b.get('armed') is False and
                    b.get('applied_left')==0 and b.get('applied_right')==0)

    def detener_y_confirmar(self):
        # No repetir STOP si el estado ROS vigente ya acredita reposo de la base.
        if self._detenido_confirmado():
            return
        inicio=time.monotonic()
        error=None
        try:
            self.solicitar({'accion':'parar','origen':'enrolamiento'})
        except RuntimeError as exc:
            # Un ACK perdido no anula el estado posterior de parada confirmada.
            error=exc
        fin=time.monotonic()+.7
        with self.guard:
            while time.monotonic()<fin:
                if self.control_t >= inicio and self._detenido_confirmado():
                    return
                self.guard.wait(.05)
        raise RuntimeError('No se confirmo parada en ROS/ESP; revisar /control/estado y USB'
                           + (': '+str(error) if error else ''))

    def close(self):
        try: self.solicitar({'accion':'parar'},timeout=.2)
        except (ValueError,RuntimeError): pass
        self.executor.shutdown(timeout_sec=1)
        self.thread.join(timeout=1)
        super().close()
