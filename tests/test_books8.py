import unittest
from fractions import Fraction as F
from itertools import permutations
import books8 as b

class Books(unittest.TestCase):
    def test_selection(self):
        for r in permutations(b.load()):
            self.assertIsNone(b.permitted(r,'10:53'))
            self.assertEqual(b.permitted(r),('M17','FVOCI_DEBT'))
            self.assertEqual(b.permitted(r,'10:52',('Estuary','IFRS','L','G')),('E22','AC'))
            self.assertEqual(b.classify_sale(r,'M18',price=4990000),'hold substitution')
    def test_conflicts(self):
        r=b.load()
        self.assertIsNone(b.permitted(r+[dict(r[0],version='M20')]))
        self.assertIsNone(b.permitted(r[1:]))
        self.assertIsNone(b.permitted([dict(r[-1],status='approved',authority='controller')]))
        self.assertEqual(b.classify_sale(r,outright=None),'controller review')
        self.assertEqual(b.classify_sale(r,outright=False),'controller review')
        self.assertEqual(b.classify_sale([dict(r[0],measurement='AC')]),'controller review')
    def test_limit(self):
        for s in range(4954000,4956001):
            self.assertEqual(b.classify_sale(b.load(),price=s)=='within disposal limit',s>=4955000)
    def test_ledger(self):
        for v in [4960000,4990000]:
            for s in [4950000,4980000,5000000]:
                for l in [0,6000]:
                    for m in range(0,15001,100):
                        z=b.bridge(4980000,v,s,l,m,v-4980000+l)
                        self.assertEqual(z['earnings'],s-(4980000-l))
                        self.assertEqual(z['oci'],4980000-v-l)
                        self.assertEqual(z['comprehensive'],s-v)
                        self.assertEqual(z['closing'],0)
                        self.assertEqual(z['release'],s-4980000+m)
    def test_missing(self):
        for reserve in [-20000,None,-13999]:
            with self.assertRaises(ValueError):b.bridge(4980000,4960000,4950000,6000,9000,reserve)
        with self.assertRaises(ValueError):b.bridge(100,99,98,101,0,100)
    def test_schedule(self):
        r=b.schedule()
        self.assertEqual(r[1][0],F(1040000*20,21))
        self.assertEqual(r[1][-1],0)
        self.assertEqual(r[0][1]+r[1][1],1080000-r[0][0])
        self.assertEqual(r[0][1]+970000-r[1][0],1010000-r[0][0])
    def test_bounds(self):
        for cash in range(0,4700001,1000):
            lo=(4700000-cash+494999)//495000
            self.assertEqual(b.parcels(cash),list(range(lo,9)))
    def test_us(self):
        self.assertIsNone(b.us(985000,None,False))
        self.assertIsNone(b.us(985000,False,None))
        self.assertEqual(b.us(985000,True,None,15000),b.us(985000,False,True,15000))
        self.assertEqual(b.us(985000,True,False,15000)['earnings'],-25000)
        for pv in range(920000,1000001,100):
            z=b.us(pv,False,False)
            self.assertEqual(z['allowance'],1000000-max(960000,pv))
            self.assertEqual(z['reserve']+z['earnings'],-40000)
    def test_transfer(self):
        values=(4850000,5050000)
        net=[v-4951000 for v in values]
        self.assertEqual(net,[-101000,99000])
        self.assertEqual(net[1]-net[0],values[1]-values[0])
        self.assertEqual([4950000+x-4950000 for x in (-12000,12000)],[-12000,12000])
