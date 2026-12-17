"""python -m software.percepcion.aruco imprimir|calibrar|distancia."""
import argparse
import csv
import hashlib
import json
import math
import time
from pathlib import Path

import cv2
import numpy as np

from ..practica import REPO, abrir_camara, resolver
from ..experimentos import Identificador, recortar

DICCIONARIO = cv2.aruco.DICT_4X4_50
GIROS = {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_COUNTERCLOCKWISE}


def guardar(ruta, datos):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(datos, indent=2, allow_nan=False), encoding='utf-8')


def tablero():
    return cv2.aruco.CharucoBoard((5, 7), .030, .022,
                                cv2.aruco.getPredefinedDictionary(DICCIONARIO))


def imprimir(destino, papel="a4"):
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.lib.units import mm
    from reportlab.lib.utils import ImageReader
    from PIL import Image
    ancho_papel, alto_papel = (215.9,279.4) if papel == "carta" else (210,297)
    destino.mkdir(parents=True, exist_ok=True)
    diccionario = cv2.aruco.getPredefinedDictionary(DICCIONARIO)
    for nombre, lado, imagen in (
        ('marcador-0-150mm', 150, cv2.aruco.generateImageMarker(diccionario, 0, 1200)),
        ('marcador-0-180mm', 180, cv2.aruco.generateImageMarker(diccionario, 0, 1440)),
        ('charuco-5x7-30mm', 150, tablero().generateImage((1500, 2100), marginSize=0))
    ):
        # Tablero 150x210 mm y marcadores de 150/180 mm, centrados en el papel elegido.
        alto = 210 if nombre.startswith('charuco') else lado
        cv2.imwrite(str(destino / (nombre + '.png')), imagen)
        c = Canvas(str(destino / (nombre + '.pdf')), pagesize=(ancho_papel*mm, alto_papel*mm))
        c.setFont('Helvetica', 10)
        c.drawString(15*mm, (alto_papel-17)*mm, nombre + ' | DICT_4X4_50 | imprimir al 100%')
        c.drawImage(ImageReader(Image.fromarray(imagen)), (ancho_papel-lado)/2*mm,
                    (alto_papel-alto)/2*mm, width=lado*mm, height=alto*mm)
        c.drawString(15*mm, 20*mm, 'Medir el patron impreso. Desactivar ajustar a pagina.')
        c.line(20*mm, 12*mm, 120*mm, 12*mm)
        c.drawString(125*mm, 11*mm, '100 mm')
        c.showPage()
        c.save()
    guardar(destino/'impresion.json', dict(papel=papel, papel_mm=[ancho_papel,alto_papel], diccionario='DICT_4X4_50', marker_id=0,
            lados_m=[.150,.180], tablero=dict(cuadros=[5,7], cuadrado_m=.030, marcador_m=.022)))


def cuadro(captura, giro):
    ok, frame = captura.read()
    if not ok:
        raise RuntimeError('La camara dejo de entregar imagenes')
    return cv2.rotate(frame, GIROS[giro]) if giro else frame


def pose(esquinas, lado, k, dist, error_max=3.):
    obj = np.array([[-lado/2,lado/2,0], [lado/2,lado/2,0],
                    [lado/2,-lado/2,0], [-lado/2,-lado/2,0]], np.float64)
    puntos = np.asarray(esquinas, np.float64).reshape(4,2)
    ok, rotaciones, traslaciones, _ = cv2.solvePnPGeneric(
        obj, puntos, k, dist, flags=cv2.SOLVEPNP_IPPE_SQUARE)
    candidatos = []
    if ok:
        for rot, tras in zip(rotaciones, traslaciones):
            if not np.isfinite(tras).all() or not np.isfinite(rot).all() or tras[2,0] <= 0:
                continue
            proy, _ = cv2.projectPoints(obj, rot, tras, k, dist)
            error = float(np.sqrt(np.mean(np.sum((proy.reshape(4,2)-puntos)**2, axis=1))))
            candidatos.append((error, rot, tras))
    # IPPE puede degenerar en una vista frontal muy simetrica.
    # Resolver de nuevo el mismo cuadrado, conservando los filtros de calidad.
    if not candidatos or min(c[0] for c in candidatos) > error_max:
        valido, rot, tras = cv2.solvePnP(obj,puntos,k,dist,flags=cv2.SOLVEPNP_ITERATIVE)
        if valido and np.isfinite(rot).all() and np.isfinite(tras).all() and tras[2,0] > 0:
            proy, _ = cv2.projectPoints(obj,rot,tras,k,dist)
            error = float(np.sqrt(np.mean(np.sum((proy.reshape(4,2)-puntos)**2,axis=1))))
            candidatos.append((error,rot,tras))
    candidatos.sort(key=lambda x:x[0])
    if not candidatos or candidatos[0][0] > error_max:
        return None
    error, rot, tras = candidatos[0]
    x,y,z = map(float, tras.reshape(3))
    return dict(tvec_m=[x,y,z], rvec=rot.reshape(3).tolist(), profundidad_m=z,
                distancia_tarjeta_m=math.sqrt(x*x+y*y+z*z),
                angulo_camara_deg=math.degrees(math.atan2(x,z)), reproyeccion_px=error,
                soluciones=len(candidatos))


