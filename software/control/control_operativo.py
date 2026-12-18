"""Autoridad unica de mando. Logica comprobable sin ROS ni hardware."""
import math
import uuid
from .direccion_simulada import DireccionSimulada


def entero(v, lo, hi):
    return type(v) is int and lo <= v <= hi


class ControlOperativo:
    def __init__(self, perfil='simulacion', limite=600, *, ensayo_elevado=False, retroceso_aruco=False):
        if perfil not in ('simulacion','seco','potencia') or not entero(limite,1,1000):
            raise ValueError('Perfil/limite invalido')
        if type(ensayo_elevado) is not bool or (ensayo_elevado and perfil!='potencia'):
            raise ValueError('Ensayo elevado requiere perfil potencia explicito')
        self.ensayo_elevado=ensayo_elevado
        if type(retroceso_aruco) is not bool: raise ValueError('Retroceso ArUco debe ser booleano')
        self.retroceso_aruco=retroceso_aruco
        self.retroceso_desde=None
        self.intencion='Detenido'
        self.pedido=(0,0)
        self.perfil, self.limite = perfil, limite
        self.sesion = uuid.uuid4().hex
        self.modo = 'detenido'
        self.habilitado = False
        self.rearme_id = None
        self.obs = self.base = None
        self.obs_t = self.base_t = -1e9
        self.ultima_obs = {}
        self.base_boot = None
        self.manual = (0,0)
        self.gesto = None
        self.gestos = {}
        self.manual_t = -1e9
        self.avanzando = False
        self.direccion = DireccionSimulada(entrada_izquierda=.40, entrada_derecha=.60)
        self.secuencia = 0
        self.motivo = 'arranque'
        self.motivo_desarme = None
        self.rearme_visto = False
        self.rearme_desde = -1e9
        self.resultados = {}
        self.percepcion_sesion = None

    def parar(self, motivo='parada'):
        if self.habilitado:
            self.motivo_desarme = motivo
        self.habilitado = False
        self.rearme_id = None
        self.rearme_visto = False
        self.manual = (0,0)
        if self.gesto:
            self.gestos[self.gesto] = (self.gestos.get(self.gesto,(0,False))[0], True)
        self.gesto = None
        self.avanzando = False
        self.direccion.actualizar(None,1)
        self.retroceso_desde=None
        self.motivo = motivo
        self.intencion='Detenido'
        self.pedido=(0,0)

    def proximidad_retroceso(self, o, *, espera=False):
        if not self.retroceso_aruco or o.get('fuente_distancia')!='aruco': return False
        if o.get('estado') not in ('siguiendo','perdido'): return False
        p=o.get('aruco_proximidad')
        if not isinstance(p,dict) or p.get('valida') is not True or p.get('vinculado') is not True: return False
        if not o.get('galeria') or p.get('galeria')!=o['galeria']: return False
        if not o.get('calibracion_id') or p.get('calibracion_id')!=o['calibracion_id']: return False
        if not entero(p.get('marker_id'),0,49) or not entero(o.get('marker_id'),0,49) or p['marker_id']!=o['marker_id']: return False
        valores=(p.get('distancia_m'),p.get('distancia_instantanea_m'))
        umbral=1.5 if espera else (1.3 if self.retroceso_desde is not None else 1.2)
        return all(type(x) in (int,float) and math.isfinite(x) and .3<=x<umbral for x in valores)

    def observar(self, d, ahora_ns, ahora):
        try:
            if not isinstance(d,dict) or d.get('v') != 1 or d.get('metodo') != 'histograma':
                raise ValueError('observacion_invalida')
            if not entero(d.get('captura_unix_ns'),1,2**63-1) or not 0 <= (ahora_ns-d['captura_unix_ns'])/1e9 < .35:
                raise ValueError('observacion_caducada')
            sesion, seq = d.get('sesion'), d.get('secuencia')
            if not isinstance(sesion,str) or not entero(seq,1,2**63-1) or seq <= self.ultima_obs.get(sesion,0):
                raise ValueError('observacion_repetida')
            if type(d.get('identidad_valida')) is not bool:
                raise ValueError('identidad_invalida')
            if d['identidad_valida']:
                x=d.get('x_normalizada')
                if type(x) not in (int,float) or not math.isfinite(x) or not 0 <= x <= 1:
                    raise ValueError('posicion_invalida')
            self.ultima_obs[sesion] = seq
            fuente = d.get('fuente_distancia', 'altura')
            limites = (.30,.70,.35,.65) if fuente == 'aruco' else (.40,.60,.43,.57)
            actuales = (self.direccion.entrada_izquierda,self.direccion.entrada_derecha,
                        self.direccion.retorno_izquierda,self.direccion.retorno_derecha)
            if actuales != limites:
                self.direccion.actualizar(None,1)
                (self.direccion.entrada_izquierda,self.direccion.entrada_derecha,
                 self.direccion.retorno_izquierda,self.direccion.retorno_derecha) = limites
            clave=(sesion,d.get('galeria'),fuente,d.get('calibracion_id'))
            if self.percepcion_sesion is not None and clave != self.percepcion_sesion:
                self.parar('galeria_o_vision_cambiada')
            self.percepcion_sesion=clave
            self.obs, self.obs_t = dict(d), ahora
            if d.get('estado') in ('preparando','enrolando','procesando','revision') or d.get('calibrando'):
                self.parar('enrolamiento_o_calibracion')
                self.modo='detenido'
            elif self.modo == 'seguimiento' and (not d['identidad_valida'] or d.get('estado') != 'siguiendo'):
                if not (self.habilitado and not d['identidad_valida'] and self.proximidad_retroceso(d,espera=True)):
                    self.parar('objetivo_perdido_o_ambiguo')
                    self.modo='perdido'
        except (ValueError,TypeError,KeyError) as e:
            self.obs=None
            self.parar(str(e))
            if self.modo == 'seguimiento': self.modo='perdido'

    def feedback(self, d, ahora):
        from software.comunicacion.protocolo_l2 import validar_estado
        validar_estado(d)
        if self.base_boot is not None and self.base_boot != d['boot']:
            self.parar('reinicio_esp')
        self.base_boot=d['boot']
        self.base, self.base_t = dict(d), ahora
        # armed por si solo puede pertenecer a un rearme anterior o a un ACK en transito.
        if (self.habilitado and d['armed'] and d.get('rearme_confirmado') is True
                and d.get('rearme_id') == self.rearme_id):
            self.rearme_visto=True
            if self.modo == 'manual': self.motivo='manual_habilitado'
        if self.habilitado and self.rearme_visto and not d['armed']:
            self.parar('base_desarmada')

    def fresca(self, ahora_ns, ahora):
        return (self.obs is not None and 0 <= ahora-self.obs_t < .35 and
                0 <= (ahora_ns-self.obs['captura_unix_ns'])/1e9 < .35)

    def solicitar(self, d, ahora_ns, ahora):
        identificador=d.get('id')
        if not isinstance(identificador,str) or not 1 <= len(identificador) <= 128:
            return {'ok':False,'error':'ID de solicitud invalido','id':identificador}
        if identificador in self.resultados:
            return self.resultados[identificador]
        try:
            accion=d.get('accion')
            if accion == 'parar':
                origen=d.get('origen','operador')
                permitidos={'operador','boton_detener','desconexion_app','app_segundo_plano',
                    'error_estado_app','video_no_reciente','conexion_no_disponible',
                    'error_mando','error_seguimiento','calibracion','enrolamiento'}
                if origen not in permitidos: raise ValueError('Origen de parada invalido')
                self.parar(origen); self.modo='detenido'
            else:
                if d.get('sesion_control') != self.sesion:
                    raise ValueError('Sesion de control antigua')
                if not entero(d.get('emitido_unix_ns'),1,2**63-1) or not 0 <= (ahora_ns-d['emitido_unix_ns'])/1e9 < .3:
                    raise ValueError('Solicitud caducada')
                if accion == 'modo':
                    modo=d.get('modo')
                    if modo not in ('manual','seguimiento','detenido'):
                        raise ValueError('Modo invalido')
                    if modo != self.modo:
                        self.parar('cambio_modo'); self.modo=modo
                elif accion == 'habilitar':
                    if self.habilitado: raise ValueError('Ya habilitado')
                    if self.modo not in ('manual','seguimiento') or not self.fresca(ahora_ns,ahora):
                        raise ValueError('Modo o camara no vigente')
                    if self.obs.get('estado') in ('preparando','enrolando','procesando','revision') or self.obs.get('calibrando'):
                        raise ValueError('Captura/revision activa')
                    if self.base is None or not 0 <= ahora-self.base_t < .2:
                        raise ValueError('Sin base vigente')
                    if self.limite > self.base['max_duty']:
                        raise ValueError('Firmware limita PWM a '+str(self.base['max_duty']/10)+'%; actualizar ESP o reducir --limite')
                    if self.perfil != 'potencia' and not self.base['dry_run']:
                        raise ValueError('Firmware de potencia en perfil sin potencia')
                    if self.perfil == 'potencia' and self.base['dry_run']:
                        raise ValueError('Firmware sin potencia: usar perfil seco')
                    if self.modo=='seguimiento' and (not self.obs['identidad_valida'] or self.obs.get('estado')!='siguiendo'):
                        raise ValueError('Iniciar/reanudar primero la sesion visual')
                    self.habilitado=True; self.rearme_id=uuid.uuid4().hex; self.rearme_visto=False; self.rearme_desde=ahora
                    self.motivo='confirmando_rearme'; self.motivo_desarme=None
                    self.manual=(0,0); self.gesto=None; self.manual_t=ahora
                elif accion=='manual':
                    if not self.habilitado or self.modo!='manual' or d.get('rearme_id')!=self.rearme_id:
                        raise ValueError('Mando deshabilitado o rearme antiguo')
                    g, seq=d.get('gesto'), d.get('seq')
                    if not isinstance(g,str) or not 1 <= len(g) <= 100 or not entero(seq,1,2**31-1):
                        raise ValueError('Gesto invalido')
                    prev, cerrado=self.gestos.get(g,(0,False))
                    if cerrado or seq<=prev:
                        raise ValueError('Gesto cerrado o secuencia antigua')
                    i,r=d.get('izquierda'),d.get('derecha')
                    if not entero(i,-self.limite,self.limite) or not entero(r,-self.limite,self.limite):
                        raise ValueError('Duty invalido')
                    if self.gesto is not None and self.gesto!=g and (i or r):
                        raise ValueError('Otro gesto sigue activo')
                    self.gestos[g]=(seq,not(i or r))
                    self.gesto=g if i or r else None
                    self.manual=(i,r); self.manual_t=ahora
                else:
                    raise ValueError('Accion desconocida')
            res={'ok':True,'id':identificador,'aceptada':True}
        except (ValueError,TypeError,KeyError) as e:
            res={'ok':False,'id':identificador,'error':str(e)}
        self.resultados[identificador]=res
        if len(self.resultados)>256: self.resultados.pop(next(iter(self.resultados)))
        return res

    def evaluar(self, ahora_ns, ahora):
        i=r=0
        self.intencion='Detenido'
        if self.habilitado:
            if not self.rearme_visto and ahora-self.rearme_desde>=.5:
                self.parar('rearme_no_confirmado')
            elif self.base is None or not 0 <= ahora-self.base_t < .2:
                self.parar('sin_feedback_base')
            elif not self.fresca(ahora_ns,ahora):
                self.parar('camara_caducada')
                if self.modo=='seguimiento': self.modo='perdido'
            elif self.modo=='manual':
                if self.gesto and ahora-self.manual_t>=.3:
                    self.parar('gesto_caducado')
                else:
                    i,r=self.manual
                    self.intencion='Mando manual' if i or r else 'Manual listo'
            elif self.modo=='seguimiento':
                o=self.obs
                if self.proximidad_retroceso(o):
                    if self.perfil=='potencia' and not self.ensayo_elevado and o.get('distancia_validada') is not True:
                        self.motivo='validacion_distancia_pendiente'
                        self.intencion='Detener: falta validacion de distancia'
                    else:
                        if self.retroceso_desde is None:self.retroceso_desde=ahora
                        if ahora-self.retroceso_desde>=2.:
                            self.parar('limite_retroceso_aruco')
                            self.modo='perdido'
                        else:
                            i=r=-min(self.limite,600)
                            self.avanzando=False
                            self.direccion.actualizar(None,1)
                            self.motivo='retroceso_proximidad_aruco'
                            self.intencion='Retroceder por proximidad ArUco'
                elif not o['identidad_valida'] or o.get('estado')!='siguiendo':
                    if self.retroceso_desde is None and self.proximidad_retroceso(o,espera=True):
                        self.retroceso_desde=None
                        self.avanzando=False
                        self.direccion.actualizar(None,1)
                        self.motivo='espera_proximidad_aruco'
                        self.intencion='Detenido: proximidad ArUco sin identidad corporal'
                    else:
                        self.parar('objetivo_perdido'); self.modo='perdido'
                else:
                    self.retroceso_desde=None
                    d=o.get('distancia_m'); raw=o.get('distancia_instantanea_m')
                    bloqueo = None
                    medida_valida = o.get('distancia_m_valida') is True and all(
                        type(valor) in (int, float) and math.isfinite(valor) for valor in (d, raw))
                    if not medida_valida:
                        motivo_distancia = o.get('motivo_distancia')
                        bloqueo = motivo_distancia if isinstance(motivo_distancia, str) and motivo_distancia else 'distancia_invalida'
                    elif raw <= (1.3 if o.get('fuente_distancia') == 'aruco' else 1.2) or d < (1.3 if o.get('fuente_distancia') == 'aruco' else 1.2):
                        bloqueo = 'objetivo_demasiado_cerca'
                    elif max(d, raw) > 2.2:
                        bloqueo = 'objetivo_fuera_de_rango'
                    elif o.get('recorte_lateral') is True and (
                        not self.ensayo_elevado or
                        self.direccion.entrada_izquierda <= o['x_normalizada'] <= self.direccion.entrada_derecha
                    ):
                        bloqueo = 'recorte_lateral'
                    if bloqueo:
                        self.avanzando = False
                        self.motivo = bloqueo
                        self.intencion = 'Detener: ' + bloqueo.replace('_', ' ')
                        self.direccion.actualizar(None, 1)
                    elif self.perfil=='potencia' and o.get('distancia_validada') is not True and not self.ensayo_elevado:
                        self.avanzando=False; self.motivo='validacion_distancia_pendiente'
                        self.intencion='Detener: falta validacion de distancia'
                    elif self.ensayo_elevado and not o.get('calibracion_id'):
                        self.avanzando=False; self.motivo='calibracion_requerida'
                        self.intencion='Detener: calibrar a 1,5 m'
                    else:
                        x=o['x_normalizada']
                        zona=self.direccion.actualizar((x,0,x,1),1)['zona']
                        # Conservar la demanda longitudinal mientras corregimos el rumbo.
                        if d <= 1.5 or raw <= 1.5 or o.get('recorte_lateral') is True:
                            self.avanzando = False
                        elif d > 1.8:
                            self.avanzando = True

                        duty = self.limite
                        if o.get('fuente_distancia') == 'aruco':
                            distancia_control = min(d, raw)
                            proporcion = min(1., max(0., (distancia_control - 1.3) / .5))
                            duty = round(self.limite * proporcion)
                            self.avanzando = duty > 0

                        self.motivo = 'objetivo_valido'
                        if zona == 'izquierda':
                            r = duty
                            self.intencion = 'Girar izquierda'
                        elif zona == 'derecha':
                            i = duty
                            self.intencion = 'Girar derecha'
                        elif self.avanzando:
                            i = r = duty
                            self.intencion = 'Avanzar'
                        else:
                            self.motivo = 'distancia_en_banda'
                            self.intencion = 'Alineado: avance al superar 1,8 m'
        # Autorizar no implica confirmar recepcion: durante rearme mantener consigna cero.
        if not self.habilitado or not self.rearme_visto:
            i=r=0
            self.intencion='Confirmando rearme' if self.habilitado else 'Detenido'
        self.pedido=(i,r)
        self.secuencia+=1
        return dict(v=2,sesion=self.sesion,secuencia=self.secuencia,emitido_unix_ns=ahora_ns,
                    habilitar=self.habilitado,rearme_id=self.rearme_id,izquierda=i,derecha=r)

    def estado(self, ahora):
        base=self.base if self.base is not None and 0 <= ahora-self.base_t < .2 else None
        vision = None
        if self.obs is not None:
            vision = {campo: self.obs.get(campo) for campo in (
                'frame_id', 'identidad_valida', 'caja', 'x_normalizada', 'motivo', 'motivo_distancia',
                'distancia_m', 'distancia_instantanea_m', 'distancia_m_valida', 'distancia_validada', 'recorte_lateral', 'fuente_distancia', 'marker_id','aruco_proximidad')}
            vision['edad_recepcion_ms'] = round((ahora-self.obs_t)*1000)
        return dict(v=1,sesion_control=self.sesion,modo=self.modo,habilitado=self.habilitado,
                    rearme_id=self.rearme_id,perfil=self.perfil,motivo=self.motivo,base=base,
                    rearme_confirmado=self.habilitado and self.rearme_visto,motivo_desarme=self.motivo_desarme,
                    ensayo_elevado=self.ensayo_elevado,retroceso_aruco=self.retroceso_aruco,
                    retroceso_activo=self.retroceso_desde is not None,zona=self.direccion.zona,intencion=self.intencion,
                    izquierda=self.pedido[0],derecha=self.pedido[1],
                    distancia_objetivo_m=1.5,distancia_min_m=1.3 if self.obs and self.obs.get("fuente_distancia")=="aruco" else 1.2,distancia_inicio_avance_m=1.8,
                    zona_entrada_izquierda=self.direccion.entrada_izquierda,
                    zona_entrada_derecha=self.direccion.entrada_derecha,
                    zona_retorno_izquierda=self.direccion.retorno_izquierda,
                    zona_retorno_derecha=self.direccion.retorno_derecha,
                    vision=vision, limite_pwm=self.limite,vision_estado=self.obs.get("estado") if self.obs else None,movimiento_habilitado=bool(self.habilitado and base and base['armed'] and not base['dry_run']))
