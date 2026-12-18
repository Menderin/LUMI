"""Proveedor optativo para el gateway de visión. Distancia lente–tarjeta."""
import hashlib
from pathlib import Path
import statistics

import cv2
import numpy as np

from software.control.distancia_visual import DistanciaVisual
from .__main__ import DICCIONARIO, cargar_calibracion, asociar, pose


class DistanciaAruco(DistanciaVisual):
    def __init__(self, calibracion, giro, lado_m, marker_id):
        self.ruta = Path(calibracion)
        self.giro, self.lado_m, self.marker_id = giro, lado_m, marker_id
        if not np.isfinite(lado_m) or not 0 < lado_m <= 1 or not 0 <= marker_id < 50:
            raise ValueError('Tamaño o ID ArUco invalido')
        import json
        ficha = json.loads(self.ruta.read_text(encoding='utf-8'))
        cargar_calibracion(self.ruta,giro,ficha['dimensiones'])
        self.hash_calibracion = hashlib.sha256(self.ruta.read_bytes()).hexdigest()
        self.k = self.dist = None
        self.dimensiones = None
        parametros = cv2.aruco.DetectorParameters()
        parametros.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
        self.detector = cv2.aruco.ArucoDetector(
            cv2.aruco.getPredefinedDictionary(DICCIONARIO), parametros)
        super().__init__()

    def reiniciar(self):
        super().reiniciar()
        self.origen = 'aruco'
        self.esquinas = None
        from collections import deque
        self.marcador_vinculado = False
        self.historial_proximidad = deque(maxlen=3)
        self.proximidad = {'valida':False}
        self.mensaje = 'ArUco: calibracion optica cargada; mantener tarjeta visible'

    def iniciar(self, *args):
        raise ValueError('ArUco usa calibracion optica del tablero; no calibrar altura corporal')

    def aceptar_validacion(self, *args):
        raise ValueError('Validacion ArUco en suelo pendiente de definir y comprobar')

    def actualizar_aruco(self, frame, cajas, objetivo, ahora, galeria):
        medidas = (frame.shape[1],frame.shape[0])
        if self.k is None:
            self.k, self.dist = cargar_calibracion(self.ruta,self.giro,medidas)
            self.dimensiones = medidas
        if medidas != self.dimensiones:
            raise ValueError('La resolucion cambio respecto a la calibracion ArUco')
        if self.galeria != galeria:
            self.reiniciar()
            self.galeria = galeria
        self.esquinas = None
        corners, ids, _ = self.detector.detectMarkers(frame)
        indices = [] if ids is None else np.flatnonzero(ids.reshape(-1)==self.marker_id).tolist()
        # Independent channel: it never changes histogram identity or normal distance validity.
        self.proximidad = {'valida':False}
        cercana = None
        if len(indices)==1:
            c = corners[indices[0]]
            puntos = c.reshape(4,2)
            lado = np.linalg.norm(np.roll(puntos,-1,axis=0)-puntos,axis=1).min()
            completa = (puntos[:,0].min()>=3 and puntos[:,1].min()>=3 and
                        puntos[:,0].max()<medidas[0]-3 and puntos[:,1].max()<medidas[1]-3)
            if completa and lado>=20:
                cercana = pose(c,self.lado_m,self.k,self.dist)
                if cercana and galeria and objetivo is not None and asociar(c,cajas,objetivo):
                    self.marcador_vinculado = True
        if cercana and self.marcador_vinculado and galeria:
            actual = cercana['distancia_tarjeta_m']
            if self.historial_proximidad and abs(actual-self.historial_proximidad[-1])/self.historial_proximidad[-1]>.25:
                self.historial_proximidad.clear()
            self.historial_proximidad.append(actual)
            if len(self.historial_proximidad)==3:
                self.proximidad = dict(valida=True,vinculado=True,marker_id=self.marker_id,
                    galeria=galeria,calibracion_id=self.id,
                    distancia_m=statistics.median(self.historial_proximidad),distancia_instantanea_m=actual)
        else:
            self.historial_proximidad.clear()
        motivo = 'sin_identidad_inequivoca'
        medida = None
        if objetivo is not None:
            motivo = 'id_duplicado' if len(indices)>1 else 'sin_marcador'
            if len(indices)==1:
                c = corners[indices[0]]
                puntos = c.reshape(4,2)
                self.esquinas = puntos.tolist()
                min_lado = np.linalg.norm(np.roll(puntos,-1,axis=0)-puntos,axis=1).min()
                borde = (puntos[:,0].min()<3 or puntos[:,1].min()<3 or
                         puntos[:,0].max()>=medidas[0]-3 or puntos[:,1].max()>=medidas[1]-3)
                if not asociar(c,cajas,objetivo):
                    motivo = 'marcador_no_asociado'
                elif borde or min_lado < 20:
                    motivo = 'esquinas_al_borde_o_marcador_pequeno'
                else:
                    medida = cercana
                    motivo = 'pose_rechazada'
        if medida:
            actual = medida['distancia_tarjeta_m']
            if self.previa is not None and abs(actual-self.previa)/self.previa > .25:
                self.historial.clear()
            self.previa = actual
            self.historial.append(actual)
            if len(self.historial)==3:
                self.ultimo = dict(distancia_m=statistics.median(self.historial),
                    distancia_instantanea_m=actual, distancia_m_valida=True,
                    distancia_validada=False, calibracion_id=self.id,
                    motivo_distancia='aruco_valido',recorte_lateral=False, **medida)
                return
            motivo = 'estabilizando_aruco'
        else:
            self.historial.clear()
            self.previa = None
        self.ultimo = self.invalida(motivo)

    def estado(self):
        return {**super().estado(), 'fuente_distancia':'aruco', 'calibracion_disponible':True,
                'aruco_proximidad':dict(self.proximidad),
                'marker_id':self.marker_id, 'marker_lado_m':self.lado_m,
                'esquinas':self.esquinas, 'sha256_calibracion':self.hash_calibracion,
                'referencia_distancia':'lente-centro_tarjeta'}