def cargar_calibracion(ruta, giro, dimensiones):
    d = json.loads(ruta.read_text(encoding='utf-8'))
    if d['giro_camara'] != giro or tuple(d['dimensiones']) != tuple(dimensiones):
        raise ValueError('Calibracion incompatible con giro o resolucion efectiva')
    k = np.array(d['K'], np.float64)
    dist = np.array(d['distorsion'], np.float64)
    if k.shape != (3,3) or not np.isfinite(k).all() or not np.isfinite(dist).all() or min(k[0,0],k[1,1]) <= 0:
        raise ValueError('Parametros de calibracion invalidos')
    return k, dist


def galeria(ruta):
    ficha = json.loads((ruta/'galeria.json').read_text(encoding='utf-8'))
    if ficha.get('aprobada') is not True:
        raise ValueError('La galeria debe estar aprobada')
    muestras = []
    for nombre in ficha['imagenes']:
        archivo = (ruta/nombre).resolve()
        if archivo.parent != ruta.resolve():
            raise ValueError('Ruta de muestra invalida')
        imagen = cv2.imread(str(archivo))
        if imagen is None:
            raise ValueError('Recorte no legible: '+nombre)
        muestras.append(imagen)
    return Identificador(muestras, {'metodo':'histograma'}, REPO)


def asociar(esquinas, cajas, objetivo):
    if objetivo is None:
        return False
    centro = np.asarray(esquinas).reshape(4,2).mean(axis=0)
    contenedores = [i for i,(x,y,r,b) in enumerate(cajas) if x <= centro[0] <= r and y <= centro[1] <= b]
    return contenedores == [objetivo]


def calibrar(args, captura, carpeta):
    board = tablero()
    detector = cv2.aruco.CharucoDetector(board)
    objetos, imagenes, firmas = [], [], []
    ultimo = 0.
    dimensiones = None
    print('C: guardar vista; S: calcular con 15 vistas; ESC: cancelar. Variar posicion, distancia y angulo.')
    while True:
        frame = cuadro(captura, args.giro_camara)
        medidas = (frame.shape[1], frame.shape[0])
        if dimensiones and dimensiones != medidas:
            raise ValueError('Cambio de resolucion durante calibracion')
        dimensiones = medidas
        corners, ids, _, _ = detector.detectBoard(frame)
        vista = frame.copy()
        if ids is not None:
            cv2.aruco.drawDetectedCornersCharuco(vista, corners, ids)
        cv2.putText(vista, f'Vistas {len(imagenes)}/15 | C captura | S calcular', (8,25),0,.5,(0,200,255),1)
        cv2.imshow('LUMI calibracion ArUco', vista)
        tecla = cv2.waitKey(1) & 255
        if tecla == 27:
            return
        if tecla in (ord('c'),ord('C')) and ids is not None and len(ids) >= 12:
            firma = corners.reshape(-1,2).mean(axis=0)
            if time.monotonic()-ultimo < 1:
                continue
            # El operador debe variar las vistas. Conservar originales para revisión.
            obj, img = board.matchImagePoints(corners, ids)
            objetos.append(obj); imagenes.append(img); firmas.append(firma.tolist())
            cv2.imwrite(str(carpeta/f'vista-{len(imagenes):02}.png'), frame)
            ultimo = time.monotonic()
        if tecla in (ord('s'),ord('S')):
            if len(imagenes) < 15:
                print('Faltan vistas, tomar al menos 15 con diversidad de angulos y cobertura')
                continue
            rms, k, dist, rots, tras = cv2.calibrateCamera(objetos, imagenes, dimensiones, None, None)
            errores = []
            for obj,img,rot,t in zip(objetos,imagenes,rots,tras):
                reproy,_ = cv2.projectPoints(obj,rot,t,k,dist)
                errores.append(float(np.sqrt(np.mean(np.sum((img.reshape(-1,2)-reproy.reshape(-1,2))**2,axis=1)))))
            guardar(carpeta/'calibracion.json', dict(v=1, K=k.tolist(), distorsion=dist.tolist(),
                dimensiones=dimensiones, giro_camara=args.giro_camara, rms_px=float(rms),
                errores_vista_px=errores, centros_vista_px=firmas, opencv=cv2.__version__,
                tablero=dict(cuadros=[5,7], cuadrado_m=.030, marcador_m=.022),
                validacion_independiente_pendiente=True))
            print('Calibracion guardada:', carpeta/'calibracion.json', 'RMS px:', rms)
            return


