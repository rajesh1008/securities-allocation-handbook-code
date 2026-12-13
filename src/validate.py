from desk import *
import platform,sys,subprocess,io,contextlib
dest=home.parent/'evidence'
dest.mkdir(exist_ok=True)
def command(name,args):
    r=subprocess.run([sys.executable,*args],cwd=home,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    (dest/name).write_text(r.stdout)
    print(r.stdout[:1350])
    r.check_returncode()
for name in ['starter','pooled']: command(name+'.txt',[name+'.py'])
command('tests.txt',['-m','unittest','-v','test_desk','test_cases','test_lots','test_income','test_curve5','test_mandates','test_liquidity7','test_books8','test_entity9','test_score10','test_freeze11','test_hand12','test_lp13','test_milp14','test_coll15','test_ladder16','test_stress17','test_robust18','test_part4_labs','test_part5_service','test_part6_capstone'])
(dest/'trace.json').write_text(json.dumps(run(),indent=2))
(dest/'runtime.txt').write_text(f"Python {platform.python_version()}\n{platform.system()} {platform.machine()}\nSQLite {sqlite3.sqlite_version}\n")
with (dest/'frontier.csv').open('w') as f:
    w=csv.writer(f)
    w.writerow(['floor_m','divisible_annual_10k','blocks10_annual_10k'])
    for i in range(10001):
        m=F(i,100)
        w.writerow([str(float(m)),str(float(200+3*min(50,100-m))),200+30*int(min(50,100-m)//10)])
with (dest/'rejections.txt').open('w') as f:
    for s in [['L17'],['L18','L18'],['L19'],['L20']]:
        try: verify_feasibility(freeze_inventory(seed()),s,10000000,CUT,DUE)
        except ValueError as e: print(s,str(e),file=f)
        else: raise AssertionError(s)
    db=seed()
    db.execute("DELETE FROM terms WHERE lot_id='L18'")
    try: draft_allocation(db)
    except ValueError as e: print('No offer:',str(e),file=f)
    else: raise AssertionError('missing terms')
ns={}
for path in home.glob('*.ipynb'):
    with (dest/(path.stem+'-cells.txt')).open('w') as f,contextlib.redirect_stdout(f):
        for c in json.loads(path.read_text())['cells']:
            if c['cell_type']=='code': exec(''.join(c['source']),ns)
command('cases.json',['cases.py'])
command('accounts.json',['accounts.py'])
for name in ['returns','lot','yields']: command(name+'.json',[name+'.py'])
subprocess.run([sys.executable,str(home/'extension.py')],check=True)
command('funding.json',['funding.py'])
command('horizon.json',['horizon.py'])
command('income.json',['income.py'])
command('curve5.json',['curve5.py'])
command('mandates.json',['mandates.py'])
command('liquidity7.json',['liquidity7.py'])
command('books8.json',['books8.py'])
command('entity9.json',['entity9.py'])
command('score10.json',['score10.py'])
command('freeze11.json',['freeze11.py'])
command('hand12.json',['hand12.py'])
command('grid12.csv',['hand12.py','--grid'])
