import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from software.control.supervision_visual import SupervisorVisual
from software.comunicacion.vision_ros import observacion
from software.percepcion.servidor_movil import BancoVision


NOW = 1_000_000_000


def dato(**cambios):
    d = dict(v=1, metodo="histograma", sesion="s", secuencia=1,
             captura_unix_ns=NOW, galeria="g", identidad_valida=True,
             estado="siguiendo", x_normalizada=.2, motivo="aceptado")
    return {**d, **cambios}


class SupervisionVisualTests(unittest.TestCase):
    def test_sin_datos_parada_y_nunca_avance(self):
        s = SupervisorVisual()
        self.assertEqual(s.evaluar(NOW, 0)["angular_z"], 0)
        for i,x in enumerate((.2,.5,.8),1):
            self.assertTrue(s.recibir(dato(secuencia=i,x_normalizada=x), NOW, 0))
            d = s.evaluar(NOW, 0)
            self.assertEqual(d["linear_x"], 0)
            self.assertFalse(d["movimiento_habilitado"])
            self.assertEqual(d["angular_z"], (.3,0,-.3)[i-1])

    def test_perdida_y_listo_no_autorizan_intencion(self):
        for cambios in (dict(identidad_valida=False,motivo="ambiguo"),
                        dict(estado="listo"),dict(estado="perdido")):
            s = SupervisorVisual()
            s.recibir(dato(**cambios), NOW, 0)
            self.assertEqual(s.evaluar(NOW, 0)["angular_z"], 0)

    def test_no_renueva_imagen_al_repetir_timer_o_reloj(self):
        s = SupervisorVisual()
        s.recibir(dato(), NOW, 0)
        self.assertEqual(s.evaluar(NOW+400_000_000, .4)["motivo"], "observacion_caducada")
        self.assertEqual(s.evaluar(NOW, .4)["angular_z"], 0)
        self.assertEqual(s.evaluar(NOW-1, .1)["angular_z"], 0)

    def test_replay_futuro_no_finito_y_json_invalido_paran(self):
        for d in (None, [], {}, dato(x_normalizada=float('nan')), dato(x_normalizada=True),
                  dato(captura_unix_ns=NOW+1), dato(identidad_valida="true")):
            s = SupervisorVisual()
            s.recibir(dato(), NOW, 0)
            self.assertFalse(s.recibir(d, NOW, .01))
            self.assertEqual(s.evaluar(NOW,.01)["angular_z"], 0)
        s = SupervisorVisual()
        s.recibir(dato(), NOW, 0)
        self.assertFalse(s.recibir(dato(), NOW, .1))

    def test_histeresis_y_reinicio_tras_perdida(self):
        s = SupervisorVisual()
        for i,x in enumerate((.36,.4,.44),1):
            s.recibir(dato(secuencia=i,x_normalizada=x),NOW,0)
            self.assertEqual(s.evaluar(NOW,0)["zona"],("izquierda","izquierda","centro")[i-1])
        s.recibir(dato(secuencia=4,identidad_valida=False),NOW,0)
        self.assertEqual(s.evaluar(NOW,0)["zona"],"detenido")

    def test_adaptador_conserva_marca_captura_y_distancia_no_metrica(self):
        snap = dict(objetivo=None,candidato_identidad=0,cajas=[(10,0,30,40)],
                    frame_id="s:1",ancho=100,distancias=[.2],motivo="aceptado",
                    estado=dict(metodo="histograma",estado="perdido"))
        o = observacion(snap,"s",NOW,"g")
        self.assertEqual(o["captura_unix_ns"],NOW)
        self.assertEqual(o["x_normalizada"],.2)
        self.assertTrue(o["identidad_valida"])
        self.assertFalse(o["distancia_m_valida"])
        s = SupervisorVisual()
        s.recibir(o,NOW,0)
        self.assertEqual(s.evaluar(NOW,0)["angular_z"],0)

    def test_ros_reencuentro_manual_con_tres_coincidencias(self):
        args = SimpleNamespace(ros_simulacion=True, metodo="histograma",umbral=.45,margen=.08)
        with tempfile.TemporaryDirectory() as ruta:
            b = BancoVision(args,Path(ruta))
            b.identificador = SimpleNamespace(distancia=lambda crop: .1)
            b.sesion.registro.estado = "siguiendo"
            frame = np.zeros((100,100,3),np.uint8)
            caja = [(10,10,60,90)]
            b.procesar(frame,caja,1)
            b.procesar(frame,[],1.1)
            self.assertEqual(b.sesion.registro.estado,"perdido")
            for t in (1.2,1.3):
                b.procesar(frame,caja,t)
            with self.assertRaisesRegex(ValueError,"tres coincidencias"):
                b.accion({"accion":"reanudar"},1.31)
            b.procesar(frame,caja,1.4)
            self.assertEqual(b.sesion.registro.estado,"perdido")
            b.accion({"accion":"reanudar"},1.41)
            self.assertEqual(b.sesion.registro.estado,"siguiendo")
            b.procesar(frame,[],1.5)
            for t in (1.6,1.7):
                b.procesar(frame,caja,t)
            b.procesar(frame,caja,2.1)  # Hueco de captura: no conservar racha.
            self.assertEqual(b.sesion.coincidencias_reencuentro,1)

    def test_publicacion_usa_una_captura_y_no_importa_ros_sin_opcion(self):
        args = SimpleNamespace(ros_simulacion=True, metodo="histograma",umbral=.45,margen=.08)
        with tempfile.TemporaryDirectory() as ruta:
            b = BancoVision(args,Path(ruta))
            recibidas = []
            b.publicador_ros = SimpleNamespace(publicar=recibidas.append)
            b.procesar(np.zeros((100,100,3),np.uint8),[],1,captura_ns=NOW)
            self.assertEqual(len(recibidas),1)
            self.assertEqual(recibidas[0]["captura_unix_ns"],NOW)
            self.assertFalse(recibidas[0]["identidad_valida"])


if __name__ == "__main__":
    unittest.main()
