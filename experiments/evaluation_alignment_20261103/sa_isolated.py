"""Isolated SA variants. Base search and scoring are inherited unchanged."""
from pathlib import Path
import sys,json
SNAP=Path(__file__).resolve().parent/'snapshot'
sys.path.insert(0,str(SNAP));sys.path.insert(0,str(SNAP/'experiments/reject_ablation_20261029'))
import sa_mcvrppdtw as source
from route_audit import audit
from problem_mcvrptw_v2 import Config

class TracedSA(source.SimulatedAnnealingSolver):
    def __init__(self,*args,trace_path=None,**kwargs):
        super().__init__(*args,**kwargs);self.trace_path=trace_path;self.evaluations=0
    def evaluate_cost(self,sample,order_routes):
        captured={};original=source.evaluate_order_routes
        def capture(*a,**kw):
            result=original(*a,**kw);captured['pi']=result[2][0].tolist();return result
        source.evaluate_order_routes=capture
        try:score,info,repaired=super().evaluate_cost(sample,order_routes)
        finally:source.evaluate_order_routes=original
        n=int(sample['n_orders']);kw=self.state_kwargs
        cfg=dict(start=Config.OPERATION_START,end=Config.OPERATION_END,area=Config.AREA_SIZE,speed=Config.VEHICLE_SPEED,trip=Config.MAX_TRIP_TIME,service=Config.SERVICE_TIME,min_dispatch=kw['min_orders_per_dispatch'],hard_cargo=Config.HARD_CARGO_PICKUP_TIMEWINDOW,ride=Config.PASSENGER_MAX_RIDE_TIME_MINUTES/60,excess=Config.PASSENGER_MAX_EXCESS_RIDE_TIME_MINUTES/60,max_open=kw['max_concurrent_open_orders'],vehicles=self.num_vehicles or Config.get_default_num_vehicles(n))
        result=audit(sample,captured['pi'],cfg)
        result['hard_valid']=not any(x['kind']!='min_dispatch' for x in result['violations'])
        info.update(action_trace=captured['pi'],independent_audit=result)
        self.evaluations+=1
        if self.trace_path:
            with Path(self.trace_path).open('a') as f:f.write(json.dumps({'evaluation':self.evaluations,'proposed_order_routes':order_routes,'search_score':score,'objective_cost':info['objective_cost'],'action_trace':captured['pi'],'independent_audit':result})+'\n')
        return score,info,repaired

class FixedTwoOptSA(TracedSA):
    def two_opt(self,order_routes):
        # Preserve every route/order; select reversal only from eligible routes.
        routes=source.clone_routes(order_routes)
        eligible=[i for i,route in enumerate(routes) if len(route)>=2]
        if not eligible:return routes
        route=routes[eligible[self.rng.randrange(len(eligible))]]
        left,right=sorted(self.rng.sample(range(len(route)),2))
        route[left:right+1]=list(reversed(route[left:right+1]))
        return routes
