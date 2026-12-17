"""Banco de vision NUC para Android. No importa ni transmite control de motores."""
import argparse
import base64
import json
import math
import queue
import socket
import sys
import threading
import time
import uuid
from collections import deque
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import cv2
import numpy as np

from .enrolamiento.sesion import SesionEnrolamiento
from .enrolamiento.video import extraer
from .experimentos import recortar, guardar_representacion
from .practica import (REPO, Video, abrir_camara, detectar, foto_parametros, guardar_json,
                      modelos_en_vivo, resolver, cargar_parametros, commit_local)
from .seleccion_persona import SeleccionPersona

CONTRATO = "lumi-vision-nuc-v1"
GIROS_CAMARA = {
    90: cv2.ROTATE_90_CLOCKWISE,
    180: cv2.ROTATE_180,
    270: cv2.ROTATE_90_COUNTERCLOCKWISE,
}


def jpeg(imagen):
    ok, codificado = cv2.imencode(".jpg", imagen, [cv2.IMWRITE_JPEG_QUALITY, 75])
    if not ok:
        raise RuntimeError("No se pudo codificar imagen")
    return base64.b64encode(codificado).decode("ascii")


class BancoVision:
    def __init__(self, args, carpeta):
        self.args, self.carpeta = args, Path(carpeta)
        self.operativo = getattr(args, "ros_operativo", False)
        self.ros_simulacion = getattr(args, "ros_simulacion", False)
        from software.control.distancia_visual import DistanciaVisual
        self.usa_aruco = getattr(args, "calibracion_aruco", None) is not None
        if self.usa_aruco:
            from .aruco.proveedor import DistanciaAruco
            self.distancia = DistanciaAruco(args.calibracion_aruco,args.giro_camara,
                                          args.aruco_lado_m,args.aruco_id)
        else:
            self.distancia = DistanciaVisual()
        self.alturas_preparacion = []
        self.geometria_preparacion = None
        self.reanudacion_manual = self.ros_simulacion or self.operativo
        self.publicador_ros = None
        self.sesion = SesionEnrolamiento(desde_video=True, recuperacion_simulada=not self.reanudacion_manual)
        if self.usa_aruco:
            self.sesion.duracion = 36
            self.sesion.minimo = 36
            self.sesion.maximo = 240
        self.sesion.mensaje = "Pulsa Enrolar para seleccionar una persona"
        self.seleccion = SeleccionPersona()
        self.seleccionando = False
        self.indice = None
        self.identificador = None
        self.video = None
        self.video_anotado = None
        self.ruta_video = None
        self.registros = []
        self.extraccion = {}
        self.revision = None
        self.ultimo = None
        self.historial = deque(maxlen=25)
        self.secuencia = 0
        self.prefijo = uuid.uuid4().hex
        self.snapshot = None
        self.lock = threading.Lock()
        self.cola = queue.Queue(maxsize=8)
        self.stop = threading.Event()
        self.error = None
        self.latencia_ms = 0
        self.fps = 0
        self.tempos = deque(maxlen=30)
        self.eventos = []
        self.objetivo_valido = False
        self.ultimo_frame_t = 0
        self.webrtc = None

    def estado(self, ahora=None):
        ahora = time.monotonic() if ahora is None else ahora
        e = self.sesion.estado(ahora)
        fase = e["estado"]
        if fase in ("espera","fallo") and self.seleccionando:
            fase = "seleccionado" if self.seleccion.caja is not None else "seleccionando"
        control = self.publicador_ros.estado_control() if self.operativo and self.publicador_ros else None
        return {**e, "estado":fase,"servidor":CONTRATO,"movimiento_habilitado":bool(control and control.get("movimiento_habilitado")),
                "control":control,"distancia":self.distancia.estado(),"version_app_recomendada":"0.10.10","perfil_histograma":getattr(self.args,"perfil_histograma","clasico"),"frame_id":f"{self.prefijo}:{self.secuencia}",
                "metodo":self.args.metodo,"umbral":self.args.umbral,"margen":self.args.margen,
                "fps":round(self.fps,1),"procesamiento_ms":round(self.latencia_ms,1),
                "error":self.error,"mensaje":self.error or (self.distancia.mensaje if self.distancia.fin is not None else e["mensaje"]),
                "revision_disponible":self.revision is not None,
                "camara_activa":self.ultimo is not None and ahora-self.ultimo_frame_t < 2,
                "webrtc":self.webrtc is not None,"ros_simulacion":self.ros_simulacion,"ros_operativo":self.operativo}

    def _limpiar(self):
        self.distancia.reiniciar()
        if self.video_anotado is not None:
            self.video_anotado.cerrar()
            self.video_anotado = None
        self.alturas_preparacion = []
        self.geometria_preparacion = None
        if self.video:
            self.video.cerrar()
            guardar_json(self.ruta_video.with_suffix(".captura.json"),self.registros)
            self.video = None
        self.seleccion.limpiar()
        self.indice = None
        self.identificador = None
        self.objetivo_valido = False
        self.revision = None

    def accion(self, datos, ahora):
        accion = datos.get("accion")
        r = self.sesion.registro
        if accion == "calibrar_distancia":
            if r.estado not in ("listo","perdido","siguiendo") or not self.objetivo_valido or self.ultimo is None:
                raise ValueError("Aprobar galeria y mantener objetivo visible; seguimiento detenido")
            frame = self.ultimo[0]
            self.distancia.iniciar(ahora,f"{self.prefijo}:galeria-{r.intentos}",(frame.shape[1],frame.shape[0]))
            r.estado = "listo"
            self.sesion.coincidencias_reencuentro = 0
        elif accion == "validar_distancia":
            self.distancia.aceptar_validacion(datos.get("informe",{}))
            guardar_json(self.carpeta/"validacion-distancia.json",datos["informe"])
        elif accion == "seleccionar":
            if not self.seleccionando or r.estado not in ("espera","fallo"):
                raise ValueError("Pulsa Enrolar antes de seleccionar; no cambiar durante captura")
            ficha = next((x for x in self.historial if x["frame_id"] == datos.get("frame_id")),None)
            indice = datos.get("candidato")
            if ficha is None or ahora-ficha["tiempo"] > 1.5:
                raise ValueError("Imagen antigua; toca de nuevo sobre el video actualizado")
            if type(indice) is not int or not 0 <= indice < len(ficha["cajas"]):
                raise ValueError("Candidato invalido")
            self.seleccion.caja = tuple(ficha["cajas"][indice])
            self.indice, mensaje = self.seleccion.actualizar(self.ultimo[1])
            self.sesion.mensaje = mensaje
            if self.indice is None:
                raise ValueError(mensaje)
        elif accion in ("iniciar","repetir"):
            if accion == "iniciar" and r.estado not in ("espera","fallo"):
                raise ValueError("Cancela o inicia un nuevo enrolamiento")
            if r.intentos >= 5:
                raise ValueError("Limite de cinco intentos; reinicia el servidor para otra sesion")
            self._limpiar()
            self.sesion.accion("cancelar",ahora)
            self.seleccionando = True
            self.sesion.mensaje = "Toca el recuadro de la persona que quieres enrolar"
        elif accion == "capturar":
            if self.usa_aruco and (self.ultimo is None or len(self.ultimo[1]) != 1):
                raise ValueError("Para enrolar debe estar solo el objetivo frente a la camara")
            if not self.seleccionando or self.seleccion.caja is None or self.ultimo is None:
                raise ValueError("Selecciona primero a una persona")
            self.indice,mensaje = self.seleccion.actualizar(self.ultimo[1])
            if self.indice is None:
                raise ValueError(mensaje)
            if not self.sesion.accion("iniciar",ahora,personas=1):
                raise ValueError(self.sesion.mensaje)
            self.alturas_preparacion = []
            self.geometria_preparacion = (self.ultimo[0].shape[1],self.ultimo[0].shape[0])
            self.sesion.mensaje = ("Preparate: gira en centro, izquierda y derecha, 10 segundos por zona y 3 segundos para trasladarte"
                                   if self.usa_aruco else
                                   "Quieto y erguido a 1,5 m durante 3 s; despues gira despacio durante 12 s")
            self.seleccionando = False
        elif accion == "cancelar":
            self._limpiar()
            self.seleccionando = False
            self.sesion.accion("cancelar",ahora)
            self.sesion.mensaje = "Enrolamiento cancelado. Pulsa Enrolar para comenzar"
        elif accion == "confirmar":
            if r.estado != "revision":
                raise ValueError("No hay recortes pendientes de revision")
            if getattr(self.args,"perfil_histograma","clasico") == "ropa":
                from .histograma_ropa import HistogramaRopa
                exclusiones = [x['poligonos_tarjeta'] for x in self.extraccion['seleccion']]
                modelos = {"histograma":HistogramaRopa(r.muestras,exclusiones)}
            elif self.operativo:
                from .experimentos import Identificador
                modelos = {"histograma":Identificador(r.muestras,{"metodo":"histograma"},REPO)}
            else:
                modelos = modelos_en_vivo(r.muestras,self.args)
            destino = self.carpeta/f"galeria-{r.intentos}"
            destino.mkdir()
            for i, muestra in enumerate(r.muestras,1):
                if not cv2.imwrite(str(destino/f"{i:02}.png"),muestra):
                    raise RuntimeError("No se pudo guardar galeria")
            for nombre, modelo in modelos.items():
                guardar_representacion(modelo,destino/f"{nombre}.npz")
            if self.geometria_preparacion is not None and not self.usa_aruco:
                self.distancia.aprobar_enrolamiento(self.alturas_preparacion,
                    f"{self.prefijo}:galeria-{r.intentos}",self.geometria_preparacion)
                guardar_json(self.carpeta/"calibracion-distancia.json",self.distancia.estado())
            guardar_json(destino/"galeria.json",{
                "aprobada":True,"sesion":self.carpeta.name,"intento":r.intentos,
                "calibracion_distancia":self.distancia.estado(),
                "imagenes":[f"{i:02}.png" for i in range(1,len(r.muestras)+1)],
                "metodos":list(modelos),"duracion_captura_s":self.sesion.duracion,
                "origen_recortes":self.extraccion.get("seleccion",[]),
                "seleccion":"toque Android + asociacion IoU + revision humana",
                "representaciones":{n:getattr(m,"metadata",{}) for n,m in modelos.items()}})
            self.sesion.accion("confirmar",ahora)
            self.sesion.mensaje = "Galeria aprobada. Pulsa Iniciar seguimiento visual cuando estes listo"
            self.identificador = modelos[self.args.metodo]
            self.seleccion.limpiar()
            self.indice = None
            self.objetivo_valido = False
        elif accion in ("iniciar_seguimiento","reanudar"):
            if self.operativo and (self.distancia.fin is not None or (not self.usa_aruco and self.distancia.referencia is None)):
                raise ValueError("Completa la calibracion a 1,5 m antes de iniciar seguimiento")
            if self.reanudacion_manual and accion == "reanudar" and self.sesion.coincidencias_reencuentro < 3:
                raise ValueError("Espera tres coincidencias consecutivas antes de reanudar")
            if not self.sesion.accion(accion,ahora,objetivo=self.objetivo_valido):
                raise ValueError(self.sesion.mensaje)
        else:
            raise ValueError("Accion no admitida; movimiento restringido")
        self.eventos.append({"tiempo":ahora,"accion":accion,"estado":r.estado})
        guardar_json(self.carpeta/"acciones-movil.json",self.eventos)

    def procesar(self, frame, cajas, ahora, captura_ns=None):
        if ahora-self.ultimo_frame_t >= .35:
            self.sesion.coincidencias_reencuentro = 0
            self.distancia.previa = None
            self.distancia.historial.clear()
        self.ultimo = (frame,cajas)
        self.ultimo_frame_t = ahora
        # Solo el hilo de vision cambia el estado. Las peticiones caducadas no se ejecutan.
        while True:
            try:
                solicitud = self.cola.get_nowait()
            except queue.Empty:
                break
            datos,limite,evento,respuesta = solicitud
            try:
                if ahora > limite:
                    raise ValueError("Solicitud caducada; vuelve a intentar")
                self.accion(datos,ahora)
                respuesta.update(ok=True)
            except (ValueError,RuntimeError,OSError) as error:
                respuesta.update(ok=False,error=str(error))
                self.sesion.mensaje = str(error)
            finally:
                evento.set()
        r = self.sesion.registro
        if self.seleccion.caja is not None and r.estado in ("espera","fallo","preparando","enrolando"):
            if self.usa_aruco and r.estado in ("preparando","enrolando"):
                # Contrato de captura: el operador mantiene solo al objetivo en escena.
                # La espalda puede ocultar el ID y cambiar la forma de la caja.
                self.indice = 0 if len(cajas) == 1 else None
                if self.indice is not None:
                    self.seleccion.caja = tuple(cajas[0])
            else:
                self.indice,mensaje = self.seleccion.actualizar(cajas)
                if self.indice is None:
                    if r.estado in ("preparando","enrolando"):
                        self.sesion.fallar(mensaje)
                        self._limpiar()
                    self.sesion.mensaje = mensaje
                    self.seleccionando = True
        distancias = []
        candidato = None
        motivo = "sin_galeria"
        if self.identificador is not None:
            if getattr(self.identificador,'metodo',None) == 'histograma_ropa':
                mascara = self.identificador.mascara(frame)
                distancias = [self.identificador.distancia(recortar(frame,caja),recortar(mascara,caja)) for caja in cajas]
            else:
                distancias = [self.identificador.distancia(recortar(frame,caja)) for caja in cajas]
            candidato,motivo = resolver(distancias,self.args.umbral,self.args.margen)
        self.objetivo_valido = candidato is not None
        # La persona permanece a 1,5 m durante la cuenta atras; no medir el giro.
        if r.estado == "preparando" and self.sesion.cuenta_hasta is not None and ahora < self.sesion.cuenta_hasta:
            geometria = (frame.shape[1],frame.shape[0])
            if geometria != self.geometria_preparacion:
                self.alturas_preparacion = []
                self.geometria_preparacion = geometria
            h = self.distancia.altura_usable(cajas[self.indice] if self.indice is not None else None,*geometria)
            if h is not None:
                self.alturas_preparacion.append(h)
        estado_anterior = r.estado
        siguiendo = self.sesion.actualizar(ahora,personas=1 if self.indice is not None else 0,
                                          objetivo=self.objetivo_valido)
        if estado_anterior == "preparando" and r.estado == "enrolando":
            self.sesion.mensaje = "Ahora gira despacio durante 12 segundos"
        if self.reanudacion_manual and r.estado == "perdido":
            n = self.sesion.coincidencias_reencuentro + 1 if self.objetivo_valido else 0
            self.sesion.coincidencias_reencuentro = min(3,n)
            self.sesion.mensaje = ("Objetivo recuperado. Pulsa Reanudar seguimiento visual" if n >= 3
                                   else f"Buscando objetivo... coincidencias {n}/3")
        if r.estado == "enrolando":
            if self.usa_aruco:
                from .captura_enrolamiento import fase_captura
                etapa,mensaje,restante = fase_captura(ahora-r._inicio)
                self.sesion.mensaje = mensaje+f" ({restante:.0f} s)"
                if len(cajas) != 1:
                    self.sesion.mensaje += (" · Sin persona visible, grabando sin muestras" if not cajas
                                            else " · Varias personas, grabando sin muestras")
            if self.video is None:
                self.ruta_video = self.carpeta/f"enrolamiento-{r.intentos}.avi"
                self.video = Video(self.ruta_video,self.args.fps_proceso,frame)
                self.registros = []
            self.video.escribir(frame)
            from .captura_enrolamiento import revisar_frame
            traslado = self.usa_aruco and etapa == -1
            anotado,valido,motivo_captura,poligonos=revisar_frame(frame,
                cajas[self.indice] if self.indice is not None and not traslado else None,
                getattr(self.args,"perfil_histograma","clasico")=="ropa")
            if self.usa_aruco and len(cajas) != 1:
                valido=False
                motivo_captura='sin_persona' if not cajas else 'varias_personas'
            if traslado:
                valido=False
                motivo_captura='transicion'
                cv2.putText(anotado,self.sesion.mensaje,(6,35),0,.5,(0,200,255),1)
            if self.video_anotado is None:
                self.video_anotado=Video(self.ruta_video.with_name(self.ruta_video.stem+"-revision.avi"),self.args.fps_proceso,anotado)
            self.video_anotado.escribir(anotado)
            # La extraccion solo recibe el recuadro seleccionado; el video conserva la escena.
            self.registros.append({"frame":len(self.registros),"tiempo_s":ahora,
                "cajas":[cajas[self.indice]] if self.indice is not None else [],
                "cajas_escena":cajas,"indice_seleccionado":self.indice,
                "ancho":frame.shape[1],"alto":frame.shape[0],
                "zona_enrolamiento":etapa if self.usa_aruco else 0,
                "valido_histograma":valido,"motivo_captura":motivo_captura,"poligonos_tarjeta":poligonos})
        elif self.video is not None:
            if self.video_anotado is not None:
                self.video_anotado.cerrar()
                self.video_anotado=None
            self.video.cerrar()
            self.video = None
            guardar_json(self.ruta_video.with_suffix(".captura.json"),self.registros)
            if r.estado == "procesando":
                try:
                    muestras,self.extraccion = extraer(self.ruta_video,self.registros,maximo=240 if self.usa_aruco else 24,
                        minimo_por_grupo=12 if self.usa_aruco else None,grupos=3 if self.usa_aruco else 1,
                        excluir_tarjeta=getattr(self.args,"perfil_histograma","clasico")=="ropa")
                except ValueError as error:
                    self.sesion.fallar(str(error))
                    muestras = []
                if r.estado != "fallo":
                    self.sesion.completar_video(muestras)
                guardar_json(self.ruta_video.with_suffix(".extraccion.json"),self.extraccion)
                if r.estado == "revision":
                    paginas=[]
                    for inicio in range(0,len(r.muestras),24):
                        hoja=np.zeros((448,384,3),np.uint8)
                        for j,m in enumerate(r.muestras[inicio:inicio+24]):
                            y,x=divmod(j,6)
                            hoja[y*112:(y+1)*112,x*64:(x+1)*64]=cv2.resize(m,(64,112))
                            cv2.rectangle(hoja,(x*64,y*112),((x+1)*64-1,(y+1)*112-1),(210,210,210),1)
                            cv2.putText(hoja,str(inicio+j+1),(x*64+3,y*112+12),0,.32,(255,255,255),1)
                        paginas.append({"jpeg":jpeg(hoja),"ancho":384,"alto":448,"recortes":len(r.muestras)})
                    self.revision={**paginas[0],"paginas":paginas}
        galeria = f"{self.prefijo}:galeria-{r.intentos}" if self.identificador is not None else None
        fin_calibracion = self.distancia.fin
        if self.usa_aruco:
            self.distancia.actualizar_aruco(frame,cajas,candidato,ahora,galeria)
        else:
            self.distancia.actualizar(cajas[candidato] if candidato is not None else None,
                                     frame.shape[1],frame.shape[0],ahora,galeria)
        if fin_calibracion is not None and self.distancia.fin is None:
            self.sesion.mensaje = ("Referencia guardada. Pulsa Iniciar seguimiento" if self.distancia.referencia
                                   else self.distancia.mensaje)
            guardar_json(self.carpeta/"calibracion-distancia.json",self.distancia.estado())
        self.secuencia += 1
        frame_id = f"{self.prefijo}:{self.secuencia}"
        self.historial.append({"frame_id":frame_id,"tiempo":ahora,"cajas":list(cajas)})
        seleccionado = self.indice if self.seleccion.caja is not None else None
        self.snapshot = {"frame_id":frame_id,"jpeg":jpeg(frame),"ancho":frame.shape[1],
            "alto":frame.shape[0],"cajas":cajas,"seleccionado":seleccionado,
            "objetivo":candidato if siguiendo else None,"candidato_identidad":candidato,
            "distancias":distancias,"motivo":motivo,"distancia":self.distancia.estado(),
            "estado":self.estado(ahora)}
        if self.publicador_ros is not None:
            from software.comunicacion.vision_ros import observacion
            if captura_ns is None:
                raise ValueError("ROS necesita marca temporal tomada al capturar, antes de inferencia")
            galeria = f"{self.prefijo}:galeria-{r.intentos}" if self.identificador is not None else None
            self.publicador_ros.publicar(observacion(self.snapshot,self.prefijo,captura_ns,galeria))
        if self.webrtc is not None:
            self.webrtc.publish(frame,cajas,seleccionado,candidato if siguiendo else None,
                                {"control":self.snapshot["estado"].get("control"),"distancia":self.distancia.estado()})
        return self.snapshot

    def ejecutar(self):
        captura = None
        log = None
        try:
            from .detector_openvino import DetectorOpenVINO, descargar
            ruta = REPO/"modelos/pesos/person-detection-0202/person-detection-0202.xml"
            if self.args.descargar_modelo:
                descargar(ruta.parent)
            detector = DetectorOpenVINO(ruta,self.args.confianza,self.args.hilos)
            captura = abrir_camara(self.args)
            giro = GIROS_CAMARA.get(self.args.giro_camara)
            guardar_json(self.carpeta/"configuracion.json",{
                **{k:str(v) if isinstance(v,Path) else v for k,v in vars(self.args).items()},
                "captura":foto_parametros(captura),
                "runtime":detector.metadata,"commit":commit_local(),"movimiento_habilitado":False})
            log = (self.carpeta/"decisiones-movil.jsonl").open("w",encoding="utf-8")
            while not self.stop.is_set():
                inicio = time.monotonic()
                ok,frame = captura.read()
                if not ok:
                    raise RuntimeError("La camara dejo de entregar imagenes")
                captura_ns = time.time_ns()  # Recepcion del frame; no tiempo del sensor USB.
                # Un solo espacio de coordenadas para detección, distancia y vídeo.
                if giro is not None:
                    frame = cv2.rotate(frame, giro)
                cajas = detectar(frame,detector)
                with self.lock:
                    snap = self.procesar(frame,cajas,time.monotonic(),captura_ns=captura_ns)
                    log.write(json.dumps({k:v for k,v in snap.items() if k!="jpeg"})+"\n")
                    log.flush()
                    self.latencia_ms = (time.monotonic()-inicio)*1000
                self.stop.wait(max(0,1/self.args.fps_proceso-(time.monotonic()-inicio)))
                self.tempos.append(time.monotonic()-inicio)
                self.fps = len(self.tempos)/sum(self.tempos)
        except Exception as error:
            with self.lock:
                self.error = str(error)
                guardar_json(self.carpeta/"error.json",{"error":str(error)})
        finally:
            if captura is not None:
                captura.release()
            if log:
                log.close()
            self._limpiar()
            guardar_json(self.carpeta/"acciones.json",self.sesion.eventos)


