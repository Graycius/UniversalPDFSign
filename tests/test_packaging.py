import tempfile,unittest,zipfile
from pathlib import Path
from build.package_portable import make_zip,REQUIRED,digest
class Packaging(unittest.TestCase):
    def test_lossless_all_files(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'package'; out=Path(d)/'portable.zip'
            for n in REQUIRED+('UniversalPDFSign/_internal/example.dll','drivers/source.tar.gz'):
                p=root/n; p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes((n.encode()+b'\0')*50)
            rows=make_zip(root,out,'Portable')
            with zipfile.ZipFile(out) as z:
                self.assertEqual(len(rows),len(REQUIRED)+2)
                for n in rows: self.assertEqual(z.read('Portable/'+n),(root/n).read_bytes())
            self.assertIn(digest(out),out.with_suffix('.zip.sha256').read_text())
    def test_incomplete_package_refused(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); (root/'test.txt').write_text('test')
            with self.assertRaises(RuntimeError): make_zip(root,root/'portable.zip','Portable')
