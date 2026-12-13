import unittest
from desk import *
class Checks(unittest.TestCase):
    def test_targets(self):
        d=targets()
        self.assertEqual({k:(x['cash'][0],x['bonds'],x['annual_10k']) for k,x in d.items()},
           dict(M1=(50,50,350),M2=(60,40,320),M3=(65,35,305),Tight=(60,40,320),
                Willow=(30,10,110),Early6=(30,10,110),Early8=(25,15,125)))
        self.assertEqual(d['M3']['cash'],[65,35,55])
        self.assertEqual(d['M2']['duration'][1],'16/7')
    def test_all_floors(self):
        for step in [1,5,10,12]:
            for floor in range(101):
                r=mix(100,floor,2,step,[],False)
                b=min(50,100-floor)//step*step
                self.assertEqual((r['bonds'],r['annual_10k']),(b,200+3*b))
    def test_jump(self):
        self.assertEqual(mix(100,F(5001,100),2,10,[],False)['annual_10k'],320)
    def test_impossible(self):
        self.assertEqual(mix(100,101,2,1,[],False),dict(status='INFEASIBLE',shortfall_m=1))
    def test_timing(self):
        self.assertEqual(mix(100,30,2,1,[20,-30],False)['bonds'],50)
        self.assertEqual(mix(100,30,2,1,[-30,-4,20],True)['bonds'],33)
    def test_group(self):
        for case,want in [((60,40,25,20),[(350,50,0),(330,30,20)]),((50,50,15,25),[(370,50,10),(330,30,20)])]:
            for local in (False,True):
                self.assertEqual(blocks(*case,local),want[local])
                self.assertEqual(pairs(*case,local),want[local])
    def test_pledge_late_and_revision(self):
        r=run()
        self.assertEqual(r['prior']['selected'],['L17'])
        self.assertEqual(r['cutoff']['state'],'HOLD')
        self.assertEqual(r['cutoff']['shortfall_gbp'],2000000)
        self.assertEqual(r['cutoff']['best_effort_path_gbp'][2],28000000)
        self.assertEqual(r['conditional_release']['selected'],['L17'])
        self.assertEqual(r['conditional_release']['options']['L17']['capacity_gbp'],10800000)
    def test_future(self):
        db=seed()
        db.execute("INSERT INTO status VALUES('L17',1,NULL,'2026-12-15T09:10','2026-12-14T08:29')")
        self.assertEqual(draft_allocation(db)['state'],'HOLD')
    def test_repeat(self):
        db=seed()
        self.assertEqual(draft_allocation(db),draft_allocation(db))
        self.assertEqual(db.execute('SELECT count(*) FROM decision').fetchone()[0],1)
    def test_preserve_unknown(self):
        db=seed()
        db.execute("DELETE FROM terms WHERE lot_id='L18'")
        self.assertEqual(len(freeze_inventory(db)),4)
        with self.assertRaisesRegex(ValueError,'missing L18'): draft_allocation(db)
    def test_haircut_input(self):
        with self.assertRaises(sqlite3.IntegrityError): seed().execute('UPDATE terms SET haircut_bp=12000')
    def test_uses(self):
        rows=freeze_inventory(seed())
        for s in [['L17'],['L18','L18'],['L19'],['L20']]:
            with self.assertRaises(ValueError): verify_feasibility(rows,s,10000000,CUT,DUE)
    def test_duplicate(self):
        with self.assertRaises(sqlite3.IntegrityError): seed().execute('INSERT INTO lots SELECT * FROM lots')
if __name__=='__main__': unittest.main()
