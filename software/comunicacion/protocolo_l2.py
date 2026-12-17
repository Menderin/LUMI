"""Contrato USB L2. Duty en milesimas, nunca m/s."""
import binascii
import json
import time


def frame(boot, seq, deadline, mode, left=0, right=0, limit=600):
    if any(type(x) is not int for x in (boot, seq, deadline, mode, left, right, limit)):
        raise ValueError("Campos L2 enteros")
    if not all(0 <= x <= 0xffffffff for x in (boot, seq, deadline)) or not 0 <= limit <= 1000:
        raise ValueError("Contador o limite invalido")
    if mode not in (0, 1, 2) or max(abs(left), abs(right)) > limit:
        raise ValueError("Modo o duty fuera de perfil")
    if mode != 2 and (left or right):
        raise ValueError("Parar/rearmar solo admite cero")
    body = f"L2 {boot} {seq} {deadline} {mode} {left} {right}".encode('ascii')
    return body + f" {binascii.crc_hqx(body, 0xffff):04X}\n".encode('ascii')


def validar_estado(d):
    if not isinstance(d, dict) or d.get('v') != 2:
        raise ValueError('Firmware incompatible: se requiere L2/v2')
    for k in ('boot', 'seq', 'uptime_ms'):
        if type(d.get(k)) is not int or not 0 <= d[k] <= 0xffffffff:
            raise ValueError('Telemetria L2 invalida')
    for k in ('armed', 'dry_run'):
        if type(d.get(k)) is not bool:
            raise ValueError('Flags L2 invalidos')
    if type(d.get('max_duty')) is not int or not 0 < d['max_duty'] <= 1000:
        raise ValueError('Limite L2 invalido')
    for k in ('left', 'right', 'applied_left', 'applied_right'):
        if type(d.get(k)) is not int or abs(d[k]) > d['max_duty']:
            raise ValueError('Duty en telemetria invalido')
    if d['dry_run'] and (d['applied_left'] or d['applied_right']):
        raise ValueError('Dry run no puede aplicar potencia')
    return d


class LinkL2:
    def __init__(self, port, *, serial_port=None):
        if serial_port is None:
            import serial
            serial_port = serial.Serial(port, 115200, timeout=0, write_timeout=.1)
        self.serial = serial_port
        self.state, self.boot = None, None
        self.received, self.seq = 0., 0
        self.buffer = bytearray()

    def poll(self):
        self.buffer.extend(self.serial.read(4096))
        if len(self.buffer) > 16384:
            raise RuntimeError('Telemetria excesiva')
        while b'\n' in self.buffer:
            raw, _, tail = self.buffer.partition(b'\n')
            self.buffer = bytearray(tail)
            try:
                d = json.loads(raw)
            except (ValueError, UnicodeError):
                continue  # Mensajes de arranque no renuevan frescura.
            validar_estado(d)
            if self.boot is not None and d['boot'] != self.boot:
                raise RuntimeError('ESP reiniciada: reiniciar puente y rearmar')
            self.boot, self.state, self.received = d['boot'], d, time.monotonic()
            self.seq = max(self.seq, d['seq'])
        return self.state

    def fresh(self):
        return self.state is not None and 0 <= time.monotonic()-self.received < .2

    def send(self, mode, left=0, right=0):
        if not self.fresh():
            raise RuntimeError('Sin telemetria vigente')
        self.seq += 1
        if self.seq > 0xffffffff:
            raise RuntimeError('Secuencia agotada')
        elapsed = int((time.monotonic()-self.received)*1000)
        deadline = (self.state['uptime_ms'] + elapsed + 180) & 0xffffffff
        payload = frame(self.boot, self.seq, deadline, mode, left, right, self.state['max_duty'])
        if self.serial.write(payload) != len(payload):
            raise RuntimeError('Escritura incompleta')
        return self.seq

    def close(self):
        try:
            if self.fresh():
                self.send(0)
        finally:
            self.serial.close()


class BaseSimulada:
    """Sustituto sin puerto serie para pruebas de cadena ROS; sin actuacion."""
    def __init__(self, *_):
        self.start = time.monotonic()
        self.state = dict(v=2, boot=1, seq=0, uptime_ms=0, armed=False,
                          dry_run=True, max_duty=600, left=0, right=0,
                          applied_left=0, applied_right=0, fault='arranque')
        self.last = self.start

    def poll(self):
        now = time.monotonic()
        self.state['uptime_ms'] = int((now-self.start)*1000) & 0xffffffff
        if now-self.last >= .25:
            self.state.update(armed=False, left=0, right=0, fault='caducidad')
        return dict(self.state)

    def fresh(self):
        return True

    def send(self, mode, left=0, right=0):
        frame(1, self.state['seq']+1, 0, mode, left, right, self.state['max_duty'])
        self.last = time.monotonic()
        self.state['seq'] += 1
        if mode == 0:
            self.state.update(armed=False, left=0, right=0, fault='parada')
        elif mode == 1:
            self.state.update(armed=True, left=0, right=0, fault='none')
        elif self.state['armed']:
            self.state.update(left=left, right=right, fault='none')
        return self.state['seq']

    def close(self):
        self.send(0)
