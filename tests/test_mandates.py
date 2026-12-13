import unittest,itertools
import mandates as m
from fractions import Fraction as F
class Mandate(unittest.TestCase):
    def test_mix(self):
        for p in range(80000,125001,125):
            n=400000//p
            self.assertEqual(m.target('cap',p),(n,(1000000-n*p)//100000,(1000000-n*p)%100000))
        self.assertEqual(m.target('all'),(3,6,88000))
        self.assertEqual(m.target('nearest'),(4,5,84000))
        self.assertEqual(m.target('exact'),(0,10,0))
    def test_pending(self):
        for s,p in [((2,5,292000),(1,0,-104000)),((3,5,188000),(0,0,0))]:
            self.assertEqual(m.bridge(s,p),(0,1,-100000))
    def test_venue(self):
        for floor,expected in [(2,[2]),(1,[2,3])]:
            self.assertEqual([n for n in range(2,11) if all(m.beck(n,floor).values())],expected)
    def test_cap(self):
        for p in range(100000,105001):
            self.assertEqual(m.cover(p)>=370000,p>=101852)
        self.assertLess(m.cover(F('101851.85')),370000)
        self.assertGreater(m.cover(F('101851.86')),370000)
        self.assertEqual(m.cover(102000,98000),368500)
    def test_matching(self):
        ids=['Elm','Ash','Yew']
        for mask in range(512):
            rows=[[v for j,v in enumerate(ids) if mask & (1<<(3*i+j))] for i in range(3)]
            oracle={a for a in itertools.permutations(ids) if all(x in r for x,r in zip(a,rows))}
            self.assertEqual(set(m.assignments(rows)),oracle)
        with self.assertRaises(ValueError):m.assignments([None])
    def test_block(self):
        self.assertFalse(m.assignments([['Elm','Ash'],['Elm'],['Ash','Yew']],['Yew']))
    def test_clock(self):
        for minute in range(540,921):
            t=f'{minute//60:02d}:{minute%60:02d}'
            r=m.view(t,t)
            self.assertEqual(len(r['parent'])+len(r['sub']),9)
            self.assertEqual(len(r['free']),5-2*(minute>=585)-3*(612<=minute<909))
            self.assertEqual(r['buyer']+r['seller'],262000-30000*(minute>=555)+25000*(minute>=610))
        self.assertNotIn('A3',m.view('15:05','15:05')['free'])
        self.assertIn('A3',m.view('15:05','15:10')['free'])
    def test_replay(self):
        e=m.events()
        self.assertEqual(m.view('10:30','10:30'),m.view('10:30','10:30',e[::-1]+e))
        for row in [dict(e[6],pounds='207999'),dict(e[5],lots='A3 A4 A7 S8'),dict(e[8],lots='A3')]:
            with self.assertRaises(ValueError):m.view('16:00','16:00',[r for r in e if r['event']!=row['event']]+[row])
        with self.assertRaises(ValueError):m.view('16:00','16:00',e+[dict(e[4],pounds='20000')])
        with self.assertRaises(ValueError):m.view('16:00','16:00',[r for r in e if r['action']!='credit'])
    def test_fees(self):
        for x,cost in [(0,610),(90999,610),(91000,540)]:
            self.assertEqual(min(c for _,c,ok in m.remedies(x) if ok),cost)
