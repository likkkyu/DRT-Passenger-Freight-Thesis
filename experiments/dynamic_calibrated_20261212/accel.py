import ctypes as ct
from pathlib import Path
from dynamic_suffix import SuffixPlan,replay_suffix
D=ct.c_double;I=ct.c_int
lib=ct.CDLL(str(Path(__file__).with_name('search.dylib')))
ptr=ct.POINTER
lib.search.argtypes=[ptr(D)]*5+[ptr(I),I,I,I,ptr(I),ptr(I)]
lib.search.restype=I
def prepare(engine):
    # Flatten only the matrices exposed by the dynamic interface.
    t=engine.dynamic_times
    d=(D*10201)(*(x for r in engine.distance for x in r))
    m=(D*10201)(*(x for r in t.forecast for x in r))
    s=engine.s;c=engine.c
    assert engine.n==50 and c['HARD_CARGO_PICKUP_TIMEWINDOW']
    assert abs(c['SERVICE_TIME']*60-3)<1e-12 and c['MAX_TRIP_TIME']==3
    assert c['OPERATION_START']==10 and c['OPERATION_END']==16
    assert c['PASSENGER_MAX_RIDE_TIME_MINUTES']==70 and c['PASSENGER_MAX_EXCESS_RIDE_TIME_MINUTES']==30
    a=(D*505)()
    for i in range(1,101):
        lo,hi=s['time_windows'][i-1]
        a[5*i:5*i+5]=[(lo-10)*60,(hi-10)*60,s['demand_passenger'][i-1],s['demand_cargo'][i-1],
                      min(70.,t.direct[i][i+50]+30.) if i<=50 else 0.]
    return d,m,a
def accelerate(sim):
    e=sim.engine
    if not hasattr(e,'_flat_times'):e._flat_times=prepare(e)
    data=e._flat_times
    output=(I*(sim.limit*102))()
    def active(state,plan,order):
        key=(state,plan,order)
        z=sim.memo.get(key)
        if z is not None and sim.used+z[0]<sim.limit:
            sim.used+=z[0]
            return z[1]
        st=(D*6)(state.ready_time,state.trip_departure,state.passenger_load,state.cargo_load,state.node,len(state.onboard))
        live=(D*51)()
        for item in state.onboard:live[item.order]=item.pickup_finish
        k=len(plan.flexible);r=(I*k)(*plan.flexible)
        assert plan.next_node is None and order not in state.required
        before=sim.used;left=I(sim.limit-before)
        n=lib.search(*data,st,live,r,k,order,3 if sim.policy=='resequence' else 2,ct.byref(left),output)
        sim.used=sim.limit-left.value
        result=[]
        for j in range(n):
            suffix=tuple(output[j*(k+2):(j+1)*(k+2)])
            cert=replay_suffix(e,state,SuffixPlan(None,None,suffix),4)
            result.append((cert.returned,cert.flexible_distance,suffix,cert))
        if left.value:sim.memo[key]=(sim.used-before,result)
        return result
    return active