def manejador(banco):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def setup(self):
            super().setup()
            self.connection.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
            self.connection.settimeout(10)

        def log_message(self, formato, *args):
            pass

        def responder(self,codigo,datos):
            self.enviar(codigo,json.dumps(datos).encode(),"application/json; charset=utf-8")

        def enviar(self,codigo,contenido,tipo,metadata=None):
            self.send_response(codigo)
            self.send_header("Content-Type",tipo)
            if metadata is not None:
                self.send_header("X-Lumi-Metadata",json.dumps(metadata,ensure_ascii=True,separators=(",",":")))
            self.send_header("Content-Length",str(len(contenido)))
            self.send_header("Cache-Control","no-store")
            self.end_headers()
            try:
                self.wfile.write(contenido)
            except (BrokenPipeError,ConnectionResetError):
                pass

        def do_GET(self):
            with banco.lock:
                if self.path == "/api/webrtc/estado":
                    datos = banco.webrtc.status() if banco.webrtc else {"habilitado":False}
                elif self.path == "/api/estado":
                    datos = banco.estado()
                elif self.path in ("/api/vision/frame","/api/vision/frame.jpg"):
                    datos = banco.snapshot if banco.estado()["camara_activa"] else None
                    if datos:
                        datos = {**datos,"estado":banco.estado()}
                elif self.path == "/api/vision/revision":
                    datos = banco.revision
                else:
                    return self.responder(404,{"error":"Ruta no disponible"})
            if self.path == "/api/vision/frame.jpg" and datos:
                metadata={k:v for k,v in datos.items() if k!="jpeg"}
                self.enviar(200,base64.b64decode(datos["jpeg"]),"image/jpeg",metadata)
            else:
                self.responder(200 if datos else 503,datos or {"error":banco.error or "Preparando camara o revision"})

        def do_POST(self):
            controles=("/api/control/modo","/api/control/habilitar","/api/control/manual","/api/control/parar")
            if self.path not in ("/api/enrolamiento","/api/vision/seleccionar","/api/webrtc/offer","/api/webrtc/cerrar","/api/calibracion-distancia")+controles:
                self.close_connection = True
                return self.responder(403,{"error":"Movimiento restringido; este servidor es solo de vision"})
            try:
                longitud = int(self.headers.get("Content-Length","0"))
                limite = 131072 if self.path in ("/api/webrtc/offer","/api/calibracion-distancia") else 4096
                if not 0 < longitud <= limite:
                    raise ValueError("Solicitud invalida")
                datos = json.loads(self.rfile.read(longitud))
                if not isinstance(datos,dict):
                    raise ValueError("Se requiere objeto JSON")
                if self.path in controles:
                    if not banco.operativo or banco.publicador_ros is None:
                        return self.responder(403,{"error":"Reiniciar con --ros-operativo para controlar"})
                    datos["accion"]=self.path.rsplit("/",1)[1]
                    resultado=banco.publicador_ros.solicitar(datos)
                    return self.responder(200,resultado)
                if self.path=="/api/calibracion-distancia":
                    datos["accion"]="validar_distancia" if datos.get("accion")=="validar" else "calibrar_distancia"
                if banco.operativo and self.path in ("/api/enrolamiento","/api/vision/seleccionar","/api/calibracion-distancia"):
                    banco.publicador_ros.detener_y_confirmar()
                if self.path.startswith("/api/webrtc/"):
                    if banco.webrtc is None:
                        return self.responder(503,{"error":"Reinicia servidor con --webrtc e instala requirements-webrtc.txt"})
                    if self.path.endswith("offer"):
                        return self.responder(200,banco.webrtc.offer(datos))
                    banco.webrtc.close_peer(datos.get("sesion",""))
                    return self.responder(200,{"ok":True})
                if self.path.endswith("seleccionar"):
                    datos["accion"] = "seleccionar"
                evento,respuesta = threading.Event(),{}
                banco.cola.put_nowait((datos,time.monotonic()+1.5,evento,respuesta))
                if not evento.wait(4):
                    return self.responder(503,{"error":"Vision ocupada; revisa estado antes de reintentar"})
                self.responder(200 if respuesta["ok"] else 409,respuesta)
            except (ValueError,RuntimeError,queue.Full) as error:
                self.close_connection = True
                self.responder(400,{"error":str(error)})
    return Handler


