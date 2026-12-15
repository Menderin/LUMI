"""Distancia monocular calibrada por galeria; no identifica obstaculos."""
import math
import statistics
import uuid
from collections import deque


class DistanciaVisual:
    def __init__(self):
        self.reiniciar()

    def reiniciar(self):
        self.id = uuid.uuid4().hex
        self.galeria = None
        self.geometria = None
        self.fin = None
        self.minimo_hasta = None
        self.alturas = []
        self.referencia = None
        self.origen = None
        self.previa = None
        self.recorte_previo = False
        self.historial = deque(maxlen=3)
        self.validada = False
        self.mensaje = 'Sin calibracion'
        self.ultimo = self.invalida('sin_calibracion')

    def invalida(self, motivo):
        return dict(distancia_m=None, distancia_instantanea_m=None, distancia_m_valida=False,
                    distancia_validada=self.validada, calibracion_id=self.id, motivo_distancia=motivo)

    def iniciar(self, ahora, galeria, geometria):
        if not galeria:
            raise ValueError('Primero aprobar galeria e identificar objetivo')
        self.reiniciar()
        self.galeria, self.geometria = galeria, tuple(geometria)
        self.minimo_hasta, self.fin = ahora + 3, ahora + 8
        self.origen = 'calibracion_separada_1.5m'
        self.mensaje = 'Quieto a 1,5 m, con cabeza y pies visibles, hasta guardar la referencia'

    def aprobar_enrolamiento(self, alturas, galeria, geometria):
        """Referencia declarada a 1,5 m; solo muestras previas al giro."""
        self.reiniciar()
        self.alturas = list(alturas)
        self.galeria, self.geometria = galeria, tuple(geometria)
        self.origen = 'preparacion_enrolamiento_1.5m'
        if len(self.alturas) < 20 or any(type(h) not in (int,float) or
                not math.isfinite(h) or h <= 0 for h in self.alturas):
            self.mensaje = 'Faltan 20 cajas completas antes del giro. Recalibrar quieto a 1,5 m'
            return False
        self.referencia = statistics.median(self.alturas)
        self.mensaje = 'Referencia a 1,5 m tomada antes del giro; pendiente validacion en suelo'
        return True

    @staticmethod
    def altura_usable(caja, ancho, alto, *, margen_lateral=5):
        usable = (caja is not None and len(caja) == 4 and
                  all(type(v) in (int,float) and math.isfinite(v) for v in caja) and
                  caja[0] >= margen_lateral and caja[1] >= 5 and caja[2] <= ancho-margen_lateral and caja[3] <= alto-5 and
                  caja[2] > caja[0] and caja[3] > caja[1])
        return caja[3]-caja[1] if usable else None

    def actualizar(self, caja, ancho, alto, ahora, galeria):
        if self.galeria and (galeria != self.galeria or (ancho, alto) != self.geometria):
            self.reiniciar()
        altura_completa = self.altura_usable(caja, ancho, alto)
        if self.fin is not None:
            if ahora < self.fin and altura_completa is not None:
                self.alturas.append(altura_completa)
            if ahora >= self.fin or (ahora >= self.minimo_hasta and len(self.alturas) >= 20):
                self.fin = None
                if len(self.alturas) >= 20:
                    self.referencia = statistics.median(self.alturas)
                    self.mensaje = 'Calibrado. Falta validacion supervisada para avance fisico'
                else:
                    self.mensaje = 'Fallo: menos de 20 recuadros validos. Repetir calibracion'
            self.ultimo = self.invalida('calibrando' if self.fin else 'calibracion_finalizada')
            return self.ultimo
        # El recorte lateral no elimina la altura, pero se marca para limitar la actuación.
        h = self.altura_usable(caja, ancho, alto, margen_lateral=0)
        if not self.referencia or h is None:
            self.previa = None
            self.historial.clear()
            if not self.referencia:
                motivo = 'sin_calibracion'
            elif caja is None:
                motivo = 'objetivo_sin_recuadro'
            elif len(caja) == 4 and all(type(v) in (int, float) and math.isfinite(v) for v in caja):
                if caja[1] < 5 and caja[3] > alto - 5:
                    motivo = 'cabeza_y_pies_al_borde'
                elif caja[1] < 5:
                    motivo = 'cabeza_al_borde'
                elif caja[3] > alto - 5:
                    motivo = 'pies_al_borde'
                else:
                    motivo = 'recuadro_no_valido'
            else:
                motivo = 'recuadro_no_valido'
            self.ultimo = self.invalida(motivo)
            return self.ultimo
        salto = self.previa is not None and abs(h-self.previa)/self.previa > .25
        self.previa = h
        if salto:
            self.historial.clear()
            self.ultimo = self.invalida('salto_altura')
            return self.ultimo
        recorte_lateral = altura_completa is None
        if recorte_lateral != self.recorte_previo:
            self.historial.clear()
        self.recorte_previo = recorte_lateral
        instantanea = 1.5*self.referencia/h
        self.historial.append(instantanea)
        if len(self.historial) < 3:
            self.ultimo = self.invalida('estabilizando')
        else:
            self.ultimo = dict(distancia_m=statistics.median(self.historial),
                distancia_instantanea_m=instantanea, distancia_m_valida=True,
                distancia_validada=self.validada, calibracion_id=self.id,
                recorte_lateral=recorte_lateral, motivo_distancia='estimacion_visual')
        return self.ultimo

    def aceptar_validacion(self, informe):
        self.validada = False
        if not isinstance(informe,dict):
            raise ValueError("Informe debe ser un objeto")
        if informe.get('calibracion_id') != self.id or not self.referencia:
            raise ValueError('Informe de otra calibracion')
        filas = informe.get('tomas', [])
        esperadas = {(d, r) for d in (1.2,1.5,1.8,2.2) for r in (1,2,3)}
        if not isinstance(filas,list) or len(filas)!=12 or any(not isinstance(x,dict) for x in filas):
            raise ValueError('Tomas invalidas')
        if any(type(x.get('real_m')) not in (int,float) or not math.isfinite(x['real_m']) or
               type(x.get('repeticion')) is not int for x in filas):
            raise ValueError('Referencia humana invalida')
        if {(x.get('real_m'),x.get('repeticion')) for x in filas} != esperadas:
            raise ValueError('Faltan tres tomas por distancia')
        for fila in filas:
            valores = fila.get('estimaciones', [])
            if not isinstance(valores,list) or len(valores) < 20 or any(type(v) not in (float,int) or not math.isfinite(v) for v in valores):
                raise ValueError('Toma insuficiente o invalida')
            if sum(abs(v-fila['real_m']) <= .2+1e-9 for v in valores)/len(valores) < .9:
                raise ValueError('Error de distancia excedido')
        o = informe.get('oclusiones', [])
        if not isinstance(o,list) or len(o) < 2 or any(not isinstance(x,dict) for x in o):
            raise ValueError('Oclusiones invalidas')
        if any(type(x.get('frames')) is not int or x['frames'] < 10 or
                              x.get('avances_indebidos') != 0 for x in o):
            raise ValueError('Falta validar oclusion sin avance indebido')
        self.validada = True
        self.mensaje = 'Validacion supervisada registrada para esta calibracion'
        return True

    def estado(self):
        return {**self.ultimo, 'calibracion_id':self.id, 'distancia_validada':self.validada,
                'calibrando':self.fin is not None, 'muestras_calibracion':len(self.alturas),
                'altura_referencia_px':self.referencia, 'origen':self.origen,
                'distancia_referencia_m':1.5, 'mensaje':self.mensaje}
