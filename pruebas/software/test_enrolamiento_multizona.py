import unittest
from unittest.mock import Mock, patch
import numpy as np
from software.percepcion.enrolamiento.video import extraer


class MultizonaTests(unittest.TestCase):
    def registros(self):
        return [dict(frame=i,tiempo_s=i/10,cajas=[(5,5,45,45)],ancho=50,alto=50,
                     zona_enrolamiento=i//24) for i in range(72)]

    def test_ocho_recortes_de_cada_zona(self):
        captura=Mock()
        captura.isOpened.return_value=True
        captura.read.side_effect=[(True,np.full((50,50,3),i//24,np.uint8)) for i in range(72)]+[(False,None)]
        with patch('software.percepcion.enrolamiento.video.cv2.VideoCapture',return_value=captura):
            muestras,meta=extraer('video.avi',self.registros(),grupos=3)
        self.assertEqual(len(muestras),24)
        self.assertEqual([int(m.mean()) for m in muestras],[0]*8+[1]*8+[2]*8)
        self.assertEqual(len(meta['seleccion']),24)
        captura.release.assert_called_once()

    def test_no_aprueba_galeria_sin_una_zona(self):
        registros=self.registros()
        for r in registros[48:]:r['cajas']=[]
        with self.assertRaisesRegex(ValueError,'zona 3'):
            extraer('video.avi',registros,grupos=3)
