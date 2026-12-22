"""Supplementary anytime GA/SA. These are not the archived implementations from Table 2."""
import time, math, random, ctypes as c, os
from pathlib import Path
lib=c.CDLL(os.getenv('WTC_INSERT_LIB','/private/tmp/wtc_recheck_20/wtc_insert.dylib'))
lib.make_engine.argtypes=[c.c_int,c.POINTER(c.c_double),c.POINTER(c.c_double)]
lib.make_engine.restype=c.c_void_p
lib.solve.argtypes=[c.c_void_p,c.POINTER(c.c_int),c.POINTER(c.c_int)]
lib.solve.restype=c.c_double
lib.release_engine.argtypes=[c.c_void_p];lib.release_engine.restype=None
expected=dict(OPERATION_START=10,OPERATION_END=16,AREA_SIZE=10,VEHICLE_SPEED=25,MAX_TRIP_TIME=3,SERVICE_TIME=.05,PASSENGER_MAX_RIDE_TIME_MINUTES=70,PASSENGER_MAX_EXCESS_RIDE_TIME_MINUTES=30,HARD_CARGO_PICKUP_TIMEWINDOW=True,PASSENGER_CAPACITY=15,CARGO_CAPACITY=20,PASSENGER_WEIGHT_KG=65,CARGO_UNIT_WEIGHT_KG=1,ENERGY_BASE=.18,ENERGY_WEIGHT_REF=10000,ELECTRICITY_PRICE=1,PASSENGER_DELAY_COST=.6,CARGO_DELAY_COST=.06,CARGO_DELAY_TIER1_MIN=30,CARGO_DELAY_TIER2_MIN=60,CARGO_DELAY_COST_30_60=.18,CARGO_DELAY_COST_60_PLUS=.36,VEHICLE_COST=20,ALPHA_ENERGY=1,ALPHA_DELAY=2.5,ALPHA_VEHICLE=3,ALPHA_REJECT=575)
def run(sample, config, profile, n, arm, seed, budget_s):
    t0=time.monotonic_ns();deadline=int(budget_s*1e9)
    assert arm in ('GA','SA') and n in (25,50,100,200)
    for key,value in expected.items():assert config[key]==value,(key,config[key],value)
    xy=[sample['depot'].tolist()]+sample['loc'].tolist()
    windows=sample['time_windows'].tolist()
    hp=sample['demand_passenger'].tolist();fc=sample['demand_cargo'].tolist()
    kind=sample['node_type'].tolist()
    data=xy[0]+[0.]*5
    for i in range(2*n):data+=xy[i+1]+windows[i]+[hp[i],fc[i],kind[i]]
    b=[1/profile['energy_cost_raw'],1.5/profile['passenger_delivery_delay_cost_raw'],2.5/profile['cargo_delay_cost_raw'],60/profile['vehicle_cost_norm']]
    engine=lib.make_engine(n,(c.c_double*len(data))(*data),(c.c_double*4)(*b))
    output=(c.c_int*(3*n+2))()
    best=float('inf'); entries=[];scores=[];calls=0;steps=0;first=None;init_ns=None
    rng=random.Random(int(seed))
    indices=range(n);initial=sorted(range(1,n+1),key=lambda x:windows[x-1][1])
    def evaluate(order):
        nonlocal calls,first,best
        v=lib.solve(engine,(c.c_int*n)(*order),output)
        if v<best:
            seq=output[1:output[0]+1];stamp=time.monotonic_ns()-t0
            if stamp<=deadline:
                entries.append((stamp,seq));scores.append(v);best=v
        else:stamp=time.monotonic_ns()-t0
        if first is None:first=stamp
        if stamp<=deadline:calls+=1
        return v
    def mutate(a):
        i,j=sorted(rng.sample(indices,2));op=rng.randrange(3);b=a.copy()
        if op==0:b[i],b[j]=b[j],b[i]
        elif op==1:b[i:j+1]=a[i:j+1][::-1]
        else:
            size=rng.randint(1,3);i=rng.randrange(n-size+1);j=rng.randrange(n-size+1)
            piece=b[i:i+size];del b[i:i+size];b[j:j]=piece
        return b
    try:
        current=initial;value=evaluate(current)
        if arm=='GA':
            pop=[(value,initial)]
            for i in range(7):
                if time.monotonic_ns()-t0>=deadline:break
                a=initial.copy()
                if i<4:a.sort(key=lambda x:windows[x-1][1]+rng.uniform(-.5,.5))
                else:rng.shuffle(a)
                pop.append((evaluate(a),a))
            pop.sort();init_ns=time.monotonic_ns()-t0
            while time.monotonic_ns()-t0<deadline:
                children=pop[:2]
                for k in range(6):
                    if time.monotonic_ns()-t0>=deadline:break
                    a,b=rng.sample(pop[:4],2)
                    i,j=sorted(rng.sample(indices,2));keep=a[1][i:j+1];s=set(keep)
                    others=[x for x in b[1][j+1:]+b[1][:j+1] if x not in s]
                    cut=n-j-1;order=others[cut:]+keep+others[:cut]
                    if rng.random()<.2:order=mutate(order)
                    children.append((evaluate(order),order))
                pop=sorted(children);steps+=int(len(pop)==8 and time.monotonic_ns()-t0<=deadline)
        else:
            temp=50.;init_ns=time.monotonic_ns()-t0
            while time.monotonic_ns()-t0<deadline:
                order=mutate(current);v=evaluate(order)
                if v<=value or rng.random()<math.exp((value-v)/temp):
                    value,current=v,order
                temp=max(.001,temp*.995);steps+=int(time.monotonic_ns()-t0<=deadline)
    finally:lib.release_engine(engine)
    return dict(entries=entries,stats=dict(evaluations=calls,seed=int(seed),generations_or_moves=steps,first_ns=first,init_ns=init_ns,objective=scores,elapsed_ns=time.monotonic_ns()-t0))
