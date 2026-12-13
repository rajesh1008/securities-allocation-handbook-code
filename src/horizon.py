"""Fixed ninety-day teaching case. Amounts in GBP. Bid per hundred."""
from decimal import Decimal as D, ROUND_CEILING
import json
def sale(bid, fee=0, need=620000):
    bid,fee,need=map(D,(str(bid),str(fee),str(need)))
    if any(not a.is_finite() or a<0 for a in [bid,fee,need]) or bid!=bid.quantize(D('.01')):
        raise ValueError('Use a non-negative bid on the 0.01 grid and non-negative amounts')
    t=D(90)/360
    accrued=60000*t
    receipt=10000*bid+accrued
    repay=360000*(1+D('.055')*t)
    other=600000*(1+D('.04')*t)
    balance=receipt-repay-fee
    def threshold(amount):
        return ((amount+repay+fee-accrued)/10000).quantize(D('.01'),rounding=ROUND_CEILING)
    return dict(receipt=receipt,after_loan_fee=balance,relative=balance-other,
                customer_surplus=balance-need,investment_bid=threshold(other),
                joint_bid=threshold(max(other,need)))
if __name__=='__main__':
    print(json.dumps([{'bid':b,'fee':f,**sale(b,f)} for b,f in
        [('97.20',0),('95.60',600),('96.50',600),('97.06',600)]],default=str,indent=2))
