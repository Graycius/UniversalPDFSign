import tempfile,unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
import eu_trust as e
class Trust(unittest.TestCase):
    def xml(self,delta):
        n=datetime.now(timezone.utc); i=(n-timedelta(days=2)).isoformat(); end=(n+timedelta(days=delta)).isoformat()
        return f'<TrustServiceStatusList xmlns="http://uri.etsi.org/02231/v2#"><SchemeInformation><ListIssueDateTime>{i}</ListIssueDateTime><NextUpdate><dateTime>{end}</dateTime></NextUpdate></SchemeInformation></TrustServiceStatusList>'
    def test_expiry(self):
        e.require_fresh(self.xml(1))
        with self.assertRaises(ValueError): e.require_fresh(self.xml(-1))
    def test_scope(self):
        self.assertEqual(e.territory('it'),{'IT'})
        self.assertIsNone(e.territory('ALL'))
        with self.assertRaises(ValueError): e.territory('XX')
    def test_cache(self):
        with tempfile.TemporaryDirectory() as d:
            cache=e.SafeCache(d); cache['https://example.test/a']='XML'
            self.assertEqual(e.SafeCache(d)['https://example.test/a'],'XML')
            with self.assertRaises(KeyError): e.SafeCache(d,True)['https://example.test/a']
    def test_cache_clock_precision_and_future(self):
        import os,time
        with tempfile.TemporaryDirectory() as d:
            cache=e.SafeCache(d); key='https://example.test/a'; cache[key]='XML'
            p=cache.path(key)
            t=time.time_ns()+500_000_000; os.utime(p,ns=(t,t))
            self.assertEqual(e.SafeCache(d)[key],'XML')
            t=time.time_ns()+60_000_000_000; os.utime(p,ns=(t,t))
            with self.assertRaises(KeyError): e.SafeCache(d)[key]
    def test_authenticated_payload_requires_anchor(self):
        from pyhanko.sign.validation.qualified import eutl_parse
        with self.assertRaises(ValueError): e.authenticated_payload(eutl_parse,self.xml(1),[])
    def test_unsigned_not_accepted(self):
        from pyhanko.sign.validation.qualified.eutl_parse import validate_and_parse_lotl
        with self.assertRaises(Exception): validate_and_parse_lotl(self.xml(1))
