"""Mando de banco por pulsaciones temporizadas. No requiere ROS ni la app."""
import argparse
import os
import sys
import time
from contextlib import contextmanager


@contextmanager
def teclado():
    if os.name == 'nt':
        import msvcrt
        def leer():
            if not msvcrt.kbhit():
                return None
            c = msvcrt.getwch()
            if c in ('\x00', '\xe0'):
                msvcrt.getwch()
                return None
            return c
        yield leer
    else:
        import select
        import termios
        import tty
        if not sys.stdin.isatty():
            raise RuntimeError('Ejecutar desde una terminal interactiva')
        fd = sys.stdin.fileno()
        anterior = termios.tcgetattr(fd)
        try:
            tty.setcbreak(fd)
            yield lambda: sys.stdin.read(1) if select.select([sys.stdin], [], [], 0)[0] else None
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, anterior)


def comando(c):
    if c in ('\r', '\n'):
        return b'L'
    if c == ' ':
        return b'R'
    return {'w': b'W', 's': b'S', 'a': b'A', 'd': b'D', 'x': b'X'}.get(c.lower())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--puerto', required=True, help='COM7 o /dev/ttyACM0, comprobar puerto real')
    args = p.parse_args()
    import serial
    print('Abrir puerto puede reiniciar ESP. Debe estar detenido al arrancar.')
    with serial.Serial(args.puerto, 115200, timeout=0, write_timeout=.2) as esp:
        try:
            time.sleep(2)
            esp.write(b'X')
            print('W adelante | S atras | A/D curva | Espacio giro derecha | Enter giro izquierda')
            print('X parar | Q/Esc salir | BOOT cancela en ESP')
            print('Cada pulsacion dura hasta 350 ms; la repeticion del teclado renueva el pulso.')
            orden, limite, ultimo = b'X', 0., 0.
            with teclado() as leer:
                while True:
                    ahora = time.monotonic()
                    c = leer()
                    if c is not None:
                        if c in ('q', 'Q', '\x1b', '\x03'):
                            break
                        nueva = comando(c)
                        orden = nueva or b'X'
                        limite = ahora + .35 if orden != b'X' else 0
                    if ahora >= limite:
                        orden = b'X'
                    if ahora-ultimo >= .05:
                        if esp.write(orden) != 1:
                            raise RuntimeError('Escritura serie incompleta')
                        ultimo = ahora
                    datos = esp.read(esp.in_waiting)
                    if datos:
                        print(datos.decode(errors='replace'), end='', flush=True)
                    time.sleep(.005)
        except KeyboardInterrupt:
            pass
        finally:
            try:
                esp.write(b'X')
                esp.flush()
            except (OSError, serial.SerialException):
                pass  # El watchdog de firmware corta si no llegan comandos.


if __name__ == '__main__':
    main()
