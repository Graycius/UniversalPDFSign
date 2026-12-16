import tempfile,unittest,threading
from pathlib import Path
import operation_flow as f
class Flow(unittest.TestCase):
    def test_scan_budget_and_cancel(self):
        rows=[{'name':str(i),'path':str(i)} for i in range(8)]
        c=threading.Event(); calls=[]
        def invoke(req,timeout):
            calls.append(timeout); c.set(); return []
        _,notes,records=f.scan_providers(rows,invoke,False,lambda msg:None,c,total_timeout=2)
        self.assertEqual(len(calls),1); self.assertLessEqual(calls[0],2)
        self.assertEqual(records[0]['state'],'no_token'); self.assertEqual(records[-1]['state'],'not_checked')
    def test_scan_continues_after_failure(self):
        rows=[{'name':'bad','path':'bad'},{'name':'good','path':'good'}]
        def invoke(req,timeout):
            if req['module']=='bad': raise RuntimeError('timeout')
            return []
        _,_,records=f.scan_providers(rows,invoke,False,lambda msg:None,threading.Event())
        self.assertEqual([x['state'] for x in records],['error','no_token'])
    def test_ledger_uncertain_no_retry(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'state.json'; ledger=f.Ledger(p)
            ledger.begin([('a','b'),('c','d')]); ledger.mark(0,'signing','a'*64)
            ledger.stop()
            self.assertIn('Esito incerto',ledger.report())
            new=f.Ledger(p)
            with self.assertRaises(ValueError): new.begin([('a','b')])
            new.acknowledge(); new.begin([('a','b')])

    def test_preferences_do_not_restore_consent(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'prefs.json'; f.atomic_json(p,{'scope':'IT','visible':False,'pin':'secret','online':True,'native':True})
            self.assertEqual(f.read_preferences(p),{'scope':'IT','visible':False,'native':True})
