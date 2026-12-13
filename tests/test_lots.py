import unittest,itertools
from fractions import Fraction as F
from decimal import Decimal as D
from dataclasses import replace
import returns as r, lot as l, yields as y

class Correction(unittest.TestCase):
    def test_views(self):
        rows=r.traces()['views']
        self.assertEqual([(len(q['confirmed_units']),q['cash_pence']) for q in rows],
            [(3,247500),(3,247500),(2,247500),(2,10162500),(2,247500),(3,247500)])
        self.assertEqual(rows[1]['proposal_units'],[])
        self.assertEqual(rows[3]['proposal_units'],['S2a'])
    def test_h1(self):
        q=r.traces()['impaired']
        self.assertEqual(q['status'],'H1_IMPAIRED')
        self.assertEqual(q['unreserved'],['S1b','S2a'])
        self.assertFalse(q['proposal_units'])
    def test_cash(self):
        q=r.traces()['fee']
        self.assertEqual((q['cash_pence'],q['residual_pence'],q['status']),(10170000,7500,'CASH_BREAK'))
    def test_reorder(self):
        a=r.view('11:30','11:30')
        for p in itertools.permutations(r.packet()):self.assertEqual(r.view('11:30','11:30',p),a)
        self.assertEqual(r.traces()['replay'],dict(a,receipts=4))
    def test_bad_receipts(self):
        w,b,c=r.packet()
        for x in (replace(b,receipt='r5',unit='S1a'),replace(c,receipt='r6',amount_pence=1),replace(w,receipt='r7',account='S882'),c):
            with self.assertRaises(ValueError):r.view('11:30','11:30',(w,b,c,x))
    def test_cash_first(self):
        w,b,c=r.packet()
        x=r.view('11:23','11:23',(w,b,replace(c,known='11:22')))
        self.assertEqual((x['status'],x['cash_pence']),('AWAIT_SECURITY',10162500))
    def test_no_future(self):
        with self.assertRaises(ValueError):r.view('11:25','11:20')
        w,b,c=r.packet()
        self.assertEqual(r.view('11:19','11:19',(w,)),r.view('11:19','11:19'))
    def test_all_clocks(self):
        for m in range(10,31):
            for k in range(m,31):
                x=r.view('11:'+str(m),'11:'+str(k))
                returned=int(m>=16 and k>=24)
                refund=int(m>=17 and k>=29)
                self.assertEqual((len(x['confirmed_units']),x['cash_pence']),(3-returned,247500+refund*9915000))

class Lot(unittest.TestCase):
    def test_factor(self):
        self.assertEqual(l.principal(750000,D('.80'),D('.77')),22500)
        self.assertEqual(l.principal(1000000,D('.8'),D('.77')),30000)
        with self.assertRaises(ValueError): l.principal(100,D('.8'),D('.81'))
    def test_basis(self):
        for price,basis,amount in [('97.625','current','751800'),('75.17125','original','751800'),('97.63','current','751838.50'),('75.17','original','751787.50')]:
            self.assertEqual(l.invoice(D(price),basis),D(amount))
        with self.assertRaises(ValueError):l.invoice(D('97'),'unknown')
    def test_ticks(self):
        for i in range(32):self.assertEqual(F(l.quote32(97,i)),F(97*32+i,32))
        for x in [-1,32,'20']:
            with self.assertRaises(ValueError):l.quote32(97,x)
    def test_calendar(self):self.assertEqual(l.jointday(),'2026-09-30')
    def test_cash(self):
        self.assertEqual(l.consideration(D('97.625'),'current',blocks=2),D('375856.25'))
        self.assertEqual(l.capacity(3,D('.08')),D('518681.62'))
        self.assertEqual(l.capacity(4,D('.21')),D('593852.87'))
    def test_late(self):
        self.assertEqual(l.allocation('09:00')['gap'],D('81318.38'))
        self.assertEqual(l.allocation('09:45')['chosen'],['O2','O3','O4','N1'])
        self.assertEqual(l.allocation('09:45','09:46')['status'],'HOLD')
        self.assertEqual(l.allocation('09:46')['timely_capacity'],0)
        self.assertEqual(l.allocation('09:45',haircut=D('.21'))['chosen'][-1],'N2')
    def test_all_subsets(self):
        for h in range(101):
            units=['O2','O3','O4','N1','N2']
            cash=F(192500)*F(781,800)*F(100-h,100)
            oracle=next((list(c) for k in range(1,6) for c in itertools.combinations(units,k) if int(len(c)*cash*100)>=60000000),[])
            self.assertEqual(l.allocation('09:45',haircut=D(h)/100)['chosen'],oracle)

class Yield(unittest.TestCase):
    def test_inverse(self):
        for rate in range(-20,31):
            p=y.price(rate/100)
            self.assertAlmostEqual(y.solve(p),y.root(p),places=12)
            self.assertAlmostEqual((p*(1+y.solve(p))-6)*(1+y.solve(p)),106,places=10)
    def test_annual(self):
        for p in (96,100,104,106,108):self.assertAlmostEqual(y.solve(p,(106,)),(106-p)/p,places=12)
    def test_invalid(self):
        for x in (-1,-2):
            with self.assertRaises(ValueError):y.price(x)
        for p in [0,1,1000]:
            with self.assertRaises(ValueError):y.solve(p)
        with self.assertRaises(ValueError):y.solve(100,(-2,110))
    def test_reinvest(self):
        self.assertAlmostEqual(y.growth(y.price(.05),.05),.05)
        self.assertLess(y.growth(y.price(.05),0),.05)
        self.assertGreater(y.growth(y.price(.05),.09),.05)

class Funding(unittest.TestCase):
    def test_outcomes(self):
        from funding import worksheet
        self.assertEqual([r['benefit'] for r in worksheet().values()],[61600,47200,56200,50800,50395])
    def test_sources(self):
        from funding import compare
        with self.assertRaises(ValueError):compare(960000,960000)
        for x in range(0,960001,10000):
            loan=960000-x
            self.assertEqual(compare(x,loan)['benefit'],D(1060000)-loan*D('1.055')-x*D('1.04'))
    def test_roll(self):
        from funding import compare
        self.assertEqual(compare(600000,360000,'.06')['benefit'],56200)
        self.assertEqual(compare(600000,360000,'.09',True)['benefit'],1060000-385605-624000)

class Horizon(unittest.TestCase):
    def test_invoices(self):
        from horizon import sale
        r=sale('97.20')
        self.assertEqual([r[k] for k in ('receipt','after_loan_fee','relative','customer_surplus')],[987000,622050,16050,2050])
        self.assertEqual(sale('96.50',600)['customer_surplus'],-5550)
        with self.assertRaises(ValueError):sale('95.595')
    def test_bid_grid(self):
        from horizon import sale
        # Independent change in clean value and elapsed income, in whole pounds.
        for fee in [0,501,600]:
            for need in [580000,620000]:
                pairs=[(b,100*(b-9600)+4050-fee) for b in range(9500,9851)]
                for b,delta in pairs:
                    self.assertEqual(sale(D(b)/100,fee,need)['relative'],delta)
                for field,minimum in [('investment_bid',0),('joint_bid',max(0,need-606000))]:
                    first=next(b for b,delta in pairs if delta>=minimum)
                    self.assertEqual(sale(0,fee,need)[field]*100,first)
