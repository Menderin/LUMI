import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
import cv2
import numpy as np
from software.percepcion.servidor_movil import BancoVision


class EnrolamientoContinuoTests(unittest.TestCase):
    def test_perdidas_durante_clip_no_cortan_y_recupera_mismo_marcador(self):
        with tempfile.TemporaryDirectory() as tmp:
            carpeta=Path(tmp)
            cal=carpeta/'cal.json'
            cal.write_text(json.dumps(dict(giro_camara=0,dimensiones=[240,320],
                K=[[300,0,120],[0,300,160],[0,0,1]],distorsion=[0]*5)))
            args=SimpleNamespace(ros_operativo=True,calibracion_aruco=cal,giro_camara=0,
                aruco_lado_m=.18,aruco_id=0,metodo='histograma',umbral=.45,margen=.08,
                fps_proceso=10,perfil_histograma='ropa')
            b=BancoVision(args,carpeta)
            frame=np.full((320,240,3),(40,50,160),np.uint8)
            frame[125:175,95:145]=255
            m=cv2.aruco.generateImageMarker(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50),0,30)
            frame[135:165,105:135]=cv2.cvtColor(m,cv2.COLOR_GRAY2BGR)
            cajas=[(60,20,180,300)]
            snap=b.procesar(frame,cajas,0)
            b.accion({'accion':'iniciar'},.01)
            b.accion({'accion':'seleccionar','frame_id':snap['frame_id'],'candidato':0},.02)
            b.accion({'accion':'capturar'},.03)
            for i in range(1,285):
                t=i*.1
                b.procesar(frame,[] if 70<=i<=77 or 170<=i<=175 else cajas,t)
                if 70<=i<=77:
                    self.assertEqual(b.sesion.registro.estado,'enrolando')
            self.assertEqual(b.sesion.registro.estado,'revision')
            self.assertEqual(b.sesion.registro.intentos,1)
            self.assertGreaterEqual(len(b.sesion.registro.muestras),36)
            self.assertLessEqual(len(b.sesion.registro.muestras),240)
            self.assertTrue(any(not r['valido_histograma'] for r in b.registros))
            self.assertTrue((carpeta/'enrolamiento-1-revision.avi').exists())
            self.assertGreater(len(b.revision['paginas']),1)
            zonas=[sum(b.registros[x['frame']]['zona_enrolamiento']==z for x in b.extraccion['seleccion']) for z in range(3)]
            self.assertTrue(all(n>=12 for n in zonas),zonas)
            b.accion({'accion':'confirmar'},29)
            self.assertEqual(b.identificador.galeria.shape[0],len(b.sesion.registro.galeria))
