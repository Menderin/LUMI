"""Captura guiada de medidas humanas; no recalibra ni mueve el robot."""
import argparse
import json
import time
from datetime import datetime
from pathlib import Path
from urllib.request import Request,urlopen


def api(base,path,datos=None):
    req=Request(base+path,data=json.dumps(datos).encode() if datos is not None else None,
                headers={'Content-Type':'application/json'})
    with urlopen(req,timeout=3) as r:return json.load(r)


def avance_hipotetico(estado):
    d=estado.get('distancia',{})
    return bool(d.get('distancia_m_valida') and d.get('distancia_m',0)>1.8 and
                d.get('distancia_instantanea_m',0)>1.2)


def recoger(base,calibracion_id):
    fin=time.monotonic()+3
    muestras=[];seen=set()
    while time.monotonic()<fin:
        e=api(base,'/api/estado');d=e.get('distancia',{})
        if d.get('calibracion_id')!=calibracion_id:raise RuntimeError('Cambio la calibracion: repetir validacion')
        frame=e.get('frame_id')
        if frame and frame not in seen:
            seen.add(frame);muestras.append(e)
        time.sleep(.07)
    return muestras


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--servidor',default='http://127.0.0.1:8080')
    args=p.parse_args();base=args.servidor.rstrip('/')
    api(base,'/api/control/parar',{})
    e=api(base,'/api/estado');d=e.get('distancia',{})
    if not d.get('altura_referencia_px'):p.error('Calibrar a 1,5 m desde app antes de validar')
    id_=d['calibracion_id']
    informe={'calibracion_id':id_,'tomas':[],'oclusiones':[],'referencia':'Distancias medidas por operador, no predicciones'}
    for real in (1.2,1.5,1.8,2.2):
        for rep in (1,2,3):
            input(f'Colocar objetivo a {real} m, toma {rep}/3. Enter captura 3 s SIN MOVIMIENTO: ')
            muestras=recoger(base,id_)
            valores=[x['distancia']['distancia_m'] for x in muestras if x['distancia'].get('distancia_m_valida')]
            informe['tomas'].append({'real_m':real,'repeticion':rep,'estimaciones':valores,'frames':len(muestras)})
            print(len(valores),'estimaciones validas')
    for escenario in ('occlusion parcial con silla','objetivo completamente oculto o fuera de cuadro'):
        input('Preparar '+escenario+'. Enter captura 3 s SIN MOVIMIENTO: ')
        muestras=recoger(base,id_)
        informe['oclusiones'].append({'escenario':escenario,'frames':len(muestras),
                                     'avances_indebidos':sum(avance_hipotetico(x) for x in muestras)})
    root=Path(__file__).resolve().parents[1]/'datos/procesados'/datetime.now().strftime('validacion-distancia-%Y%m%d-%H%M%S-%f')
    root.mkdir(parents=True)
    (root/'informe.json').write_text(json.dumps(informe,indent=2),encoding='utf-8')
    print('Evidencia:',root)
    print(api(base,'/api/calibracion-distancia',{'accion':'validar','informe':informe}))


if __name__=='__main__':main()
