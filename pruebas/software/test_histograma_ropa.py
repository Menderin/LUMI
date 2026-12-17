import tempfile
import unittest
from pathlib import Path
import cv2
import numpy as np
from software.percepcion.histograma_ropa import HistogramaRopa
from software.percepcion.experimentos import Identificador,guardar_representacion


class RopaTests(unittest.TestCase):
    def color_hsv(self,h,s,v):
        hsv=np.full((320,180,3),(h,s,v),np.uint8)
        return cv2.cvtColor(hsv,cv2.COLOR_HSV2BGR)

    def test_neutros_no_dependen_de_tono_y_distinguen_claro_oscuro(self):
        for valor,saturacion in [(40,130),(130,10),(240,10)]:
            a=self.color_hsv(5,saturacion,valor)
            b=self.color_hsv(100,saturacion,valor)
            modelo=HistogramaRopa([a])
            self.assertLess(modelo.distancia(b),.01)
            otro=self.color_hsv(50,10,240 if valor<100 else 40)
            self.assertGreater(modelo.distancia(otro),.8)

    def test_mascara_elimina_patron_y_normaliza_solo_ropa(self):
        imagen=np.full((320,180,3),(30,60,180),np.uint8)
        imagen[100:160,60:120]=255
        marcador=cv2.aruco.generateImageMarker(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50),0,40)
        imagen[110:150,70:110]=cv2.cvtColor(marcador,cv2.COLOR_GRAY2BGR)
        modelo=HistogramaRopa([imagen])
        mascara=modelo.mascara(imagen)
        self.assertEqual(int(mascara[130,90]),0)
        self.assertEqual(int(mascara[200,90]),255)
        vector=modelo.vector(imagen)
        self.assertAlmostEqual(float(vector.sum()),1.,places=5)
        alterada=imagen.copy()
        alterada[120:140,80:100]=[0,255,0]
        # Mantener la máscara conocida verifica que sus píxeles no aportan descriptor.
        original=modelo.mascara
        modelo.mascara=lambda im:mascara
        np.testing.assert_array_equal(modelo.vector(imagen),modelo.vector(alterada))
        modelo.mascara=original
        with tempfile.TemporaryDirectory() as tmp:
            guardar_representacion(modelo,Path(tmp)/'modelo.npz')
            self.assertTrue((Path(tmp)/'modelo.npz').exists())

    def test_aprobar_galeria_ropa_en_gateway(self):
        from types import SimpleNamespace
        from software.percepcion.servidor_movil import BancoVision
        with tempfile.TemporaryDirectory() as tmp:
            args=SimpleNamespace(ros_operativo=True,perfil_histograma='ropa',
                                 metodo='histograma',umbral=.45,margen=.08)
            banco=BancoVision(args,Path(tmp))
            banco.sesion.registro.estado='revision'
            banco.sesion.registro.intentos=1
            banco.sesion.registro._muestras=[self.color_hsv(20,100,180) for _ in range(24)]
            banco.extraccion={'seleccion':[{'poligonos_tarjeta':[]} for _ in range(24)]}
            banco.accion({'accion':'confirmar'},0)
            self.assertEqual(banco.identificador.metodo,'histograma_ropa')
            self.assertEqual(banco.estado()['perfil_histograma'],'ropa')
            self.assertTrue((Path(tmp)/'galeria-1/histograma.npz').exists())

    def test_clasico_sigue_disponible(self):
        imagen=self.color_hsv(30,120,150)
        modelo=Identificador([imagen],{'metodo':'histograma'},None)
        self.assertAlmostEqual(modelo.distancia(imagen),0.)
