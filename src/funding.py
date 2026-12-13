"""Chapter 3.3. All amounts in GBP, simple half years, no tax or default."""
from decimal import Decimal as D
import json

def compare(deposit,loan,renew=None,capitalise=False):
    a,b=D(deposit),D(loan)
    if a<0 or b<0 or a+b!=960000:raise ValueError('sources')
    lost=a*D('.04')
    if renew is None:
        if capitalise:raise ValueError('fixed loan')
        first=D(0); second=b*D('.055')
    else:
        first=b*D('.05')/2
        second=(b+first*capitalise)*D(renew)/2
    improvement=D(100000)-lost-first-second
    return dict(lost=lost,first=first,second=second,benefit=improvement)
def worksheet():
    return {label:compare(*params) for label,params in [
        ('deposit',(960000,0)),('loan',(0,960000)),('mixed',(600000,360000)),
        ('renew',(600000,360000,'.09')),('capitalised',(600000,360000,'.09',True))]}
if __name__=='__main__':print(json.dumps(worksheet(),indent=2,default=str))
