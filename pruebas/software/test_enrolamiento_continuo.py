import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
import cv2
import numpy as np
from software.percepcion.servidor_movil import BancoVision


class EnrolamientoContinuoTests(unittest.TestCase):
    def test_fronteras_de_captura_y_traslado(self):
        from software.percepcion.captura_enrolamiento import fase_captura
        for t,z in [(0,0),(9.99,0),(10,-1),(12.99,-1),(13,1),(22.99,1),
                    (23,-1),(25.99,-1),(26,2),(35.99,2),(36,-1)]:
            self.assertEqual(fase_captura(t)[0],z)

    def test_perdidas_espalda_sin_marcador_y_varias_personas_no_cortan(self):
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
            for i in range(1,405):
                t=i*.1
                espalda=frame.copy()
                espalda[125:175,95:145]=(40,50,160)
                visibles=[] if 70<=i<=77 or 170<=i<=175 else cajas
                if 90<=i<=99:
                    visibles=cajas+[(20,30,140,290)]
                b.procesar(espalda if i>=78 else frame,visibles,t)
                if 70<=i<=77:
                    self.assertEqual(b.sesion.registro.estado,'enrolando')
            self.assertEqual(b.sesion.registro.estado,'revision')
            self.assertEqual(b.sesion.registro.intentos,1)
            recuperados=[r for r in b.registros if 7.8<=r['tiempo_s']<8.9]
            self.assertTrue(any(r['valido_histograma'] for r in recuperados))
            multiples=[r for r in b.registros if len(r['cajas_escena'])>1]
            self.assertTrue(multiples)
            self.assertTrue(all(not r['valido_histograma'] for r in multiples))
            self.assertGreaterEqual(len(b.sesion.registro.muestras),36)
            self.assertLessEqual(len(b.sesion.registro.muestras),240)
            self.assertTrue(any(not r['valido_histograma'] for r in b.registros))
            transiciones=[r for r in b.registros if r['zona_enrolamiento']==-1]
            self.assertGreaterEqual(len(transiciones),58)
            self.assertTrue(all(not r['valido_histograma'] and r['motivo_captura']=='transicion' for r in transiciones))
            self.assertTrue(all(b.registros[x['frame']]['zona_enrolamiento']>=0 for x in b.extraccion['seleccion']))
            self.assertTrue((carpeta/'enrolamiento-1-revision.avi').exists())
            self.assertGreater(len(b.revision['paginas']),1)
            zonas=[sum(b.registros[x['frame']]['zona_enrolamiento']==z for x in b.extraccion['seleccion']) for z in range(3)]
            self.assertTrue(all(n>=12 for n in zonas),zonas)
            b.accion({'accion':'confirmar'},41)
            self.assertEqual(b.identificador.galeria.shape[0],len(b.sesion.registro.galeria))
