"""Extraer hasta 24 recortes despues de finalizar el video de enrolamiento."""
import cv2
import numpy as np


def extraer(ruta, registros, maximo=24, *, grupos=1, excluir_tarjeta=False, minimo_por_grupo=None):
    validos = []
    motivos = {"sin_persona": 0, "varias_personas": 0, "borde": 0,"calidad":0}
    for registro in registros:
        cajas = registro["cajas"]
        if registro.get("valido_histograma") is False:
            motivos["calidad"]+=1
            continue
        if not cajas:
            motivos["sin_persona"] += 1
        elif len(cajas) != 1:
            motivos["varias_personas"] += 1
        else:
            x, y, r, b = cajas[0]
            if x <= 1 or y <= 1 or r >= registro["ancho"] - 1 or b >= registro["alto"] - 1:
                motivos["borde"] += 1
            else:
                validos.append(registro)
    seleccionados = []
    for grupo in range(grupos):
        candidatos = validos if grupos == 1 else [r for r in validos if r.get("zona_enrolamiento") == grupo]
        if grupos > 1 and len(candidatos) < (minimo_por_grupo if minimo_por_grupo is not None else maximo // grupos):
            raise ValueError("Faltan recortes completos en zona "+str(grupo+1)+"; repetir enrolamiento")
        cantidad = min(maximo // grupos, len(candidatos))
        if cantidad:
            seleccionados.extend(candidatos[i] for i in np.linspace(0,len(candidatos)-1,cantidad,dtype=int))
    elegidos = {r["frame"]: r for r in seleccionados}
    muestras, origenes = [], []
    detector = (cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50))
                if excluir_tarjeta else None)
    captura = cv2.VideoCapture(str(ruta))
    if not captura.isOpened():
        raise RuntimeError("No se pudo reabrir el video grabado")
    try:
        indice = 0
        while True:
            ok, imagen = captura.read()
            if not ok:
                break
            if indice in elegidos:
                r = elegidos[indice]
                x, y, derecha, abajo = r["cajas"][0]
                if not (0 <= x < derecha <= imagen.shape[1] and 0 <= y < abajo <= imagen.shape[0]):
                    raise ValueError("Resolucion del video incompatible con los recuadros")
                muestras.append(imagen[y:abajo, x:derecha].copy())
                origen = {"frame": indice, "tiempo_s": r["tiempo_s"], "bbox": r["cajas"][0]}
                if detector is not None:
                    if 'poligonos_tarjeta' in r:
                        corners=[np.asarray(p,np.float32) for p in r['poligonos_tarjeta']]
                    else:
                        corners,_,_=detector.detectMarkers(imagen)
                    origen['poligonos_tarjeta']=[(c.reshape(4,2)-np.array([x,y])).tolist() for c in corners]
                origenes.append(origen)
            indice += 1
    finally:
        captura.release()
    if indice != len(registros):
        raise RuntimeError(f"Video incompleto: {indice} frames leidos / {len(registros)} registrados")
    return muestras, {"frames_video": indice, "validos": len(validos), "descartes": motivos,
                      "recortes": len(muestras), "seleccion": origenes}
