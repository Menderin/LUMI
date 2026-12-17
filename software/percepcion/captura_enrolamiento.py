"""Validación y vista revisable de cada fotograma de captura."""
import cv2
import numpy as np
from .histograma_ropa import HistogramaRopa


def fase_captura(segundos):
    # Los huecos se conservan en vídeo y no producen muestras de identidad.
    for inicio,fin,zona,nombre in ((0,10,0,'CENTRO'),(10,13,-1,'IZQUIERDA'),
                                  (13,23,1,'IZQUIERDA'),(23,26,-1,'DERECHA'),
                                  (26,36,2,'DERECHA')):
        if inicio <= segundos < fin:
            mensaje=('TRASLADO a ' if zona == -1 else 'Gira despacio en ')+nombre
            return zona,mensaje,fin-segundos
    return -1,'Captura finalizada',0


def revisar_frame(frame, caja, ropa):
    imagen=frame.copy()
    poligonos=[]
    descriptor=None
    motivo='sin_seleccion'
    valido=False
    if caja is not None:
        x,y,r,b=map(int,caja)
        h,w=frame.shape[:2]
        completo=1<x<r<w-1 and 1<y<b<h-1
        if completo:
            crop=frame[y:b,x:r]
            try:
                if ropa:
                    detector=cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50))
                    corners,_,_=detector.detectMarkers(frame)
                    poligonos=[c.reshape(4,2).tolist() for c in corners]
                    locales=[(np.asarray(p)-[x,y]).tolist() for p in poligonos]
                    modelo=HistogramaRopa([crop],[locales])
                    mascara=modelo.mascara(crop,locales)
                    zona=imagen[y:b,x:r]
                    zona[mascara==0]=(190,40,190)
                    descriptor=modelo.galeria[0]
                else:
                    from .experimentos import histograma
                    descriptor=histograma(crop)
                valido=True;motivo='valido'
            except ValueError:
                motivo='ropa_insuficiente'
        else:
            motivo='cuerpo_al_borde'
        cv2.rectangle(imagen,(x,y),(r,b),(0,220,0) if valido else (0,180,255),2)
    h,w=frame.shape[:2]
    imagen=cv2.copyMakeBorder(imagen,0,80,0,0,cv2.BORDER_CONSTANT)
    cv2.putText(imagen,motivo,(6,h+18),0,.5,(255,255,255),1)
    if descriptor is not None and descriptor.max()>0:
        alturas=descriptor/descriptor.max()*45
        for i,valor in enumerate(alturas):
            a=int(i*w/len(alturas));b=max(a+1,int((i+1)*w/len(alturas)))
            cv2.rectangle(imagen,(a,h+75-int(valor)),(b,h+75),(90,210,130),-1)
    return imagen,valido,motivo,poligonos
