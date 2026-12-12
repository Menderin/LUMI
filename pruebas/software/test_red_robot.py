import copy
import json
import stat
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from herramientas import lumi_firewall as fw
from herramientas import red_robot


class IptablesSimulado:
    def __init__(self, ap=True):
        self.chains={'INPUT':[['-p','tcp','--dport','8080','-j','DROP'],
                              ['-p','tcp','--dport','22','-j','ACCEPT']]}
        self.ap=ap
        self.calls=[]

    def __call__(self,args,**kw):
        self.calls.append(list(args))
        def res(code=0,out=''):return SimpleNamespace(returncode=code,stdout=out,stderr='')
        if args[0]=='/usr/sbin/ip':
            return res(out=json.dumps([{'addr_info':[{'local':'10.42.0.1' if self.ap else '192.168.1.2','prefixlen':24}]}]))
        self.assert_scoped(args)
        a=args[3:];op,chain=a[:2]
        if op=='-S':return res(0 if chain in self.chains else 1)
        if op=='-N':self.chains[chain]=[];return res()
        if op=='-C':return res(0 if a[2:] in self.chains.get(chain,[]) else 1)
        if op=='-D':self.chains[chain].remove(a[2:]);return res()
        if op=='-A':self.chains[chain].append(a[2:]);return res()
        if op=='-I':self.chains[chain].insert(int(a[2])-1,a[3:]);return res()
        raise AssertionError(args)

    @staticmethod
    def assert_scoped(args):
        assert args[:3]==['/usr/sbin/iptables','-w','5']
        assert args[3] in ('-S','-N','-C','-D','-A','-I')
        assert args[4] in ('INPUT',fw.CHAIN)


class RedTests(unittest.TestCase):
    def reparar(self,modelo):
        return fw.reparar(run=modelo,iptables='/usr/sbin/iptables',ip='/usr/sbin/ip')

    def test_permiso_antes_de_drop_sin_tocar_ssh(self):
        m=IptablesSimulado();original=copy.deepcopy(m.chains['INPUT'])
        self.assertTrue(self.reparar(m)['preparado'])
        self.assertEqual(m.chains['INPUT'][0],fw.JUMP)
        self.assertEqual(m.chains['INPUT'][1:],original)
        self.assertIn(fw.TCP,m.chains[fw.CHAIN]);self.assertIn(fw.UDP,m.chains[fw.CHAIN])
        self.assertEqual(m.chains[fw.CHAIN][-1],fw.MARK)

    def test_repetir_y_recolocar_sin_duplicados(self):
        m=IptablesSimulado();self.reparar(m)
        # Simular regla de bloqueo insertada posteriormente por otra herramienta.
        m.chains['INPUT'].insert(0,['-j','DROP'])
        self.reparar(m);self.reparar(m)
        self.assertEqual(m.chains['INPUT'][0],fw.JUMP)
        self.assertEqual(m.chains['INPUT'].count(fw.JUMP),1)
        self.assertEqual(m.chains[fw.CHAIN].count(fw.TCP),1)
        self.assertEqual(m.chains[fw.CHAIN].count(fw.UDP),1)

    def test_ap_ausente_no_modifica_firewall(self):
        m=IptablesSimulado(False);antes=copy.deepcopy(m.chains)
        with self.assertRaises(RuntimeError):self.reparar(m)
        self.assertEqual(m.chains,antes)
        self.assertEqual(len(m.calls),1)

    def test_cadena_ajena_no_se_borra(self):
        m=IptablesSimulado();m.chains[fw.CHAIN]=[['-j','DROP']]
        antes=copy.deepcopy(m.chains)
        with self.assertRaises(RuntimeError):self.reparar(m)
        self.assertEqual(m.chains,antes)

    def test_error_iptables_no_pasa_por_cadena_ausente(self):
        m=IptablesSimulado()
        def busy(args,**kw):
            if args[0].endswith('iptables'):return SimpleNamespace(returncode=4,stderr='lock ocupado',stdout='')
            return m(args,**kw)
        with self.assertRaisesRegex(RuntimeError,'lock ocupado'):
            fw.reparar(run=busy,iptables='/usr/sbin/iptables',ip='/usr/sbin/ip')
        self.assertNotIn(fw.CHAIN,m.chains)

    def test_fuente_del_permiso_no_es_la_ip_del_nuc(self):
        self.assertEqual(fw.JUMP[fw.JUMP.index('-s')+1],'10.42.0.0/24')
        self.assertEqual(fw.JUMP[fw.JUMP.index('-d')+1],'10.42.0.1')

    def test_no_linux_no_ejecuta_sudo(self):
        with patch.object(red_robot.sys,'platform','win32'),patch.object(red_robot.subprocess,'run') as run:
            self.assertEqual(red_robot.preparar_red()['estado'],'no_linux');run.assert_not_called()

    def test_omision_explicita_no_ejecuta_sudo(self):
        with patch.object(red_robot.sys,'platform','linux'),patch.object(red_robot.subprocess,'run') as run:
            self.assertEqual(red_robot.preparar_red(False)['estado'],'omitido');run.assert_not_called()

    def test_falta_instalacion_error_accionable(self):
        with patch.object(red_robot.sys,'platform','linux'),patch.object(red_robot.Path,'lstat',side_effect=FileNotFoundError),patch.object(red_robot.subprocess,'run') as run:
            with self.assertRaisesRegex(RuntimeError,'instalar_red_lumi'):red_robot.preparar_red()
            run.assert_not_called()

    def test_sudo_solo_helper_fijo_sin_argumentos(self):
        seguro=SimpleNamespace(st_mode=stat.S_IFREG|0o755,st_uid=0)
        with patch.object(red_robot.sys,'platform','linux'),patch.object(red_robot.Path,'lstat',return_value=seguro),patch.object(red_robot.Path,'stat',return_value=seguro),patch.object(red_robot.os,'geteuid',return_value=1000,create=True),patch.object(red_robot.subprocess,'run',return_value=SimpleNamespace(returncode=0,stdout='{"preparado":true}',stderr='')) as run:
            self.assertTrue(red_robot.preparar_red()['preparado'])
            self.assertEqual(run.call_args.args[0],['sudo','-n','--','/usr/local/sbin/lumi-red'])

    def test_helper_editable_por_usuario_no_se_ejecuta(self):
        inseguro=SimpleNamespace(st_mode=stat.S_IFREG|0o777,st_uid=1000)
        with patch.object(red_robot.sys,'platform','linux'),patch.object(red_robot.Path,'lstat',return_value=inseguro),patch.object(red_robot.Path,'stat',return_value=inseguro),patch.object(red_robot.subprocess,'run') as run:
            with self.assertRaises(RuntimeError):red_robot.preparar_red()
            run.assert_not_called()


if __name__=='__main__':unittest.main()
