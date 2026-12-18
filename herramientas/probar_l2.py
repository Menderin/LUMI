"""Ensayo USB de firmware L2 seco; se niega a probar un perfil de potencia."""
import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from software.comunicacion.protocolo_l2 import LinkL2,frame


def esperar(link,predicado,timeout=1):
    fin=time.monotonic()+timeout
    while time.monotonic()<fin:
        e=link.poll()
        if e is not None and predicado(e):return e
        time.sleep(.01)
    raise RuntimeError('Sin estado esperado: '+str(link.state))


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--puerto',required=True)
    args=p.parse_args();link=LinkL2(args.puerto)
    try:
        e=esperar(link,lambda e:True,5)
        if not e['dry_run']:raise RuntimeError('Requiere firmware seco. No se enviaron ordenes de movimiento.')
        link.send(0);esperar(link,lambda e:not e['armed'])
        seq=link.send(1);esperar(link,lambda e:e['seq']>=seq and e['armed'])
        seq=link.send(2,600,-600)
        esperar(link,lambda e:e['seq']>=seq and e['left']==600 and e['right']==-600)
        assert link.state['applied_left']==link.state['applied_right']==0
        esperar(link,lambda e:not e['armed'])
        assert link.state['fault']=='caducidad'
        seq=link.send(1);esperar(link,lambda e:e['seq']>=seq and e['armed'])
        bad=bytearray(frame(link.boot,link.seq+1,(link.state['uptime_ms']+180)&0xffffffff,2,0,0))
        bad[0]=ord('X');link.serial.write(bad)
        esperar(link,lambda e:not e['armed'] and e['fault']=='crc')
        seq=link.send(1);esperar(link,lambda e:e['seq']>=seq and e['armed'])
        replay=frame(link.boot,link.seq+1,(link.state['uptime_ms']+180)&0xffffffff,2,0,0)
        link.serial.write(replay);esperar(link,lambda e:e['seq']>=seq+1)
        link.serial.write(replay);esperar(link,lambda e:not e['armed'])
        print('L2 seco: rearme, duty60%, salidas cero, caducidad, CRC y replay comprobados.')
    finally:link.close()


if __name__=='__main__':main()
