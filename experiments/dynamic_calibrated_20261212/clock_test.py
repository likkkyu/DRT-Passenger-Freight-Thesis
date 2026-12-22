from simulate import *
from dynamic_travel import minutes
from dynamic_suffix import SuffixPlan,VehicleState
from types import SimpleNamespace
from threshold_model import trip_spec
sys.path.insert(0,str(EXP/'ch6_joint_20261211'))
from reserve_filter import stress
from math import nan
def trial():
    e=SimpleNamespace(n=1,c={'OPERATION_START':10,'OPERATION_END':16,'SERVICE_TIME':.05,'MAX_TRIP_TIME':3,'VEHICLE_SPEED':25,'PASSENGER_MAX_RIDE_TIME_MINUTES':70,'PASSENGER_MAX_EXCESS_RIDE_TIME_MINUTES':30,'HARD_CARGO_PICKUP_TIMEWINDOW':True},
            distance=[[0,1,1],[1,0,1],[1,1,0]],s=dict(time_windows=[[10,16],[10,16]],node_type=[1,1],demand_passenger=[.1,-.1],demand_cargo=[0,0]))
    a=[[0,4,7],[9,0,31],[11,2,0]]
    b=[[0,1,1],[1,0,2],[1,1,0]]
    st=VehicleState(0,0,0,0)
    for bad in ([[1]],[[0,1,1],[1,0,2],[1,1,nan]],[[0,1,1],[1,0,-1],[1,1,0]]):
        try:TravelMinutes.build(1,bad,direct=b)
        except ValueError:continue
        raise AssertionError('invalid matrix accepted')
    v=TravelMinutes.build(1,a,direct=b).bind(e)
    assert minutes(v,1,2)==31 and minutes(v,2,1)==2 and minutes(v,1,2,direct=True)==2
    assert minutes(e,1,2)==2.4
    cert=replay_suffix(v,st,SuffixPlan(None,None,(1,2)),1)
    assert cert.arrivals==(4,38) and cert.returned==52
    spec=trip_spec(v,(1,2))
    sim=SimpleNamespace(engine=v,sample=v.s,_current_state=lambda x,t:st,service_promises={})
    assert stress(sim,0,None,cert,0.)=='ok' and stress(sim,0,None,cert,.1)=='ride'
    event=DynamicSimulator(v,{1:0},[[1,2]],'locked',minimum_orders=1)
    log=event.run()
    assert [z['time'] for z in log if z['event']=='return']==[52]
    assert audit_dynamic_log(v,{1:0},log,1,minimum_orders=1)['passed']
    try:audit_dynamic_log(e,{1:0},log,1,minimum_orders=1)
    except ValueError:pass
    else:raise AssertionError('wrong clock not detected')
    a[1][2]=33
    try:replay_suffix(TravelMinutes.build(1,a,direct=b).bind(e),st,SuffixPlan(None,None,(1,2)),1)
    except InfeasibleSuffix as error:assert 'ride' in str(error)
    else:raise AssertionError('direct baseline moved')
    print('matrix validation, directed OD, forecast vs contract, pressure test, return and audit OK',spec)
if __name__=='__main__':trial()
