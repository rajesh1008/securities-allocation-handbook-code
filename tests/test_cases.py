import unittest,tempfile,sqlite3
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from claims import D4,F8,submit
from cases import *
class Checks(unittest.TestCase):
    def test_joint(self):
        for moves,limit in [([-8,-30,20],31),([-30,20],35),([-8,20],46)]:
            v=100;low=v
            for m in moves:v+=m;low=min(low,v)
            self.assertEqual(min(low-30,low//2),limit)
            self.assertEqual(mix(100,30,2,1,moves,True)['bonds'],limit)
    def test_deadline(self):
        self.assertEqual([last_start(q) for q in ([2,3,4],[3,5,6],[2,3,4,3])],[526,521,523])
    def test_sweep(self):
        for x in [0,666666,666667,1000000,6000000]:
            self.assertEqual(route(x),((26*M+x)*3//(8*5*M))*5*M)
    def test_repeat(self):
        a,b,c,d,e=rehearse()
        self.assertEqual(dict(a,replay=True),b)
        self.assertEqual(c['conflicts'],[dict(ref='REQ-D4',minutes=160)])
        self.assertEqual((d['result'],e['result']),('CHANGED_REQUEST','RESERVED'))
    def test_permissions(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a'
            self.assertEqual(submit(p,D4,'viewer')['result'],'DENIED')
            self.assertEqual(submit(p,replace(D4,lot='unknown'))['result'],'CHECK_SOURCE')
            self.assertEqual(submit(p,replace(D4,start=690))['result'],'INVALID')
    def test_concurrent(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a'
            with ThreadPoolExecutor(2) as pool:
                results=list(pool.map(lambda c:submit(p,c),[D4,F8]))
            self.assertEqual(sorted(r['result'] for r in results),['CONFLICT','RESERVED'])
            with sqlite3.connect(p) as db:
                live=db.execute('SELECT first,last FROM attempts WHERE accepted=1').fetchall()
                self.assertEqual(max(sum(a<=i<b for a,b in live) for i in range(1440)),1)
            db.close()
    def test_invoice(self):
        self.assertEqual(bill()['debit'],29752500)
        self.assertEqual(bill(quote=9915,basis='dirty'),bill())
        self.assertEqual(bill(quote=9839)['debit'],29749500)
        self.assertEqual(bill(blocks=2)['debit'],19837500)
        self.assertEqual(bill(174)['debit'],30378587)
        self.assertEqual(bill(175,'seller')['debit'],29483478)
    def test_coupon(self):
        from decimal import Decimal as D, ROUND_HALF_UP
        for i in range(184):
            buyer=bill(i);seller=bill(i,'seller')
            self.assertEqual(buyer['debit']-seller['debit'],900000)
            self.assertEqual(seller['accrual'],-int((D(184-i)*900000/184).quantize(D('1'),rounding=ROUND_HALF_UP)))
    def test_incomplete(self):
        for x in [dict(recipient=None),dict(basis='unclear'),dict(days=184),dict(blocks=0)]:
            with self.assertRaises(ValueError):bill(**x)
        self.assertEqual(penny(F(-1,2)),-1)
    def test_cutoff(self):
        self.assertEqual(snapshot('10:04')['credited'],0)
        self.assertEqual(snapshot('10:05')['unmatched'],['S1a','S1b'])
        self.assertEqual(snapshot('10:06')['settled'],2)
        self.assertEqual(snapshot('10:15')['eligible_free'],['S1b'])
        self.assertEqual(snapshot('10:55')['balance_pence'],247500)
    def test_reruns(self):
        rows=events()
        self.assertEqual(earliest(rows),'11:05')
        self.assertEqual(earliest([r for r in rows if r['ref']!='H1']),'10:18')
        self.assertEqual(earliest(rows,2),'10:57')
    def test_bad_evidence(self):
        rows=events()
        self.assertEqual(snapshot('10:55',rows+rows),snapshot('10:55'))
        with self.assertRaises(ValueError):snapshot('10:55',rows+[dict(rows[2],units='S1a')])
        rows[-2]['amount_pence']='9922500'
        with self.assertRaises(ValueError):snapshot('10:55',rows)
class Accounts(unittest.TestCase):
    def test_mapping(self):
        from accounts import scenarios
        s=scenarios()
        self.assertEqual(s['clean']['verified_free'],2)
        self.assertEqual(s['changed']['combined_delta'],0)
        self.assertEqual(s['changed']['by_account'],{'own':2,'client':-2})
        self.assertIsNone(s['changed']['verified_free'])
        self.assertEqual(s['missing']['unresolved'],7)
        self.assertIsNone(s['missing']['verified_free'])
    def test_duplicate_statement(self):
        from accounts import reconcile,STATEMENTS,DETAIL
        with self.assertRaises(ValueError):reconcile(STATEMENTS*2,DETAIL)
    def test_nickname(self):
        from accounts import reconcile,STATEMENTS,DETAIL
        self.assertEqual(reconcile([(p,r,'NEW',q) for p,r,_,q in STATEMENTS],DETAIL),reconcile(STATEMENTS,DETAIL))
