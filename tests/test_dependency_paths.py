import tempfile,unittest,hashlib
from pathlib import Path
import dependency_paths as d
def digest(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
class Dependencies(unittest.TestCase):
    def test_changed_and_conflicting(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t); main=root/'main'; dep=root/'other'; main.mkdir(); dep.mkdir()
            module=main/'module.dll'; module.write_bytes(b'm'); lib=dep/'vendor.dll'; lib.write_bytes(b'a')
            arch=lambda p:64
            entry=d.inventory(dep,64,arch,digest)
            self.assertEqual(d.verified_dirs(module,[entry],arch,digest),[str(dep.resolve())])
            lib.write_bytes(b'b')
            with self.assertRaises(ValueError): d.verified_dirs(module,[entry],arch,digest)
            entry=d.inventory(dep,64,arch,digest); (main/'vendor.dll').write_bytes(b'c')
            with self.assertRaises(ValueError): d.verified_dirs(module,[entry],arch,digest)
    def test_invalid_manifest(self):
        with self.assertRaises(ValueError): d.validate_entries([{'path':'X','dlls':[{'name':'../x.dll','sha256':'0'*64}]}])
