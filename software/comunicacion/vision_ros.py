"""Adaptador optativo de observaciones; nunca publica ordenes de base."""
import json


def observacion(snapshot, sesion, captura_ns, galeria):
    candidato = snapshot.get("candidato_identidad", snapshot.get("objetivo"))
    cajas = snapshot["cajas"]
    valida = type(candidato) is int and 0 <= candidato < len(cajas)
    caja = cajas[candidato] if valida else None
    distancia = snapshot.get("distancia", {})
    return {"v": 1, "sesion": sesion, "frame_id": snapshot["frame_id"],
            "secuencia": int(snapshot["frame_id"].rsplit(":", 1)[1]),
            "captura_unix_ns": captura_ns, "galeria": galeria,
            "metodo": snapshot["estado"]["metodo"],
            "estado": snapshot["estado"]["estado"],
            "identidad_valida": valida, "caja": caja,
            "x_normalizada": (caja[0]+caja[2])/(2*snapshot["ancho"]) if valida else None,
            "distancia_histograma": float(snapshot["distancias"][candidato]) if valida else None,
            "motivo": snapshot["motivo"], "distancia_m": None,
            "distancia_m_valida": False, "movimiento_habilitado": False,
            **{k:distancia[k] for k in ("distancia_m","distancia_instantanea_m","distancia_m_valida",
                                      "distancia_validada","calibracion_id","calibrando","motivo_distancia","recorte_lateral","fuente_distancia","marker_id","reproyeccion_px","aruco_proximidad") if k in distancia}}


class PublicadorVision:
    def __init__(self):
        try:
            import rclpy
            from rclpy.context import Context
            from rclpy.qos import QoSProfile, DurabilityPolicy
            from std_msgs.msg import String
        except ImportError as error:
            raise RuntimeError("ROS no disponible: carga Jazzy y comprueba rclpy en el venv") from error
        self.rclpy, self.String = rclpy, String
        self.context = Context()
        rclpy.init(args=[], context=self.context)
        self.node = rclpy.create_node("lumi_vision", context=self.context)
        qos = QoSProfile(depth=1, durability=DurabilityPolicy.VOLATILE)
        self.pub = self.node.create_publisher(String, "/percepcion/objetivo", qos)
        self.estado = self.node.create_publisher(String, "/percepcion/estado", qos)

    def publicar(self, dato):
        self.pub.publish(self.String(data=json.dumps(dato, allow_nan=False)))
        self.estado.publish(self.String(data=json.dumps({
            "v": 1, "sesion": dato["sesion"], "estado": dato["estado"],
            "captura_unix_ns": dato["captura_unix_ns"], "movimiento_habilitado": False})))

    def close(self):
        self.node.destroy_node()
        self.rclpy.try_shutdown(context=self.context)
