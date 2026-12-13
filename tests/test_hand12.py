import unittest
from fractions import Fraction as F
import hand12 as h

class Paper(unittest.TestCase):
    def test_segment(self):
        q=h.case()
        self.assertEqual(h.interval(q),(0,50))
        self.assertEqual(h.ends(q),(F(7,2),[50]))
        self.assertEqual(h.grid_best(q),h.ends(q))
        self.assertEqual(len([r for r in h.grid(q) if not r[-1]]),51)
    def test_rows(self):
        g=list(h.grid(h.case()))
        self.assertEqual(g[51],(49,51,204,F('3.53'),'duration'))
        self.assertEqual(g[71][-1],'cash|duration')
    def test_zero_slope(self):
        self.assertEqual(h.ends(h.case(bond_rate='0.02')),(2,[0,50]))
        self.assertEqual(len(h.grid_best(h.case(bond_rate='0.02'))[1]),51)
    def test_negative_slope(self):
        self.assertEqual(h.ends(h.case(bond_rate='-0.01')),(2,[0]))
    def test_reversal(self):
        q=h.case(cash_duration='4',bond_duration='0',bond_rate='0.01')
        self.assertEqual(h.interval(q),(50,70))
        self.assertEqual(h.grid_best(q),h.ends(q))
    def test_same(self):
        for cap,expect in [('2',(0,70)),('1.99',None)]:
            q=h.case(cash_duration='2',bond_duration='2',cap=cap)
            self.assertEqual(h.interval(q),expect)
            self.assertEqual(h.grid_best(q),h.ends(q))
    def test_discrete(self):
        q=h.case(cash_duration='.2',bond_duration='4.4')
        self.assertEqual(h.ends(q)[1],[F(300,7)])
        self.assertEqual(h.grid_best(q,F(1,7)),h.ends(q))
        self.assertEqual(h.grid_best(q,F(1,10))[1],[F('42.8')])
        self.assertEqual(h.grid_best(q)[1],[42])
        self.assertEqual(list(h.grid(q))[43][2],F('200.6'))
    def test_step(self):
        q=h.case(min_cash='50.000001')
        self.assertEqual(h.grid_best(q,10),(F('3.2'),[40]))
        for bad in (0,-1,.1,True):
            with self.assertRaises(ValueError):h.grid_best(q,bad)
    def test_incompatible(self):
        q=h.case(min_cash='51',min_bond='50')
        self.assertIsNone(h.interval(q))
        self.assertIsNone(h.grid_best(q))
    def test_no_lattice(self):
        q=h.case(min_cash='49.6',min_bond='49.6',cap='1.996')
        self.assertEqual(h.interval(q),(F('49.6'),F('49.9')))
        self.assertIsNone(h.grid_best(q))
    def test_precision(self):
        with self.assertRaises(TypeError):h.case(cap=.1)
        with self.assertRaises(ValueError):h.case(floor='20')
        self.assertGreater(F(.1),F('0.1'))
    def test_tightness(self):
        for floor,bond in [(40,50),(50,50),(60,40)]:
            self.assertEqual(h.ends(h.case(min_cash=str(floor)))[1],[bond])
    def test_polygon(self):
        self.assertEqual(h.crossings(),[(30,0),(30,50),(70,30),(100,0)])
        self.assertEqual(h.crossings(h.SERVICE+h.SERVICE),h.crossings())
    def test_edge(self):
        rate=F('.04')
        self.assertEqual(h.corners(rate),(F('2.6'),[(30,50),(70,30)]))
        self.assertEqual(h.service_grid(rate),(F('2.6'),[(130-2*b,b) for b in range(50,29,-1)]))
    def test_opposite_ends(self):
        for r,v,p in [('.03','2.3',(70,30)),('.05','3.1',(30,50))]:
            self.assertEqual(h.corners(F(r)),(F(v),[p]))
            self.assertEqual(h.service_grid(F(r)),h.corners(F(r)))
    def test_shared_omission(self):
        r=F('.05')
        bad=h.service_grid(r,False)
        self.assertEqual(bad,(F('3.5'),[(50,50)]))
        self.assertEqual(h.corners(r,h.SERVICE[:-1]),bad)
        self.assertNotEqual(h.corners(r),bad)