def distancia(args, captura, carpeta):
    from ..detector_openvino import DetectorOpenVINO
    detector_personas = None if args.solo_aruco else DetectorOpenVINO(
        REPO/'modelos/pesos/person-detection-0202/person-detection-0202.xml', .6, 2)
    identificador = None if args.solo_aruco else galeria(args.galeria)
    parametros = cv2.aruco.DetectorParameters()
    parametros.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
    detector = cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(DICCIONARIO), parametros)
    k = dist = None
    errores, tiempos = [], []
    total = validos = 0
    with (carpeta/'mediciones.csv').open('w', newline='', encoding='utf-8') as log:
        campos = ['frame','tiempo_unix_ns','motivo','id','profundidad_m','distancia_tarjeta_m',
                  'angulo_camara_deg','reproyeccion_px','real_m','error_absoluto_m','ms']
        writer = csv.DictWriter(log, campos); writer.writeheader()
        print('ESC finaliza. Diagnostico local sin actuacion. Medida desde lente al centro de tarjeta.')
        try:
            while True:
                inicio = time.monotonic()
                frame = cuadro(captura, args.giro_camara)
                ns = time.time_ns()
                dimensiones = (frame.shape[1],frame.shape[0])
                if k is None:
                    k, dist = cargar_calibracion(args.calibracion,args.giro_camara,dimensiones)
                elif dimensiones != anteriores:
                    raise ValueError('Cambio de dimensiones durante prueba')
                anteriores = dimensiones
                cajas = [] if args.solo_aruco else detector_personas(frame)
                puntuaciones = [] if args.solo_aruco else [identificador.distancia(recortar(frame,c)) for c in cajas]
                objetivo, _ = resolver(puntuaciones,args.umbral,args.margen)
                corners, ids, _ = detector.detectMarkers(frame)
                motivo, medida = 'sin_marcador', None
                indices = [] if ids is None else np.flatnonzero(ids.reshape(-1)==args.id).tolist()
                if objetivo is None and not args.solo_aruco:
                    motivo = 'sin_identidad_inequivoca'
                elif len(indices) != 1:
                    motivo = 'id_duplicado' if len(indices)>1 else 'sin_marcador'
                else:
                    c = corners[indices[0]]
                    puntos = c.reshape(4,2)
                    dentro = (puntos[:,0].min() >= 3 and puntos[:,1].min() >= 3 and
                              puntos[:,0].max() < dimensiones[0]-3 and puntos[:,1].max() < dimensiones[1]-3)
                    if not args.solo_aruco and not asociar(c,cajas,objetivo):
                        motivo = 'marcador_no_asociado'
                    elif not dentro or min(np.linalg.norm(np.roll(puntos,-1,axis=0)-puntos,axis=1)) < 20:
                        motivo = 'esquinas_al_borde_o_marcador_pequeno'
                    else:
                        medida = pose(c,args.lado_m,k,dist,args.error_max_px)
                        motivo = 'valido' if medida else 'pose_rechazada'
                total += 1
                fila = dict(frame=total,tiempo_unix_ns=ns,motivo=motivo,id=args.id,real_m=args.real_m)
                if medida:
                    validos += 1
                    fila.update({x:medida[x] for x in campos if x in medida})
                    if args.real_m:
                        error = abs(medida['distancia_tarjeta_m']-args.real_m)
                        errores.append(error);fila['error_absoluto_m']=error
                    cv2.drawFrameAxes(frame,k,dist,np.array(medida['rvec']),np.array(medida['tvec_m']),args.lado_m/2)
                fila['ms'] = (time.monotonic()-inicio)*1000
                tiempos.append(fila['ms']);writer.writerow(fila);log.flush()
                for i,(x,y,r,b) in enumerate(cajas):
                    cv2.rectangle(frame,(x,y),(r,b),(0,220,0) if i==objetivo else (0,180,255),2)
                if ids is not None:
                    cv2.aruco.drawDetectedMarkers(frame,corners,ids)
                texto = f"{motivo} | d={medida['distancia_tarjeta_m']:.2f}m" if medida else motivo
                vista=cv2.copyMakeBorder(frame,0,45,0,0,cv2.BORDER_CONSTANT)
                cv2.putText(vista,texto,(5,frame.shape[0]+24),0,.5,(255,255,255),1)
                cv2.imshow('LUMI histograma + ArUco',vista)
                tecla=cv2.waitKey(max(1,int(max(0,.1-(time.monotonic()-inicio))*1000))) & 255
                if tecla==27:
                    break
        finally:
            guardar(carpeta/'resumen.json', dict(frames=total, validos=validos, disponibilidad=validos/total if total else None,
                error_medio_m=float(np.mean(errores)) if errores else None,
                error_p95_m=float(np.percentile(errores,95)) if errores else None,
                proporcion_error_hasta_02m=float(np.mean(np.array(errores)<=.2)) if errores else None,
                latencia_p95_ms=float(np.percentile(tiempos,95)) if tiempos else None))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='accion',required=True)
    gen=sub.add_parser('imprimir');gen.add_argument('--salida',type=Path,required=True)
    gen.add_argument('--papel', choices=('a4','carta'), default='a4')
    for nombre in ('calibrar','distancia'):
        a=sub.add_parser(nombre)
        a.add_argument('--camara',type=int,default=0)
        a.add_argument('--giro-camara',type=int,choices=(0,90,180,270),default=0)
        a.add_argument('--salida',type=Path,required=True,help='Directorio nuevo para conservar cada corrida')
        a.set_defaults(ancho=640,alto=480,fps=15)
        if nombre=='distancia':
            a.add_argument('--calibracion',type=Path,required=True)
            identidad = a.add_mutually_exclusive_group(required=True)
            identidad.add_argument('--galeria',type=Path)
            identidad.add_argument('--solo-aruco',action='store_true',help='Diagnostico geometrico, sin reconocimiento de persona')
            a.add_argument('--lado-m',type=float,required=True)
            a.add_argument('--id',type=int,choices=range(50),default=0)
            a.add_argument('--umbral',type=float,default=.45)
            a.add_argument('--margen',type=float,default=.08)
            a.add_argument('--real-m',type=float,help='Separacion recta lente-centro de tarjeta medida con cinta')
            a.add_argument('--error-max-px',type=float,default=3.)
    args=p.parse_args()
    if args.accion=='imprimir':
        imprimir(args.salida,args.papel);return
    if args.accion=='distancia':
        for nombre in ('lado_m','error_max_px','umbral','margen'):
            if not math.isfinite(getattr(args,nombre)) or getattr(args,nombre)<=0:
                p.error('Valores positivos y finitos requeridos')
        if args.real_m is not None and (not math.isfinite(args.real_m) or args.real_m<=0):
            p.error('--real-m debe ser positivo y finito')
    args.salida.mkdir(parents=True,exist_ok=False)
    guardar(args.salida/'ejecucion.json', {**{k:str(v) if isinstance(v,Path) else v for k,v in vars(args).items()},
            'opencv':cv2.__version__, 'actuacion':False,
            'sha256_calibracion': hashlib.sha256(args.calibracion.read_bytes()).hexdigest() if args.accion=='distancia' else None})
    captura = None
    try:
        captura=abrir_camara(args)
        if args.accion=='calibrar':calibrar(args,captura,args.salida)
        else:distancia(args,captura,args.salida)
    finally:
        if captura is not None:captura.release()
        cv2.destroyAllWindows()


if __name__=='__main__':
    main()
