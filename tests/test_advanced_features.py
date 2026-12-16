import tempfile,unittest,os,base64
from pathlib import Path
from types import SimpleNamespace as N
from unittest.mock import patch
import preview, historical_validation as hv, dll_guard as dg, bridge_client as bc, middleware as mw
class Advanced(unittest.TestCase):
    def test_zoom_bounds(self):
        self.assertGreater(preview.zoom_scale(600,800,800,600,200),preview.zoom_scale(600,800,800,600,100))
        for w,h in ((600,800),(20000,20000),(100,20000)):
            scale=preview.zoom_scale(w,h,10000,10000,400)
            self.assertLessEqual(w*scale,4096.0001)
            self.assertLessEqual(h*scale,4096.0001)
            self.assertLessEqual(w*h*scale*scale,12000000.1)
    def test_historical_no_date_without_evidence(self):
        from pyhanko.sign.validation.ades import AdESPassed
        from datetime import datetime,timezone
        row=hv.evidence_summary(N(ades_subindic=AdESPassed.OK,api_status=N(intact=True,valid=True,docmdp_ok=True),best_signature_time=datetime.now(timezone.utc),oldest_evidence_record_timestamp=None,signature_timestamp_status=None))
        self.assertIn('Non conclusiva',row['historical_result']); self.assertEqual(row['historical_poe'],'Prova temporale non attestata')
    def test_historical_with_validated_timestamp(self):
        from pyhanko.sign.validation.ades import AdESPassed
        from datetime import datetime,timezone
        t=datetime(2020,1,1,tzinfo=timezone.utc)
        row=hv.evidence_summary(N(ades_subindic=AdESPassed.OK,api_status=N(intact=True,valid=True,docmdp_ok=True),best_signature_time=t,oldest_evidence_record_timestamp=None,signature_timestamp_status=N(ades_subindic=AdESPassed.OK)))
        self.assertIn('positiva',row['historical_result']); self.assertEqual(row['historical_poe'],t.isoformat())
    def test_private_scan_parsing(self):
        raw=base64.b64encode(b'certificate').decode()
        with patch.object(bc,'request',return_value=[{'certs':[{'der':raw,'id':'01','label':'Test','fingerprint':'good'}]}]),patch.object(bc,'cert_info',return_value={'fingerprint':'good','eligible':True}):
            req={'command':'scan_auth','pin':'test'}
            result=bc.scan_authenticated(req)
            self.assertEqual(result[0]['certs'][0]['der'],raw); self.assertNotIn('pin',req)
    def test_native_login_is_single_and_pin_removed(self):
        from unittest.mock import MagicMock
        from pkcs11 import TokenFlag
        token=MagicMock()
        token.flags=TokenFlag(0); token.serial=b'abc'; token.slot.slot_id=3; token.label='token'; token.model='test'
        req={'module':'test','token':mw.token_ref(token),'pin':'1234','protected':False}
        with patch.object(mw,'load_module'),patch.object(mw,'choose_token',return_value=token),patch.object(mw,'certificates',return_value=[{'eligible':True}]):
            result=mw.scan_authenticated(req)
            token.open.assert_called_once_with(user_pin='1234')
            self.assertTrue(result[0]['private_discovery']); self.assertNotIn('pin',req)
    def test_locked_token_not_authenticated(self):
        from unittest.mock import MagicMock
        from pkcs11 import TokenFlag
        from runtime_guard import PinLocked
        token=MagicMock(); token.flags=TokenFlag.USER_PIN_LOCKED
        req={'module':'test','token':{},'pin':'test'}
        with patch.object(mw,'load_module'),patch.object(mw,'choose_token',return_value=token):
            with self.assertRaises(PinLocked): mw.scan_authenticated(req)
            token.open.assert_not_called()
    @unittest.skipUnless(os.name=='nt','Windows file sharing semantics')
    def test_windows_lock(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'dummy.dll'; p.write_bytes(b'a')
            lock=dg.LockedFiles()
            try:
                lock.add(p)
                with self.assertRaises(OSError): p.write_bytes(b'b')
                self.assertEqual(p.read_bytes(),b'a')
            finally: lock.close()
            p.write_bytes(b'b'); self.assertEqual(p.read_bytes(),b'b')
