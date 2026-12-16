import hashlib,json,tempfile,unittest
from pathlib import Path
from build.package_portable import FULL_MSIS,validate_drivers
class FullDistribution(unittest.TestCase):
    def fixture(self,root):
        d=root/'drivers'; d.mkdir()
        rows=[]
        for n in sorted(FULL_MSIS):
            p=d/n; p.write_bytes(n.encode())
            rows.append({'file':n,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'signer':'Test fixture only'})
        for n in ('opensc-0.27.1.tar.gz','yubico-piv-tool-2.7.3.tar.gz','DRIVER-LICENSES.txt'):
            (d/n).write_bytes(b'fixture')
        (d/'manifest.json').write_text(json.dumps(rows))
        (d/'distribution.json').write_text(json.dumps({'profile':'full','installers':sorted(FULL_MSIS),'files':[]}))
        return d
    def test_complete(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); self.fixture(root)
            profile,names=validate_drivers(root,True)
            self.assertEqual(profile,'full'); self.assertEqual(set(names),FULL_MSIS)
    def test_changed_binary_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); d=self.fixture(root)
            (d/next(iter(FULL_MSIS))).write_bytes(b'changed')
            with self.assertRaises(RuntimeError): validate_drivers(root,True)
    def test_incomplete_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); d=self.fixture(root)
            (d/'distribution.json').write_text(json.dumps({'profile':'compact','installers':sorted(FULL_MSIS),'files':[]}))
            with self.assertRaises(RuntimeError): validate_drivers(root,True)
