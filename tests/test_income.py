import unittest,tempfile
from fractions import Fraction as F
import income as i
class Checks(unittest.TestCase):
    def test_cross(self):
        for start in range(360):
            for days in (1,45,90,360):
                self.assertEqual(i.cross(start,start+days)['cash'],F(days*200,9)-800)
    def test_missing(self):
        r=i.cross(315,405,False)
        self.assertEqual((r['cash'],r['outstanding']),(-6800,8000))
    def test_ex(self):
        for d in range(1,360):
            full,c=i.invoice(d,d)
            reduced,z=i.invoice(d,d-1)
            self.assertEqual((full-reduced,c-z),(8000,8000))
    def test_yield(self):
        for c in range(21):
            r=i.premium(c)
            self.assertEqual(r['net'],-r['cost']/200)
    def test_replication(self):
        for s in range(-100,1100,50):
            for y in (0,300,600):
                r=i.bridge(s,y)
                self.assertEqual(r['delivery']*(1+r['forward']),100)
                self.assertEqual(r['roll']>0,s<y)
                self.assertEqual(r['anchor']-r['open'],r['open']*F(y,10000))
    def test_coupon_forward(self):
        p=F(4,103)*100+104*F(100,106)**2
        self.assertEqual((p*F(103,100)-4)*1000,i.report()['forward_coupon'])
    def test_representation(self):
        for shift in range(-30,31):
            self.assertEqual(i.package(80+shift,940-shift)['relative'],-10)
        self.assertEqual(i.package(30,1010,True)['closing'],F(9791,10))
        self.assertIsNone(i.package(30,1010)['closing'])
    def test_quanta(self):
        self.assertEqual((i.best(),i.best(late=True),i.best(line=0)),(4,2,0))
        self.assertEqual(i.best(reserve=F('15084.34')),4)
        self.assertEqual(i.best(reserve=F('15084.35')),5)
    def test_independent_draw(self):
        # Independent rounded bounds from hand work, plus breakpoints between lots
        for late in (False,True):
            for r in range(0,50001,250):
                bound=max(0,min(6,int((r-500)//(2816.868365+100+4000*late))))
                self.assertEqual(i.best(late=late,reserve=r),bound)
    def test_pairing(self):
        with tempfile.TemporaryDirectory() as d:
            p=i.Path(d)/'t.csv'
            head='state,buyer_bp,loan_bp,weight_pct\n'
            p.write_text(head+'weak,900,300,50\nstrong,300,600,50\n')
            for a,b in zip(i.rows(),i.rows(path=p)):
                self.assertEqual(a['mean'],b['mean'])
                if a['lots']:self.assertLess(b['draw'],a['draw'])
            p.write_text(head+'strong,900,600,50\nstrong,300,300,50\n')
            with self.assertRaises(ValueError):i.best(path=p)
    def test_risk(self):
        for h in range(-1500,2001):
            r=i.risk(h)
            self.assertEqual(r['loss'],F(1000000*h,10500+h))
            self.assertGreaterEqual(r['estimate'],r['loss'])
        self.assertLess(i.risk(300)['loss'],28000)
        self.assertGreater(i.risk(300)['estimate'],28000)
        with self.assertRaises(ValueError):i.risk(-10500)
    def test_duration(self):
        prior=i.duration(0)
        for c in range(1,31):
            r=i.duration(c)
            self.assertLess(r['fixed_cost'],prior['fixed_cost'])
            self.assertGreater(r['fixed_face'],prior['fixed_face'])
            self.assertLess(abs(r['fixed_face']-r['two_sided_face']),F(1,100000))
            prior=r
    def test_counter(self):
        ratio=F(105,108)
        r=i.duration(5)
        self.assertEqual(r['wait'],F(41,21))
        self.assertEqual(r['stress'],1000000*(1-(ratio+20*ratio**2)/21))
