"""Kitt 11 teaching verifier. One date, signed fixture perimeter, no live interfaces."""
from pathlib import Path
from datetime import datetime,timedelta
import hashlib,json
home=Path(__file__).resolve().parent
def unique(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError('duplicate field '+k)
        d[k]=v
    return d
def parse(raw):
    return json.loads(raw,object_pairs_hook=unique)
def read():
    return parse((home/'kitt11.json').read_bytes())
def stamp(t):
    x=datetime.strptime(t,'%Y-%m-%dT%H:%M:%SZ')
    if x.strftime('%Y-%m-%dT%H:%M:%SZ')!=t:raise ValueError('timestamp')
    return x
def natural(x):
    return type(x)==int and x>=0
def names(xs):
    return type(xs)==list and all(type(x)==str and x for x in xs) and len(xs)==len(set(xs))
def replay(p):
    if not names(p['opening']):raise ValueError('opening')
    stock=set(p['opening'])
    refs=set()
    for ref,way,lots in p['movements']:
        if not ref or ref in refs or not names(lots):raise ValueError('movements')
        refs.add(ref)
        if way=='in' and stock.isdisjoint(lots):stock.update(lots)
        elif way=='out' and stock.issuperset(lots):stock.difference_update(lots)
        else:raise ValueError('movement direction or stock')
    if refs!={'D12','D26'}:raise ValueError('movement coverage')
    return stock
def check(p):
    out={'case':p.get('case'),'status':'HOLD','reasons':[],'free':None,'gross':None,'net':None,'credit':None}
    errors=out['reasons']
    try:
        d=stamp(p['decision'])
        if (p['case'],p['date'],p['currency'],p['owner'],p['issue'])!=('KITT-F-11','2026-12-14','GBP','Kitt','V') or str(d.date())!=p['date']:
            raise ValueError('perimeter')
        def local(s):return stamp(p['date']+'T'+s+'Z')
        m=p['master']
        if m!={'id':'M3','face':100000,'unit':'GBP face','min':2,'max':4}:raise ValueError('master')
        stock=replay(p)
        internal,cust=p['internal'],p['custody']
        if set(cust)!={'K1','K2'} or set(internal)!=set(cust):raise ValueError('accounts')
        if any(not names(internal[i]) or not natural(cust[i]) or len(internal[i])*m['face']!=cust[i] for i in cust):
            errors.append('face')
        if set(internal['K1'])!=stock or internal['K2']:errors.append('membership')
        rights=p['rights']
        if set(rights)!={'P','L','S','R'} or any(not names(xs) or not stock.issuperset(xs) for xs in rights.values()):
            raise ValueError('rights')
        pending=p['pending']
        if not names(pending['buy']) or not stock.isdisjoint(pending['buy']) or not names(pending['sale']) or set(pending['sale'])!=set(rights['S']):
            raise ValueError('pending')
        free=sorted(stock.difference(*rights.values()))
        if not errors:out['free']=free
        lots=p['deliver']
        if not names(lots) or not m['min']<=len(lots)<=m['max']:errors.append('lots')
        if not set(lots)<=set(free):errors.append('unavailable')
        if p['rating']!={'issue':'V','scope':'issue','state':'approved','id':'G17'}:errors.append('rating')
        q=p['mark']
        obs,known,expiry=[stamp(q[k]) for k in ('observed','known','expiry')]
        if not obs<=known<=d:errors.append('knowledge')
        age=int((d-obs).total_seconds())
        out['age_seconds']=age
        if age<0 or age>300:errors.append('age')
        if d>=expiry:errors.append('expiry')
        if (q['issue'],q['kind'],q['size'],q['unit'])!=('V','firm facility',len(lots),'hundredths per hundred') or not q['id'] or not natural(q['price']) or not q['price']:errors.append('mark')
        a=p['agreement']
        if a['id']!='F1' or not stamp(a['start'])<=d<stamp(a['end']):errors.append('version')
        if a['unit']!='bp' or a['draw']!='automatic' or not all(natural(a[k]) for k in ('fee','haircut','room','need')) or a['haircut']>10000:
            errors.append('terms')
        if not errors:
            out['gross']=len(lots)*m['face']*q['price']*(10000-a['haircut'])//100000000
            out['net']=out['gross']-a['fee']
            if out['gross']>a['room']:errors.append('room')
            if out['net']<a['need']:errors.append('cash')
        s=p['service']
        if s['id']!='K14' or not natural(s['prep_seconds']) or not natural(s['travel_seconds']):raise ValueError('service')
        if s['custodian'] is not True or s['lender'] is not True:errors.append('calendar')
        else:
            ready=d+timedelta(seconds=s['prep_seconds'])
            slot=min((local(t) for t in s['dispatch'] if local(t)>=ready),default=None)
            if slot:
                credit=slot+timedelta(seconds=s['travel_seconds'])
                out['credit']=credit.isoformat()+'Z'
            if not slot or credit>local(s['due']):errors.append('late')
    except (KeyError,TypeError,ValueError,OverflowError) as e:
        errors.append('input '+str(e))
    if not errors:out['status']='PROPOSE'
    return out
def export():
    raw=(home/'kitt11.json').read_bytes()
    p=parse(raw)
    return dict(schema='K11.1',source=hashlib.sha256(raw).hexdigest(),
        normalised=hashlib.sha256(json.dumps(p,sort_keys=True,separators=(',',':')).encode()).hexdigest(),
        implementation=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        decision=p['decision'],evidence=[p[k]['id'] for k in ('mark','master','rating','agreement','service')],
        result=check(p))
if __name__=='__main__':print(json.dumps(export(),indent=2))
