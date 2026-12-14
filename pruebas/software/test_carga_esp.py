import importlib.util
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('carga', ROOT/'herramientas/flashear_esp.py')
carga = importlib.util.module_from_spec(spec)
spec.loader.exec_module(carga)


class CargaTest(unittest.TestCase):
    def test_sin_confirmacion_no_abre_puerto(self):
        with patch.object(carga,'imagen_verificada',return_value=(Path('seco.bin'),{})), \
             patch.object(carga,'puerto_unico') as puerto, \
             patch.object(carga.sys,'argv',['carga','--perfil','potencia']):
            with self.assertRaises(SystemExit) as error:carga.main()
            self.assertEqual(error.exception.code,1)
            puerto.assert_not_called()

    def test_verificacion_offline_no_abre_usb(self):
        with patch.object(carga,'imagen_verificada',return_value=(Path('seco.bin'),{})), \
             patch.object(carga,'puerto_unico') as puerto, \
             patch.object(carga.sys,'argv',['carga','--solo-verificar']):
            carga.main()
            puerto.assert_not_called()

    def test_flash_insuficiente_no_respalda_ni_escribe(self):
        with tempfile.TemporaryDirectory() as carpeta, \
             patch.object(carga,'ROOT',Path(carpeta)), \
             patch.object(carga,'imagen_verificada',return_value=(Path('seco.bin'),{'flash_min_bytes':16*1024*1024})), \
             patch.object(carga.importlib.metadata,'version',return_value='4.8.1'), \
             patch.object(carga,'puerto_unico',return_value='COM99'), \
             patch.object(carga,'ejecutar_esptool',return_value='Detected flash size: 8MB') as ejecutar, \
             patch.object(carga.sys,'argv',['carga','--confirmar-sin-potencia']):
            with self.assertRaises(SystemExit):carga.main()
            self.assertEqual(ejecutar.call_count,1)
            self.assertEqual(ejecutar.call_args.args[1],['flash_id'])

    def test_imagen_alterada_rechazada(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta=Path(carpeta); contenido=b'\xe9firmware'
            (ruta/'seco.bin').write_bytes(contenido)
            (ruta/'manifest.json').write_text(json.dumps({'chip':'esp32s3','offset':0,
                'perfiles':{'seco':{'archivo':'seco.bin','bytes':len(contenido),
                'sha256':hashlib.sha256(contenido).hexdigest()}}}))
            self.assertEqual(carga.imagen_verificada(ruta,'seco')[0].name,'seco.bin')
            (ruta/'seco.bin').write_bytes(b'\xe9alterado')
            with self.assertRaises(ValueError):carga.imagen_verificada(ruta,'seco')

    def test_capacidad_declarada_por_esptool(self):
        self.assertEqual(carga.capacidad_flash('Detected flash size: 16MB'),16*1024*1024)
        self.assertEqual(carga.capacidad_flash('Detected flash size: 8MB'),8*1024*1024)
        with self.assertRaises(ValueError):carga.capacidad_flash('Sin respuesta')

    def test_ruta_fuera_del_paquete(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta=Path(carpeta)
            (ruta/'manifest.json').write_text(json.dumps({'chip':'esp32s3','offset':0,
                'perfiles':{'seco':{'archivo':'../otro.bin'}}}))
            with self.assertRaises(ValueError):carga.imagen_verificada(ruta,'seco')


if __name__=='__main__':unittest.main()
