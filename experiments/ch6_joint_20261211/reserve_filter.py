"""Extra test of nominally feasible active-trip candidates only."""
from dynamic_travel import minutes as travel_minutes
def stress(sim,now,vehicle,cert,alpha):
    st=sim._current_state(vehicle,now)
    onboard={z.order:z.pickup_finish for z in st.onboard}
    e=sim.engine
    c=e.c
    t,u=st.ready_time,st.node
    n=e.n
    for v in cert.nodes:
        lo,hi=sim.sample['time_windows'][v-1]
        t=max((lo-c['OPERATION_START'])*60,t+(1+alpha)*travel_minutes(e,u,v))
        if v<=n:
            if t>(hi-c['OPERATION_START'])*60+.006:return 'window'
            if sim.sample['node_type'][v-1]==1 and v in sim.service_promises and t>sim.service_promises[v]['pickup_start']+5.006:return 'promise'
            onboard[v]=t+c['SERVICE_TIME']*60
        else:
            p=v-n
            start=onboard.pop(p)
            if sim.sample['node_type'][p-1]==1 and t-start>min(c['PASSENGER_MAX_RIDE_TIME_MINUTES'],travel_minutes(e,p,v,direct=True)+c['PASSENGER_MAX_EXCESS_RIDE_TIME_MINUTES'])+.006:return 'ride'
        t+=c['SERVICE_TIME']*60
        u=v
    assert not onboard
    t+=(1+alpha)*travel_minutes(e,u,0)
    if t>st.trip_departure+c['MAX_TRIP_TIME']*60+.006:return 'duration'
    if t>(c['OPERATION_END']-c['OPERATION_START'])*60+.006:return 'close'
    return 'ok'
