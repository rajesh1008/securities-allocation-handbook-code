from freeze11 import *
from itertools import combinations
from decimal import Decimal as D
import unittest

def at(t):return '2026-12-14T'+t+'Z'
class Readiness(unittest.TestCase):
    def test_clean(self):
        r=check(read())
        self.assertEqual((r['status'],r['gross'],r['net'],r['age_seconds'],r['credit']),('PROPOSE',372400,370400,240,at('10:17:00')))
        self.assertEqual(r['free'],['V09','V10','V11','V12'])
    def test_causes(self):
        for time,obs,known,why in [('10:01:00','09:56:00','09:56:08',[]),('10:01:01','09:56:00','09:56:08',['age','late']),('10:01:01','10:00:30','10:00:35',['late']),('10:00:00','09:54:59','09:55:07',['age']),('10:00:00','09:56:00','10:00:02',['knowledge'])]:
            p=read()
            p['decision']=at(time)
            p['mark'].update(observed=at(obs),known=at(known))
            self.assertEqual(check(p)['reasons'],why)
    def test_tick(self):
        for seconds in range(-65,75):
            p=read()
            p['decision']=(stamp(at('10:01:00'))+timedelta(seconds=seconds)).isoformat()+'Z'
            self.assertEqual(check(p)['status']=='PROPOSE',seconds<=0)
    def test_reports(self):
        for key,value,reason in [('kind','bid','mark'),('issue','X','mark'),('size',3,'mark'),('expiry',at('10:00:00'),'expiry')]:
            p=read()
            p['mark'][key]=value
            self.assertIn(reason,check(p)['reasons'])
    def test_duplicates(self):
        self.assertRaises(ValueError,parse,'{"x":{"q":1,"q":3}}')
        p=read()
        p['deliver'][-1]='V10'
        self.assertIn('lots',check(p)['reasons'])
        p=read()
        p['movements'].append(p['movements'][0])
        self.assertEqual(check(p)['status'],'HOLD')
    def test_membership(self):
        p=read()
        p['internal']['K1'][-1]='V13'
        self.assertEqual(check(p)['reasons'],['membership'])
        p=read()
        p['internal']['K2'].append(p['internal']['K1'].pop())
        self.assertEqual(check(p)['reasons'],['face','membership'])
    def test_independent_locks(self):
        for pair in combinations(range(1,13),2):
            p=read()
            p['rights']['L']=['V%02d'%x for x in pair]
            r=check(p)
            expect=['V%02d'%i for i in range(8,13) if i not in pair]
            self.assertEqual(r['free'],expect)
            self.assertEqual(r['status']=='PROPOSE',max(pair)<=8)
    def test_coverage(self):
        for group,field in [('pending','buy'),('custody','K2'),('rights','L'),('agreement','unit'),('service','lender')]:
            p=read()
            del p[group][field]
            self.assertEqual(check(p)['status'],'HOLD')
        p=read()
        p['pending']['buy']=[]
        self.assertEqual(check(p)['status'],'PROPOSE')
    def test_limits(self):
        for price in [9789,9790,9791,9800,9868,9869,9900]:
            for haircut in [0,5,500,510,511,600]:
                p=read()
                p['mark']['price']=price
                p['agreement']['haircut']=haircut
                r=check(p)
                value=D(400000)*D(price).scaleb(-4)
                draw=int(value-value*D(haircut).scaleb(-4))
                self.assertEqual((r['gross'],r['net']),(draw,draw-2000))
                self.assertEqual(r['status']=='PROPOSE',372000<=draw<=375000)
    def test_undefined(self):
        p=read()
        p['agreement']['unit']=''
        self.assertIsNone(check(p)['gross'])
        p=read()
        p['agreement']['haircut']=0
        self.assertEqual(check(p)['reasons'],['room'])
        p['agreement']['haircut']=600
        self.assertEqual(check(p)['reasons'],['cash'])
    def test_authority(self):
        for group,field,value,reason in [('rating','scope','issuer','rating'),('agreement','end',at('10:00:00'),'version'),('service','lender',False,'calendar'),('service','custodian',None,'calendar'),('service','dispatch',[],'late')]:
            p=read()
            p[group][field]=value
            self.assertEqual(check(p)['reasons'],[reason])
