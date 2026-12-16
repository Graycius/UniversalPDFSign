import tempfile,unittest,struct
from pathlib import Path
from unittest.mock import patch
import middleware as mw
import driver_manager as dm
class DriverImport(unittest.TestCase):
    def test_batch_and_modified(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); p=root/'opensc-pkcs11.dll'; p.write_bytes(b'original')
            row={'path':str(p.resolve()),'bits':struct.calcsize('P')*8,'sha256':mw.sha256(p),'name':'OpenSC','status':'Valid','signer':'TEST SIGNER','eligible':True,'registered':False}
            sig={row['path']:{'status':'Valid','signer':'TEST SIGNER'}}
            with patch.object(mw,'BASE',root),patch.object(mw,'CONFIG',root/'providers.json'),patch.object(mw,'pe_bits',return_value=row['bits']),patch.object(dm,'signature_inventory',return_value=sig),patch.object(dm,'has_pkcs11_export',return_value=True):
                added,skipped=dm.import_batch([row]); self.assertEqual(len(added),1); self.assertEqual(skipped,[])
                p.write_bytes(b'changed')
                added,skipped=dm.import_batch([row]); self.assertEqual(added,[]); self.assertEqual(len(skipped),1)
                self.assertEqual(mw.approved()[0]['sha256'],row['sha256'])
    def test_reject_signature(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); p=root/'opensc-pkcs11.dll'; p.write_bytes(b'a')
            row={'path':str(p.resolve()),'sha256':mw.sha256(p),'eligible':True,'registered':False,'signer':'TEST'}
            with patch.object(mw,'BASE',root),patch.object(mw,'CONFIG',root/'providers.json'),patch.object(mw,'pe_bits',return_value=struct.calcsize('P')*8),patch.object(dm,'signature_inventory',return_value={}):
                added,skipped=dm.import_batch([row]); self.assertFalse(added); self.assertTrue(skipped); self.assertFalse(mw.approved())
    def test_skip_ineligible(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            with patch.object(mw,'BASE',root),patch.object(mw,'CONFIG',root/'providers.json'),patch.object(dm,'signature_inventory',return_value={}):
                self.assertEqual(dm.import_batch([{'eligible':False}]),([],[]))
    def test_explicit_unsigned_and_unverified(self):
        for status in ('NotSigned','Unknown','UnknownError'):
            with self.subTest(status=status),tempfile.TemporaryDirectory() as d:
                root=Path(d); p=root/'AtosSCAPIPKCS11.dll'; p.write_bytes(b'original')
                row=dm.classify_candidate(dict(path=str(p.resolve()),name='Atos',bits=64,sha256=mw.sha256(p),status=status,signer='',pkcs11_export=True,registered=False))
                self.assertTrue(row['manual_eligible']); self.assertFalse(row['eligible'])
                sig={} if status=='Unknown' else {row['path']:{'status':status,'signer':''}}
                with patch.object(mw,'BASE',root),patch.object(mw,'CONFIG',root/'providers.json'),patch.object(mw,'pe_bits',return_value=64),patch.object(dm,'has_pkcs11_export',return_value=True),patch.object(dm,'signature_inventory',return_value=sig):
                    self.assertEqual(dm.import_batch([row]),([],[]))
                    added,skipped=dm.import_batch([row],allow_unverified=True)
                    self.assertEqual(len(added),1); self.assertFalse(skipped)
                    self.assertEqual(mw.approved()[0]['authorization'],'explicit-unverified')
    def test_blocked_signatures_and_changed_status(self):
        for status in ('HashMismatch','NotTrusted','NotSupportedFileFormat','Incompatible','Other'):
            row=dm.classify_candidate(dict(bits=64,sha256='a'*64,pkcs11_export=True,status=status,signer=''))
            self.assertFalse(row['eligible']); self.assertFalse(row['manual_eligible'])
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); p=root/'AtosSCAPIPKCS11.dll'; p.write_bytes(b'a')
            row=dm.classify_candidate(dict(path=str(p.resolve()),bits=64,sha256=mw.sha256(p),status='NotSigned',signer='',pkcs11_export=True,registered=False))
            with patch.object(mw,'BASE',root),patch.object(mw,'CONFIG',root/'providers.json'),patch.object(mw,'pe_bits',return_value=64),patch.object(dm,'has_pkcs11_export',return_value=True),patch.object(dm,'signature_inventory',return_value={row['path']:{'status':'HashMismatch','signer':''}}):
                added,skipped=dm.import_batch([row],allow_unverified=True)
                self.assertFalse(added); self.assertTrue(skipped)
    def test_known_name_does_not_bypass_export(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); p=root/'AtosSCAPIPKCS11.dll'; p.write_bytes(b'a')
            row=dm.classify_candidate(dict(path=str(p.resolve()),bits=64,sha256=mw.sha256(p),status='NotSigned',signer='',pkcs11_export=True,registered=False))
            with patch.object(mw,'BASE',root),patch.object(mw,'CONFIG',root/'providers.json'),patch.object(mw,'pe_bits',return_value=64),patch.object(dm,'has_pkcs11_export',return_value=False),patch.object(dm,'signature_inventory',return_value={row['path']:{'status':'NotSigned','signer':''}}):
                added,skipped=dm.import_batch([row],allow_unverified=True)
                self.assertFalse(added); self.assertTrue(skipped)
if __name__=='__main__': unittest.main()
