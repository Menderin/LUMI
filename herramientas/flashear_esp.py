"""Carga explicita L2: imagen combinada verificada, respaldo y comprobacion de perfil."""
import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
import re
import subprocess
import sys
import time
from datetime import datetime

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def imagen_verificada(carpeta, perfil):
    datos = json.loads((carpeta / 'manifest.json').read_text(encoding='utf-8'))
    if datos.get('chip') != 'esp32s3' or datos.get('offset') != 0:
        raise ValueError('Paquete incompatible: requiere ESP32-S3, imagen combinada en 0x0')
    entrada = datos['perfiles'][perfil]
    archivo = (carpeta / entrada['archivo']).resolve()
    if archivo.parent != carpeta.resolve():
        raise ValueError('Ruta de firmware fuera del paquete')
    contenido = archivo.read_bytes()
    if len(contenido) != entrada['bytes'] or hashlib.sha256(contenido).hexdigest() != entrada['sha256']:
        raise ValueError('Firmware incompleto o alterado; volver a extraer el paquete')
    if not contenido or contenido[0] != 0xE9:
        raise ValueError('Imagen ESP invalida')
    return archivo, datos


def puerto_unico(indicado=None):
    from serial.tools import list_ports
    puertos = list(list_ports.comports())
    if indicado:
        if not any(p.device == indicado or Path(p.device).resolve() == Path(indicado).resolve() for p in puertos):
            raise ValueError('El puerto indicado no esta disponible. Cerrar monitor serie y revisar USB.')
        return indicado
    candidatos = [p.device for p in puertos if p.vid == 0x303A]
    if len(candidatos) != 1:
        raise ValueError('No hay una unica ESP USB nativa. Indicar --puerto. Disponibles: ' +
                         ', '.join(p.device for p in puertos))
    return candidatos[0]


def capacidad_flash(salida):
    encontrado = re.search(r'Detected flash size:\s*(\d+)\s*(MB|KB)', salida, re.I)
    if not encontrado:
        raise ValueError('No se pudo confirmar la capacidad de flash. No se cargara firmware.')
    return int(encontrado[1]) * (1024 ** (2 if encontrado[2].upper() == 'MB' else 1))


def ejecutar_esptool(puerto, argumentos, registro):
    # Mantener ROM entre consulta/respaldo evita arrancar el programa anterior entre pasos.
    despues = 'hard_reset' if argumentos[0] == 'write_flash' else 'no_reset'
    cmd = [sys.executable, '-m', 'esptool', '--chip', 'esp32s3', '--port', puerto,
           '--baud', '115200', '--after', despues, *argumentos]
    r = subprocess.run(cmd, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       encoding='utf-8', errors='replace')
    print(r.stdout, flush=True)
    with registro.open('a', encoding='utf-8') as f:
        f.write(json.dumps(cmd) + '\n' + r.stdout + '\n')
    if r.returncode:
        raise RuntimeError('esptool fallo. No continuar: ver registro y comprobar BOOT/RESET, puerto y cable.')
    return r.stdout


def comprobar_perfil(puerto, perfil, timeout=12):
    from software.comunicacion.protocolo_l2 import LinkL2
    fin = time.monotonic() + timeout
    ultimo = None
    while time.monotonic() < fin:
        try:
            elegido = puerto_unico(puerto)
        except ValueError:
            try:
                elegido = puerto_unico()
            except ValueError:
                time.sleep(.2)
                continue
        try:
            link = LinkL2(elegido)
            try:
                for _ in range(40):
                    estado = link.poll()
                    if estado:
                        if estado['dry_run'] != (perfil == 'seco'):
                            raise ValueError('Perfil de firmware inesperado; NO iniciar el robot')
                        if estado['armed'] or estado['applied_left'] or estado['applied_right']:
                            raise ValueError('La ESP no arranco detenida; NO energizar motores')
                        if estado.get('fault') not in ('arranque', 'parada', 'none'):
                            raise ValueError('Fallo al arrancar ESP: ' + str(estado.get('fault')))
                        return elegido, estado
                    time.sleep(.05)
            finally:
                link.close()
        except (OSError, RuntimeError) as error:
            ultimo = str(error)
        time.sleep(.2)
    raise RuntimeError('Carga realizada, sin telemetria L2 verificada. Pulsar RESET, revisar USB nativo. ' + str(ultimo))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--perfil', choices=('seco', 'potencia'), default='seco')
    p.add_argument('--puerto')
    p.add_argument('--binarios', type=Path, default=ROOT/'firmware/controlador/integrado_l2/binarios')
    p.add_argument('--confirmar-sin-potencia', action='store_true',
                   help='Declara fuente de motores apagada y ESP solo por USB')
    p.add_argument('--solo-verificar', action='store_true', help='Comprueba paquete; no abre USB ni carga')
    args = p.parse_args()
    try:
        archivo, datos = imagen_verificada(args.binarios, args.perfil)
        print(f'Imagen verificada: {archivo.name}; perfil {args.perfil}; offset 0x0', flush=True)
        if args.solo_verificar:
            return
        if not args.confirmar_sin_potencia:
            raise ValueError('Apagar fuente de motores, desconectar su 5 V y agregar --confirmar-sin-potencia')
        if importlib.metadata.version('esptool') != '4.8.1':
            raise ValueError('Instalar esptool==4.8.1 en este entorno para usar el contrato de carga fijado')
        puerto = puerto_unico(args.puerto)
        ruta = ROOT/'datos/procesados'/datetime.now().strftime('carga-esp-%Y%m%d-%H%M%S-%f')
        ruta.mkdir(parents=True)
        log = ruta/'esptool.log'
        flash = capacidad_flash(ejecutar_esptool(puerto, ['flash_id'], log))
        if flash < datos['flash_min_bytes']:
            raise ValueError('Esta imagen requiere flash de 16 MB. No cargar: confirmar modulo y recompilar para su capacidad.')
        # Respalda unicamente los sectores que write_flash va a sobrescribir; no es copia de toda la flash.
        longitud = ((archivo.stat().st_size + 4095)//4096)*4096
        ejecutar_esptool(puerto, ['read_flash', '0x0', hex(longitud), str(ruta/'respaldo-region.bin')], log)
        ejecutar_esptool(puerto, ['write_flash', '0x0', str(archivo)], log)
        puerto, estado = comprobar_perfil(puerto, args.perfil)
        (ruta/'resultado.json').write_text(json.dumps({'puerto':puerto,'perfil':args.perfil,
            'sha256':hashlib.sha256(archivo.read_bytes()).hexdigest(),'estado':estado},indent=2),encoding='utf-8')
        print(f'Carga y arranque L2 verificados en {puerto}. Registros: {ruta}')
        print('Perfil seco: ejecutar probar_l2.py antes de iniciar ROS.' if args.perfil == 'seco'
              else 'Perfil potencia: arranque detenido. Mantener fuente apagada hasta preparar ensayo elevado.')
    except (OSError, ValueError, KeyError, RuntimeError, importlib.metadata.PackageNotFoundError) as error:
        p.exit(1, f'Error: {error}\n')


if __name__ == '__main__':
    main()
