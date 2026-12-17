"""Estado de direccion visual, sin transporte ni actuacion."""
from dataclasses import dataclass


@dataclass
class DireccionSimulada:
    zona: str = "detenido"
    entrada_izquierda: float = .37
    entrada_derecha: float = .63
    retorno_izquierda: float = .43
    retorno_derecha: float = .57

    def actualizar(self, caja, ancho, *, buscando=False):
        if caja is None:
            self.zona = "buscando" if buscando else "detenido"
            return {"zona": self.zona, "x_normalizada": None,
                    "intencion": "Buscando objetivo" if buscando else "Detener / sin objetivo"}
        x = (caja[0] + caja[2]) / (2 * ancho)
        if x < self.entrada_izquierda:
            self.zona = "izquierda"
        elif x > self.entrada_derecha:
            self.zona = "derecha"
        elif self.zona == "izquierda" and x < self.retorno_izquierda:
            pass
        elif self.zona == "derecha" and x > self.retorno_derecha:
            pass
        else:
            self.zona = "centro"
        intencion = {"izquierda": "Girar izquierda", "derecha": "Girar derecha", "centro": "Alineado"}
        return {"zona": self.zona, "x_normalizada": x, "intencion": intencion[self.zona]}
