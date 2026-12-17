import json
import tempfile
import unittest
from pathlib import Path
import cv2
import numpy as np
from software.percepcion.aruco.__main__ import pose, asociar, cargar_calibracion, tablero


class ArucoTests(unittest.TestCase):
    def test_pose_metrica_con_distorsion_y_rotacion(self):
        k=np.array([[500.,0,240],[0,500,320],[0,0,1]])
        dist=np.array([.03,-.01,0,0,0])
        lado=.15
        obj=np.array([[-.075,.075,0],[.075,.075,0],[.075,-.075,0],[-.075,-.075,0]])
        for x,z in [(0,1.5),(.4,2.),(-.4,2.2)]:
            puntos,_=cv2.projectPoints(obj,np.array([.15,.2,.05]),np.array([x,0.,z]),k,dist)
            medida=pose(puntos,lado,k,dist)
            self.assertIsNotNone(medida)
            self.assertAlmostEqual(medida['profundidad_m'],z,places=5)
            self.assertAlmostEqual(medida['distancia_tarjeta_m'],np.hypot(x,z),places=5)
            if x:self.assertEqual(np.sign(medida['angulo_camara_deg']),np.sign(x))

    def test_asociacion_rechaza_distractor_y_solapamiento(self):
        esquinas=np.array([[30,30],[50,30],[50,50],[30,50]])
        self.assertTrue(asociar(esquinas,[(0,0,100,100),(110,0,200,100)],0))
        self.assertFalse(asociar(esquinas,[(0,0,100,100),(110,0,200,100)],1))
        self.assertFalse(asociar(esquinas,[(0,0,100,100),(20,20,60,60)],0))
        self.assertFalse(asociar(esquinas,[],None))

    def test_calibracion_exige_misma_resolucion_y_giro(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'c.json'
            p.write_text(json.dumps(dict(giro_camara=90,dimensiones=[480,640],
                K=[[500,0,240],[0,500,320],[0,0,1]],distorsion=[0]*5)))
            cargar_calibracion(p,90,(480,640))
            for giro,dim in [(0,(480,640)),(90,(640,480))]:
                with self.assertRaises(ValueError):cargar_calibracion(p,giro,dim)

    def test_charuco_tiene_dimensiones_de_impresion(self):
        b=tablero()
        self.assertEqual(b.getChessboardSize(),(5,7))
        self.assertAlmostEqual(b.getSquareLength(),.03)
        self.assertEqual(b.generateImage((1500,2100),marginSize=0).shape,(2100,1500))


if __name__=='__main__':unittest.main()
