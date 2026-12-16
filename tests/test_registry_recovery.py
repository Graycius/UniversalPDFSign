import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import middleware as m
class Recovery(unittest.TestCase):
    def test_restore_only_unchanged(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); a=root/'a.dll'; b=root/'b.dll'; a.write_bytes(b'a'); b.write_bytes(b'b')
            with patch.object(m,'BASE',root),patch.object(m,'CONFIG',root/'providers.json'),patch.object(m,'pe_bits',return_value=64):
                m.approve(a); m.approve(b); m.remove(str(b.resolve()))
                a.write_bytes(b'changed')
                m.CONFIG.write_text('broken',encoding='utf-8')
                self.assertEqual(m.restore_registry(),(1,1))
                self.assertEqual(m.approved()[0]['path'],str(b.resolve()))
    def test_confirmation_hash(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); a=root/'a.dll'; a.write_bytes(b'a')
            with patch.object(m,'BASE',root),patch.object(m,'CONFIG',root/'providers.json'),patch.object(m,'pe_bits',return_value=64):
                with self.assertRaises(ValueError): m.approve(a,expected='0'*64)
                self.assertEqual(m.approved(),[])
