"""Crea un ZIP del codigo versionado, incluyendo cambios locales y un APK explicito."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--salida', type=Path, required=True)
    p.add_argument('--apk', type=Path, required=True)
    p.add_argument('--exigir-main', action='store_true')
    p.add_argument('--exigir-limpio', action='store_true')
    a = p.parse_args()
    root = Path(__file__).resolve().parents[1]
    branch = subprocess.check_output(['git', 'branch', '--show-current'], cwd=root).decode().strip()
    status = subprocess.check_output(['git', 'status', '--porcelain'], cwd=root).decode()
    if a.exigir_main and branch != 'main':
        p.error('La entrega requiere main; rama actual ' + branch)
    if a.exigir_limpio and status.strip():
        p.error('Hay cambios locales; integrar y revisar antes de empaquetar la entrega final')
    if not a.apk.is_file():
        p.error('APK inexistente')
    if a.salida.exists():
        p.error('La salida existe; elegir otro nombre para conservar la entrega anterior')
    files = subprocess.check_output(['git', 'ls-files', '-z'], cwd=root).decode().split('\0')
    # Los archivos nuevos aun no añadidos a Git se incorporan explicitamente.
    extras = ['docs/README.md', 'docs/manual-usuario.md', 'docs/entrega-proyecto.md',
              'docs/instalacion-raspberry-historica.md', 'docs/dependencias-nuc-reportadas.txt',
              'docs/trabajo/entrega-final-20261218.md', 'herramientas/empaquetar_entrega.py']
    files = sorted(set(filter(None, files + extras)))
    entries = {}
    for name in files:
        path = root / name
        if not path.is_file() or path.is_symlink():
            continue
        if any(part in {'.git', '.venv', '.venv-practica', '.pio', '__pycache__'} for part in path.relative_to(root).parts):
            continue
        if path.suffix.lower() in {'.jks', '.keystore', '.pem'} or path.name.startswith('.env'):
            continue
        if name.startswith('datos/') and path.name not in {'README.md', '.gitkeep'}:
            continue
        entries[name] = path.read_bytes()
    entries['distribucion/LUMI-0.10.13.apk'] = a.apk.read_bytes()
    manifest = {'rama': branch, 'commit_base': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root).decode().strip(),
                'estado_git': subprocess.check_output(['git', 'status', '--short'], cwd=root).decode(),
                'sha256': {n: hashlib.sha256(b).hexdigest() for n,b in entries.items()}}
    entries['MANIFIESTO-ENTREGA.json'] = json.dumps(manifest, indent=2, ensure_ascii=False).encode()
    a.salida.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(a.salida, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, data in entries.items():
            z.writestr('LUMI/' + name.replace('\\', '/'), data)
    with zipfile.ZipFile(a.salida) as z:
        assert z.testzip() is None
    digest = hashlib.sha256(a.salida.read_bytes()).hexdigest()
    a.salida.with_suffix('.zip.sha256').write_text(digest + '  ' + a.salida.name + '\n')
    print(f'{a.salida}\n{len(entries)} archivos\nSHA256 {digest}')


if __name__ == '__main__':
    main()
