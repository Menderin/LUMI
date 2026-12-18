"""Supervisor de intenciones visuales. Sin ROS, serie ni actuacion."""
import math

from .direccion_simulada import DireccionSimulada


class SupervisorVisual:
    def __init__(self, max_edad_s=.35):
        if not math.isfinite(max_edad_s) or max_edad_s <= 0:
            raise ValueError("Caducidad debe ser positiva y finita")
        self.max_edad_s = max_edad_s
        self.direccion = DireccionSimulada()
        self.observacion = None
        self.recibida = None
        self.ultima = {}
        self.motivo = "sin_observaciones"
        self.identidad_sesion = None

    def recibir(self, dato, ahora_ns, monotonic_s):
        """Validar datos externos; una entrada invalida inhibe la intencion."""
        self.observacion = None
        try:
            if dato.get("v") != 1 or dato.get("metodo") != "histograma":
                raise ValueError("contrato_invalido")
            sesion, secuencia, captura = dato["sesion"], dato["secuencia"], dato["captura_unix_ns"]
            if not isinstance(sesion, str) or not sesion or len(sesion) > 128:
                raise ValueError("sesion_invalida")
            if type(secuencia) is not int or secuencia < 1 or type(captura) is not int:
                raise ValueError("contadores_invalidos")
            if not 0 <= (ahora_ns-captura)/1e9 < self.max_edad_s:
                raise ValueError("observacion_caducada")
            if secuencia <= self.ultima.get(sesion, 0):
                raise ValueError("secuencia_repetida")
            self.ultima[sesion] = secuencia
            if type(dato["identidad_valida"]) is not bool:
                raise ValueError("validez_invalida")
            if not isinstance(dato["estado"], str):
                raise ValueError("estado_invalido")
            x = dato.get("x_normalizada")
            if dato["identidad_valida"]:
                if type(x) not in (int, float) or not math.isfinite(x) or not 0 <= x <= 1:
                    raise ValueError("posicion_invalida")
                if not isinstance(dato.get("galeria"), str) or not dato["galeria"]:
                    raise ValueError("sin_galeria")
            identidad_sesion = (sesion, dato.get("galeria"))
            if identidad_sesion != self.identidad_sesion:
                self.direccion.actualizar(None, 1)
                self.identidad_sesion = identidad_sesion
            self.observacion, self.recibida = dict(dato), monotonic_s
            self.motivo = "observacion_recibida"
        except (AttributeError, KeyError, TypeError, ValueError) as error:
            self.motivo = str(error)
            self.direccion.actualizar(None, 1)
            return False
        return True

    def evaluar(self, ahora_ns, monotonic_s):
        d = self.observacion
        motivo = self.motivo
        if d is not None:
            edad = (ahora_ns-d["captura_unix_ns"])/1e9
            if not 0 <= edad < self.max_edad_s or not 0 <= monotonic_s-self.recibida < self.max_edad_s:
                motivo = "observacion_caducada"
            elif not d["identidad_valida"]:
                motivo = d.get("motivo", "sin_objetivo")
            elif d["estado"] != "siguiendo":
                motivo = "esperando_inicio_o_reanudacion"
            else:
                x = d["x_normalizada"]
                direccion = self.direccion.actualizar((x, 0, x, 1), 1)
                return {**direccion, "v": 1, "simulacion": True,
                        "movimiento_habilitado": False, "motivo": "objetivo_valido",
                        "sesion": d["sesion"], "secuencia": d["secuencia"],
                        "edad_ms": round(edad*1000, 1), "linear_x": 0.0,
                        "angular_z": {"izquierda": .3, "derecha": -.3, "centro": 0.0}[direccion["zona"]]}
        direccion = self.direccion.actualizar(None, 1)
        return {**direccion, "v": 1, "simulacion": True,
                "movimiento_habilitado": False, "motivo": motivo,
                "sesion": d["sesion"] if d else None,
                "secuencia": d["secuencia"] if d else None,
                "linear_x": 0.0, "angular_z": 0.0}
