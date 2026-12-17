"""Descriptor experimental de ropa con máscara ArUco y colores acromáticos."""
import json
import cv2
import numpy as np


class HistogramaRopa:
    metodo = 'histograma_ropa'

    def __init__(self, muestras, exclusiones=None):
        diccionario=cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
        self.detector=cv2.aruco.ArucoDetector(diccionario)
        if not 1 <= len(muestras) <= 240:
            raise ValueError('Galeria entre 1 y 240 recortes')
        if exclusiones is not None and len(exclusiones)!=len(muestras):
            raise ValueError('Mascaras y recortes desalineados')
        self.galeria=np.stack([self.vector(m, self.mascara(m, None if exclusiones is None else exclusiones[i]))
                               for i,m in enumerate(muestras)])
        self.metadata=dict(metodo=self.metodo,version=1,bins_hs=[16,8],
            neutros_v=[64,192],saturacion_min=32,valor_color_min=50,
            expansion_mascara=1.35,regiones=[[.2,.55],[.55,.95]],agregacion='minimo')

    def mascara(self, imagen, poligonos=None):
        mask=np.full(imagen.shape[:2],255,np.uint8)
        if poligonos is None:
            poligonos,_,_=self.detector.detectMarkers(imagen)
        for caja in poligonos:
            puntos=np.asarray(caja,np.float32).reshape(4,2)
            centro=puntos.mean(axis=0)
            ampliado=np.rint(centro+1.35*(puntos-centro)).astype(np.int32)
            cv2.fillConvexPoly(mask,ampliado,0)
        return mask

    def vector(self, imagen, mask=None):
        hsv=cv2.cvtColor(imagen,cv2.COLOR_BGR2HSV)
        if mask is None:
            mask=self.mascara(imagen)
        h,w=mask.shape
        descriptores=[]
        for a,b in ((.2,.55),(.55,.95)):
            ys=slice(int(h*a),max(int(h*a)+1,int(h*b)))
            xs=slice(w//4,max(w//4+1,3*w//4))
            region=hsv[ys,xs]
            valido=mask[ys,xs]>0
            if np.count_nonzero(valido)<max(16,valido.size*.1):
                raise ValueError('Ropa insuficiente fuera de la tarjeta')
            color=valido & (region[:,:,1]>=32) & (region[:,:,2]>=50)
            hs=cv2.calcHist([region],[0,1],color.astype(np.uint8)*255,[16,8],[0,180,0,256]).ravel()
            v=region[:,:,2][valido & ~color]
            neutros=np.histogram(v,bins=[0,64,192,256])[0].astype(np.float32)
            descriptor=np.concatenate([hs,neutros]).astype(np.float32)
            descriptores.append(descriptor/descriptor.sum()/2)
        return np.concatenate(descriptores)

    def distancia(self, imagen, mascara=None):
        try:
            x=self.vector(imagen, mascara)
        except ValueError:
            return 1.
        return min(float(cv2.compareHist(x,g,cv2.HISTCMP_BHATTACHARYYA)) for g in self.galeria)

    def guardar(self, ruta):
        np.savez_compressed(ruta,galeria=self.galeria,metadata=json.dumps(self.metadata))
