"""Supervisor ROS de simulacion: no conecta a la ESP ni publica /base/cmd_vel."""
import argparse
import json
import time
from datetime import datetime
from pathlib import Path

from .supervision_visual import SupervisorVisual


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-edad", type=float, default=.35, help="Caducidad de observacion en segundos")
    parser.add_argument("--salida", type=Path, help="Carpeta nueva para decisiones-simuladas.jsonl")
    args = parser.parse_args()
    supervisor = SupervisorVisual(args.max_edad)
    try:
        import rclpy
        from rclpy.qos import QoSProfile, DurabilityPolicy
        from std_msgs.msg import String
        from geometry_msgs.msg import TwistStamped
    except ImportError:
        parser.exit(1, "Carga /opt/ros/jazzy/setup.bash y activa el entorno compatible con rclpy.\n")
    ruta = args.salida or (Path(__file__).resolve().parents[2]/"datos/procesados"/
                           datetime.now().strftime("ros-simulacion-%Y%m%d-%H%M%S-%f"))
    ruta.mkdir(parents=True, exist_ok=False)
    rclpy.init(args=[])
    node = rclpy.create_node("lumi_supervisor_simulado")
    qos = QoSProfile(depth=1, durability=DurabilityPolicy.VOLATILE)
    pub = node.create_publisher(String, "/simulacion/seguimiento", qos)
    velocidades = node.create_publisher(TwistStamped, "/simulacion/cmd_vel", qos)
    previo = None
    with (ruta/"decisiones-simuladas.jsonl").open("w", encoding="utf-8") as log:
        def recibir(msg):
            try:
                dato = json.loads(msg.data) if len(msg.data) < 16384 else None
            except (ValueError, TypeError):
                dato = None
            supervisor.recibir(dato, time.time_ns(), time.monotonic())

        def tick():
            nonlocal previo
            dato = supervisor.evaluar(time.time_ns(), time.monotonic())
            dato["decision_unix_ns"] = time.time_ns()
            pub.publish(String(data=json.dumps(dato, allow_nan=False)))
            twist = TwistStamped()
            twist.header.stamp = node.get_clock().now().to_msg()
            twist.header.frame_id = "base_link"
            twist.twist.linear.x, twist.twist.angular.z = dato["linear_x"], dato["angular_z"]
            velocidades.publish(twist)
            log.write(json.dumps(dato, allow_nan=False)+"\n")
            log.flush()
            cambio = (dato["intencion"], dato["motivo"])
            if cambio != previo:
                node.get_logger().info(f'{dato["intencion"]} — {dato["motivo"]}')
                previo = cambio

        node.create_subscription(String, "/percepcion/objetivo", recibir, qos)
        node.create_timer(.05, tick)
        print(f"Solo simulacion, sin ESP. Registro: {ruta}", flush=True)
        try:
            rclpy.spin(node)
        except KeyboardInterrupt:
            pass
        finally:
            node.destroy_node()
            rclpy.try_shutdown()


if __name__ == "__main__":
    main()
