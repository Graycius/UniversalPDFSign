import unittest
from unittest.mock import patch
import card_detection as c
class SmartCardStatus(unittest.TestCase):
    def test_signed_and_unsigned_hresult(self):
        for rc in (0x8010001d,0x8010001d-2**32,0x8010001e):
            row=c.pcsc_error(rc)
            self.assertEqual(row['state'],'service')
            self.assertIn('Ripristina',row['note'])
            self.assertTrue(row['code'].startswith('0x'))
    def test_no_reader_not_service(self):
        self.assertEqual(c.pcsc_error(0x8010002e)['state'],'no_reader')
        self.assertEqual(c.pcsc_error(0x8010000c)['state'],'no_card')
    def test_no_implicit_enable(self):
        with patch.object(c.os,'name','nt'),patch.object(c,'service_status',return_value={'state':'stopped','disabled':True}):
            with self.assertRaisesRegex(RuntimeError,'disabilitato'): c.repair_service()
    def test_running_does_not_elevate(self):
        with patch.object(c.os,'name','nt'),patch.object(c,'service_status',return_value={'state':'running','disabled':False}),patch.object(c,'readers',return_value={'state':'ready','readers':[]}):
            self.assertEqual(c.repair_service()['state'],'ready')
    def test_running_but_unavailable_is_not_success(self):
        with patch.object(c.os,'name','nt'),patch.object(c,'service_status',return_value={'state':'running','disabled':False}),patch.object(c,'readers',return_value={'state':'service','readers':[]}):
            with self.assertRaisesRegex(RuntimeError,'PC/SC non risponde'): c.repair_service()
