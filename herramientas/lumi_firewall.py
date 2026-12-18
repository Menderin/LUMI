#!/usr/bin/python3 -I
"""Reparador privilegiado fijo. Instalar root-owned como /usr/local/sbin/lumi-red."""
import json
import os
import stat
import subprocess
import sys

CHAIN='LUMI_010_IN'
MARK=['-m','comment','--comment','LUMI-owned-v1','-j','RETURN']
TCP=['-p','tcp','--dport','8080','-m','comment','--comment','LUMI-http-v1','-j','ACCEPT']
UDP=['-p','udp','--dport','50000:50009','-m','comment','--comment','LUMI-webrtc-v1','-j','ACCEPT']
JUMP=['-i','wlo1','-s','10.42.0.0/24','-d','10.42.0.1','-m','comment',
      '--comment','LUMI-entry-v1','-j',CHAIN]
ENV={'PATH':'/usr/sbin:/usr/bin:/sbin:/bin','LC_ALL':'C'}


def ejecutable(nombre):
    for carpeta in ('/usr/sbin','/usr/bin','/sbin','/bin'):
        p=carpeta+'/'+nombre
        if os.path.isfile(p) and os.access(p,os.X_OK):return p
    raise RuntimeError('Falta '+nombre+' en el sistema')


def reparar(run=subprocess.run, iptables=None, ip=None):
    iptables=iptables or ejecutable('iptables')
    ip=ip or ejecutable('ip')
    r=run([ip,'-j','-4','addr','show','dev','wlo1'],capture_output=True,text=True,env=ENV,timeout=10)
    if r.returncode:
        raise RuntimeError('Hotspot wlo1 no disponible: activarlo antes de iniciar LUMI')
    interfaces=json.loads(r.stdout)
    if not any(a.get('local')=='10.42.0.1' and a.get('prefixlen')==24
               for i in interfaces for a in i.get('addr_info',[])):
        raise RuntimeError('wlo1 no tiene 10.42.0.1/24; no se abrieron otras interfaces')

    def call(args,consulta=False):
        r=run([iptables,'-w','5']+args,capture_output=True,text=True,env=ENV,timeout=10)
        if r.returncode and not (consulta and r.returncode==1):
            raise RuntimeError('iptables: '+(r.stderr.strip() or str(r.returncode)))
        return r.returncode==0

    if not call(['-S',CHAIN],True):
        call(['-N',CHAIN])
        call(['-A',CHAIN]+MARK)
    elif not call(['-C',CHAIN]+MARK,True):
        raise RuntimeError('La cadena '+CHAIN+' ya existe y no pertenece a LUMI')

    # No basta comprobar existencia: recolocar nuestros permisos ANTES de bloqueos.
    for regla in (TCP,UDP):
        for _ in range(64):
            if not call(['-C',CHAIN]+regla,True):break
            call(['-D',CHAIN]+regla)
        else:raise RuntimeError('Demasiadas reglas duplicadas de LUMI')
        call(['-I',CHAIN,'1']+regla)
    for _ in range(64):
        if not call(['-C','INPUT']+JUMP,True):break
        call(['-D','INPUT']+JUMP)
    else:raise RuntimeError('Demasiados saltos duplicados de LUMI')
    call(['-I','INPUT','1']+JUMP)
    return {'preparado':True,'interfaz':'wlo1','origen':'10.42.0.0/24','destino':'10.42.0.1',
            'tcp':'8080','udp':'50000:50009','cadena':CHAIN}


def main():
    import fcntl
    if len(sys.argv)!=1 or os.geteuid()!=0:
        raise RuntimeError('Solo reparador root sin argumentos')
    fd=os.open('/run/lock/lumi-red.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        s=os.fstat(fd)
        if s.st_uid!=0 or not stat.S_ISREG(s.st_mode) or s.st_mode & 0o022:
            raise RuntimeError('Archivo de bloqueo inseguro')
        fcntl.flock(fd,fcntl.LOCK_EX)
        print(json.dumps(reparar()))
    finally:os.close(fd)


if __name__=='__main__':
    try:main()
    except Exception as error:
        print('LUMI red: '+str(error),file=sys.stderr)
        sys.exit(1)
