import os,unittest
import windows_store as w
class WindowsStore(unittest.TestCase):
    def test_non_windows(self):
        if os.name!='nt': self.assertEqual(w.scan(),[])
    @unittest.skipUnless(os.name=='nt','Windows only')
    def test_scan_no_login(self):
        for row in w.scan():
            self.assertEqual(row['module'],w.MODULE)
            self.assertEqual(row['cert']['id'],row['cert']['fingerprint'])
            self.assertIn(row['token']['backend'],('CAPI','CNG'))
    @unittest.skipUnless(os.name=='nt' and os.environ.get('TEST_NATIVE_CERTS'),'Disposable Windows test certificates only')
    def test_windows_pdf_signing(self):
        from pathlib import Path
        import tempfile
        from reportlab.pdfgen import canvas
        import middleware as m,pdf_engine as p
        wanted=set(os.environ['TEST_NATIVE_CERTS'].lower().split(','))
        rows=[r for r in w.scan() if r['cert']['fingerprint'] in wanted]
        self.assertEqual({r['token']['backend'] for r in rows},{'CAPI','CNG'})
        self.assertEqual(len(rows),len(wanted))
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); source=root/'test.pdf'
            c=canvas.Canvas(str(source)); c.drawString(40,700,'Disposable native CI certificate'); c.save()
            for i,row in enumerate(rows):
                dest=root/f'signed-{i}.pdf'
                req=dict(row,source=str(source),dest=str(dest),sha256=m.sha256(source),profile='B-B',position=None,roots=[],online=False)
                from runtime_guard import request
                exe=Path('package/UniversalMiddleware/UniversalMiddleware.exe').resolve()
                self.assertTrue(exe.is_file())
                request([str(exe)],dict(req,command='preflight'),timeout=60)
                request([str(exe)],dict(req,command='sign'),timeout=60)
                result=p.verify(dest)
                self.assertEqual(len(result),1)
                self.assertTrue(result[0]['intact'] and result[0]['valid'])
