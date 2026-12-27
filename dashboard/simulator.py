"""Eight-week night scenarios at observed discount, refund and city mix."""
from math import ceil
from fractions import Fraction
from metrics import rollup, select

def defaults(grid, ledger, cities):
    rows,_=select(grid,ledger,cities,grid.week.unique(),range(4))
    t=rollup(rows)
    n=int(t.orders)
    # Verified by the local builder against the enabled store calendar.
    nights=224*len(cities)
    assert abs(t.store_cost+t.empty_cost-2300*nights)<1e-6
    return dict(volume=n,fee=t.delivery_fee/n,basket=t.gmv/n,rider=t.rider/n,
                rate=2300.,discount=t.discount/n,refund=t.refund_effect/n,nights=nights)

def simulate(volume,fee,basket,rider,rate,discount,refund,nights,reverse=False):
    # Use the decimal inputs exactly through division and ceiling. No tolerance
    # or rounding of the observed means can erase a genuine small shortfall.
    basket,discount,fee,rider,refund,rate=(Fraction(str(x)) for x in
                                          (basket,discount,fee,rider,refund,rate))
    unit=Fraction(22,100)*(basket-discount)+fee-rider-7+(refund if reverse else 0)
    bill=nights*rate
    total=volume*unit-bill
    threshold=ceil(bill/unit) if unit>0 else (0 if bill==0 else None)
    return dict(volume=volume,unit=float(unit),bill=float(bill),total=float(total),
                per_order=float(total/volume) if volume else None,threshold=threshold,
                pace=volume/nights,required=threshold/nights if threshold is not None else None)
