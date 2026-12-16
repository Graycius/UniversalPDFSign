import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import middleware_discovery as d
import middleware as m
import runtime_guard as g
class Discovery(unittest.TestCase):
    def test_unknown_vendor_module(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); vendor=root/'Atos'/'new'/'bin'; vendor.mkdir(parents=True)
            a=vendor/'newname.dll'; b=root/'my-pkcs11.dll'; c=root/'random.dll'
            for p in (a,b,c): p.write_bytes(b'fake')
            with patch.object(d,'has_pkcs11_export',return_value=True):
                rows,notes=d.discover([(root,True,False)],{},lambda p:32)
            self.assertEqual({Path(r['path']).name for r in rows},{a.name,b.name})
            self.assertFalse(notes)
    def test_reject_nonexport_and_deduplicate(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); (root/'pkcs11.dll').write_bytes(b'fake')
            with patch.object(d,'has_pkcs11_export',return_value=False):
                self.assertEqual(d.discover([(root,True,True)],{},lambda p:64)[0],[])
            with patch.object(d,'has_pkcs11_export',return_value=True):
                self.assertEqual(len(d.discover([(root,True,True),(root,True,True)],{},lambda p:64)[0]),1)
    def test_skip_protected_only_in_broad_search(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); protected=root/'WindowsApps'; protected.mkdir(); p=protected/'pkcs11.dll'; p.write_bytes(b'a')
            with patch.object(d,'has_pkcs11_export',return_value=True):
                rows,notes=d.discover([(root,True,False)],{},lambda p:64)
                self.assertFalse(rows); self.assertIn('ignorate',notes[0])
                self.assertEqual(len(d.discover([(protected,True,True)],{},lambda p:64)[0]),1)
    def test_limit(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); (root/'pkcs11.dll').write_bytes(b'fake')
            with patch.object(d,'MAX_FILES',0):
                self.assertTrue(d.discover([(root,True,True)],{},lambda p:64)[1])
    def test_nested_error(self):
        e=g.RemoteMiddlewareError('MiddlewareDependency')
        self.assertEqual(g.error_code(e),'MiddlewareDependency')
        self.assertIn('126',str(e))
        self.assertNotIn('secret text',str(g.RemoteMiddlewareError('secret text')))
    def test_bad_pe(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/'pkcs11.dll'; p.write_bytes(b'invalid')
            self.assertFalse(d.has_pkcs11_export(p))
    def test_windows_real_pe_without_pkcs11(self):
        import os
        if os.name!='nt': self.skipTest('Windows only')
        self.assertFalse(d.has_pkcs11_export(Path(os.environ['SystemRoot'])/'System32'/'version.dll'))

    def test_windows_loader_reports_missing_export(self):
        import os
        if os.name!='nt': self.skipTest('Windows only')
        path=str(Path(os.environ['SystemRoot'])/'System32'/'version.dll')
        with self.assertRaises(g.MiddlewareEntryPoint): m.prepare_windows_module(path)
    def test_windows_loader_reports_missing_dependency(self):
        import os
        if os.name!='nt': self.skipTest('Windows only')
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises((g.MiddlewareDependency,FileNotFoundError)):
                m.prepare_windows_module(str(Path(temp)/'missing.dll'))