def atender_hasta_fin(server, banco, hilo):
    """No conservar un servidor vacio cuando el hilo de camara falla o termina."""
    server.timeout = .2
    while hilo.is_alive() and not banco.stop.is_set() and banco.error is None:
        server.handle_request()
    if banco.error is not None:
        raise RuntimeError('Vision detenida: ' + banco.error +
                           '. Conectar/revisar camara y reiniciar LUMI.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host",default="0.0.0.0")
    parser.add_argument("--puerto",type=int,default=8080)
    parser.add_argument("--camara",type=int,default=0)
    parser.add_argument("--giro-camara",type=int,choices=(0,*GIROS_CAMARA),default=0,
                        help="Rotacion horaria de imagen en grados antes de detectar y transmitir")
    parser.add_argument("--perfil-histograma", choices=("clasico","ropa"), default="clasico")
    parser.add_argument("--calibracion-aruco", type=Path)
    parser.add_argument("--aruco-lado-m", type=float, default=.18)
    parser.add_argument("--aruco-id", type=int, choices=range(50), default=0)
    parser.add_argument("--metodo",choices=("histograma","cnn_reid"),default="histograma")
    parser.add_argument("--parametros",help="umbrales.json o auto")
    parser.add_argument("--umbral",type=float)
    parser.add_argument("--margen",type=float)
    ros = parser.add_mutually_exclusive_group()
    ros.add_argument("--ros-operativo",action="store_true",help="Gateway ROS operativo, requiere supervisor y puente L2")
    ros.add_argument("--ros-simulacion",action="store_true",
                        help="Publicar observaciones ROS; reanudacion manual, sin ESP ni motores")
    parser.add_argument("--webrtc",action="store_true",help="Video local VP8 por WebRTC/UDP50000-50009")
    parser.add_argument("--sin-preparar-red",action="store_true",help="Omitir reparacion de firewall ya hecha por launcher o para diagnostico")
    parser.add_argument("--descargar-modelo",action="store_true")
    parser.add_argument("--descargar-cnn",action="store_true")
    args = parser.parse_args()
    publicador_ros = None
    hilo = None
    args.hilos,args.ancho,args.alto,args.fps,args.fps_proceso,args.confianza = 2,640,480,15,10,.6
    try:
        if not 1<=args.puerto<=65535 or args.camara<0:
            raise ValueError("Puerto o camara fuera de rango")
        if (args.ros_simulacion or args.ros_operativo) and args.metodo != "histograma":
            raise ValueError("La integracion ROS operativa utiliza histograma")
        if args.metodo=="cnn_reid":
            from .reid_openvino import configuracion, descargar
            args.cnn = configuracion(descargar() if args.descargar_cnn else None)
        cargar_parametros(args)
        if args.umbral is None:
            if args.metodo=="cnn_reid":
                raise ValueError("CNN necesita --parametros auto o --umbral calibrado")
            args.umbral = .45
        if args.margen is None:
            args.margen = .08
        limite = 2 if args.metodo=="cnn_reid" else 1
        if not math.isfinite(args.umbral) or not 0<=args.umbral<=limite or not math.isfinite(args.margen) or args.margen<0:
            raise ValueError("Umbral o margen fuera de rango")
        if not args.sin_preparar_red:
            if sys.platform=="linux" and (args.host!="0.0.0.0" or args.puerto!=8080):
                raise ValueError("Red automatica: usar --host 0.0.0.0 --puerto 8080; para otro destino usar --sin-preparar-red")
            from herramientas.red_robot import preparar_red
            preparar_red()
        cv2.setNumThreads(1)
        carpeta = REPO/"datos/enrolamientos"/datetime.now().strftime("movil-%Y%m%d-%H%M%S-%f")
        carpeta.mkdir(parents=True)
        banco = BancoVision(args,carpeta)
        if args.ros_simulacion or args.ros_operativo:
            if args.ros_operativo:
                from software.comunicacion.gateway_ros import GatewayOperativo
                publicador_ros = GatewayOperativo()
            else:
                from software.comunicacion.vision_ros import PublicadorVision
                publicador_ros = PublicadorVision()
            banco.publicador_ros = publicador_ros
        if args.webrtc:
            try:
                from .video_webrtc import WebRTCService
            except ImportError as error:
                raise RuntimeError("Instala software/percepcion/requirements-webrtc.txt") from error
            banco.webrtc = WebRTCService()
        try:
            server = ThreadingHTTPServer((args.host,args.puerto),manejador(banco))
        except OSError:
            if banco.webrtc is not None:
                banco.webrtc.close()
            raise
        server.daemon_threads = True
        hilo = threading.Thread(target=banco.ejecutar,daemon=True)
        hilo.start()
        print(f"NUC vision {args.host}:{args.puerto}. ROS operativo={args.ros_operativo}. Datos: {carpeta}",flush=True)
        try:
            atender_hasta_fin(server,banco,hilo)
        except KeyboardInterrupt:
            pass
        finally:
            banco.stop.set()
            server.server_close()
            hilo.join(timeout=10)
            if banco.webrtc is not None:
                banco.webrtc.close()
    except (ValueError,OSError,RuntimeError) as error:
        parser.exit(1,f"Error: {error}\n")
    finally:
        if publicador_ros is not None and (hilo is None or not hilo.is_alive()):
            publicador_ros.close()


if __name__=="__main__":
    main()
