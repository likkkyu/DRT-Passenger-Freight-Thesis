"""Tighter arc-based MILP for the frozen Euclidean selective SARP.

Integer route semantics and scoring are identical to SelectiveSCIP. Additional
constraints are necessary conditions of physical depot-to-depot routes.
"""
from __future__ import annotations

import math
import time
from pyscipopt import Model, quicksum
from scip_selective import SelectiveSCIP, arc_matrices, lists, scalar_cost


class StrengthenedSCIP(SelectiveSCIP):
    use_visit_flow = True
    use_route_assignment = True

    def build(self, sample):
        start = time.monotonic()
        s = self.s = lists(sample)
        n = self.n = len(s['loc']) // 2
        c, p = self.c, self.profile
        V = range(1, 2*n+1)
        K = self.K = self.vehicles or math.ceil(n/6)
        lo = {i: float(s['time_windows'][i-1][0]) for i in V}
        hi = {i: float(s['time_windows'][i-1][1]) for i in V}
        st, en, srv = (float(c[k]) for k in ('OPERATION_START', 'OPERATION_END', 'SERVICE_TIME'))
        duration = c['MAX_TRIP_TIME']
        d, tr, self.distance_semantics = arc_matrices(s, c)
        if self.distance_semantics != 'euclidean_coordinates':
            raise ValueError('This formulation uses the Euclidean triangle inequality')
        assert self.min_completed_per_dispatch is not None

        # Direct travel provides necessary bounds, even with intermediate stops.
        dummy = {i: max(st, lo[i]) for i in V}
        earliest = {i: max(lo[i], st+tr[0,i]) for i in V}
        latest = {i: en-srv-tr[i,0] for i in V}
        for i in range(1,n+1):
            j = i+n
            if s['node_type'][i-1] == 1 or c['HARD_CARGO_PICKUP_TIMEWINDOW']:
                latest[i] = min(latest[i],hi[i])
            if s['node_type'][i-1] == 1:
                ride = min(c['PASSENGER_MAX_RIDE_TIME_MINUTES']/60,
                           tr[i,j]+c['PASSENGER_MAX_EXCESS_RIDE_TIME_MINUTES']/60)
                latest[j] = min(latest[j],latest[i]+srv+ride)
            earliest[j] = max(earliest[j],earliest[i]+srv+tr[i,j])
            latest[i] = min(latest[i],latest[j]-srv-tr[i,j])
        # Inactive nodes retain the original all-reject dummy time. Active nodes
        # obey the tighter bounds. Infeasible windows force rejection.
        upper = {i: min(en-srv,max(dummy[i],latest[i])) for i in V}
        assert all(dummy[i] <= upper[i]+1e-9 for i in V)

        arcs = []
        for i,j in d:
            if i==0 and j>n or j==0 and i<=n or i>n and j==i-n:
                continue
            if i and j and earliest[i]+srv+tr[i,j]>latest[j]+1e-9:
                continue
            arcs.append((i,j))
        m = self.model = Model('Selective_SARP_cost4_strengthened')
        m.setRealParam('limits/time', float(self.time_limit))
        m.setRealParam('limits/gap', float(self.gap))
        m.setIntParam('parallel/maxnthreads', self.threads)
        m.setIntParam('randomization/randomseedshift', self.seed)
        m.setRealParam('numerics/feastol', self.feasibility_tolerance)
        if not self.verbose:
            m.hideOutput()
        x = self.x = {edge: m.addVar(f'x_{edge[0]}_{edge[1]}',vtype='B') for edge in arcs}
        z = self.z = {i:m.addVar(f'accept_{i}',vtype='B') for i in range(1,n+1)}
        incoming = {i: [] for i in range(2*n+1)}
        outgoing = {i: [] for i in range(2*n+1)}
        for i,j in arcs:
            incoming[j].append((i,j))
            outgoing[i].append((i,j))
        def choose(i):
            return z[(i-1)%n+1]

        a = {i:m.addVar(f'arrival_{i}',lb=st,ub=upper[i]) for i in V}
        t = {i:m.addVar(f'service_{i}',lb=dummy[i],ub=upper[i]) for i in V}
        w = {i:m.addVar(f'wait_{i}',vtype='B') for i in V}
        label = {i:m.addVar(f'route_label_{i}',lb=0,ub=n) for i in V}
        ds = {i:m.addVar(f'dispatch_time_{i}',lb=st,ub=en) for i in V}
        caps = (1.,1.,6.)
        dem = [{i:float(s[key][i-1]) for i in V} for key in ('demand_passenger','demand_cargo')]
        dem.append({i:1. if i<=n else -1. for i in V})
        load_ub = [{i:cap+min(0,dem[r][i]) for i in V} for r,cap in enumerate(caps)]
        loads = [{i:m.addVar(f'load_{r}_{i}',lb=0,ub=load_ub[r][i]) for i in V}
                 for r in range(3)]

        def conditional_equal(lhs, rhs, low, high, active):
            # low/high are bounds for lhs-rhs over inactive-variable domains.
            m.addCons(lhs-rhs <= max(0.,high)*(1-active))
            m.addCons(lhs-rhs >= -max(0.,-low)*(1-active))

        for i in V:
            accept = choose(i)
            m.addCons(quicksum(x[e] for e in incoming[i])==accept)
            m.addCons(quicksum(x[e] for e in outgoing[i])==accept)
            m.addCons(t[i]>=a[i])
            m.addCons(t[i]<=a[i]+max(0.,lo[i]-st)*w[i])
            m.addCons(t[i]<=lo[i]+max(0.,upper[i]-lo[i])*(1-w[i]))
            m.addCons(a[i]>=st+tr[0,i]*accept)
            m.addCons(t[i]>=dummy[i]+max(0.,earliest[i]-dummy[i])*accept)
            m.addCons(t[i]<=latest[i]+max(0.,upper[i]-latest[i])*(1-accept))
            # A visit must leave time for the remaining trip and return.
            m.addCons(t[i]>=ds[i]+tr[0,i]*accept)
            remaining = max(0.,upper[i]+srv+tr[i,0]-st-duration)
            m.addCons(t[i]+srv+tr[i,0]-ds[i]<=duration+remaining*(1-accept))
            for r in range(3):
                m.addCons(loads[r][i]>=max(0.,dem[r][i])*accept)
                m.addCons(loads[r][i]<=load_ub[r][i]*accept)

        starts = {i:x[0,i] for i in range(1,n+1)}
        trips = quicksum(starts.values())
        m.addCons(trips<=K)
        m.addCons(trips==quicksum(x[e] for e in incoming[0]))
        for i in range(1,n+1):
            j=i+n
            m.addCons(label[i]==label[j])
            minimum = srv+tr[i,j]
            m.addCons(t[j]-t[i]>=minimum-max(0.,minimum-dummy[j]+upper[i])*(1-z[i]))
            if s['node_type'][i-1]==1:
                ride=min(c['PASSENGER_MAX_RIDE_TIME_MINUTES']/60,
                         tr[i,j]+c['PASSENGER_MAX_EXCESS_RIDE_TIME_MINUTES']/60)
                m.addCons(t[j]-t[i]-srv<=ride+
                          max(0.,upper[j]-dummy[i]-srv-ride)*(1-z[i]))

        # Exact route labels, replacing two relaxed Big-M links per assignment.
        max_visits = min(2*n, math.floor(duration/srv+1e-8))
        max_orders = max_visits//2
        q = {}
        completed_count = {}
        if self.use_route_assignment:
            q = {(i,r):m.addVar(f'order_{i}_route_{r}',vtype='B')
                 for i in range(1,n+1) for r in range(1,n+1)}
            for i in range(1,n+1):
                m.addCons(quicksum(q[i,r] for r in starts)==z[i])
                m.addCons(label[i]==quicksum(r*q[i,r] for r in starts))
                m.addCons(q[i,i]==starts[i])
                for r in starts:
                    m.addCons(q[i,r]<=starts[r])
            for r in starts:
                assigned=quicksum(q[i,r] for i in range(1,n+1))
                m.addCons(assigned>=self.min_completed_per_dispatch*starts[r])
                m.addCons(assigned<=max_orders*starts[r])
        else:
            # An integral route's label is fixed by the first pickup and
            # propagated on its arcs. Instead of binary order/route assignments,
            # accumulate deliveries and enforce the original minimum at return.
            completed_count={i:m.addVar(f'completed_{i}',lb=0,ub=max_orders) for i in V}
            for i in V:
                m.addCons(label[i]>=choose(i))
                m.addCons(label[i]<=n*choose(i))
                m.addCons(completed_count[i]<=max_orders*choose(i))
            for (i,j),active in x.items():
                if i==0:
                    m.addCons(completed_count[j]<=max_orders*(1-active))
                elif j==0:
                    m.addCons(completed_count[i]>=self.min_completed_per_dispatch*active)
                else:
                    delta=int(j>n)
                    conditional_equal(completed_count[j]-completed_count[i],delta,
                                      -max_orders-delta,max_orders-delta,active)

        # Single-commodity remaining-visit flow enforces depot connectivity.
        # Its exact integral-route value is the number of visits left on the trip.
        visit_flow = {}
        if self.use_visit_flow:
            visit_flow = {e:m.addVar(f'visit_flow_{e[0]}_{e[1]}',lb=0,ub=max_visits)
                          for e in arcs if e[1]!=0}
            for e,f in visit_flow.items():
                m.addCons(f>=x[e])
                m.addCons(f<=max_visits*x[e])
            for i in V:
                m.addCons(quicksum(visit_flow[e] for e in incoming[i])
                          -quicksum(visit_flow[e] for e in outgoing[i] if e in visit_flow)==choose(i))
        m.addCons(quicksum(tr[e]*x[e] for e in arcs)+2*srv*quicksum(z.values())
                  <= duration*trips)

        energy_terms = []
        arc_loads = {}
        for (i,j),active in x.items():
            if i==0:
                first=max(st+tr[i,j],lo[j])
                depart=max(st,lo[j]-tr[i,j])
                conditional_equal(a[j],first,st-first,upper[j]-first,active)
                conditional_equal(ds[j],depart,st-depart,en-depart,active)
                conditional_equal(label[j],j,-j,n-j,active)
                for r in range(3):
                    conditional_equal(loads[r][j],dem[r][j],-dem[r][j],
                                      load_ub[r][j]-dem[r][j],active)
            elif j==0:
                # Return and duration are already bounded at every active visit.
                for r in range(3):
                    m.addCons(loads[r][i]<=load_ub[r][i]*(1-active))
            else:
                delta=srv+tr[i,j]
                conditional_equal(a[j]-t[i],delta,st-upper[i]-delta,
                                  upper[j]-dummy[i]-delta,active)
                conditional_equal(ds[j]-ds[i],0,st-en,en-st,active)
                conditional_equal(label[j]-label[i],0,-n,n,active)
                for r in range(3):
                    conditional_equal(loads[r][j]-loads[r][i],dem[r][j],
                                      -load_ub[r][i]-dem[r][j],
                                      load_ub[r][j]-dem[r][j],active)
            load_terms=[]
            if i:
                for r,weight in ((0,c['PASSENGER_CAPACITY']*c['PASSENGER_WEIGHT_KG']),
                                 (1,c['CARGO_CAPACITY']*c['CARGO_UNIT_WEIGHT_KG'])):
                    cap=load_ub[r][i]
                    g=m.addVar(f'arc_load_{r}_{i}_{j}',lb=0,ub=cap)
                    arc_loads[r,i,j]=g
                    m.addCons(g<=cap*active)
                    m.addCons(g<=loads[r][i])
                    m.addCons(g>=loads[r][i]-cap*(1-active))
                    if dem[r][i]>0:
                        m.addCons(g>=dem[r][i]*active)
                    load_terms.append(weight*g)
            energy_terms.append(d[i,j]*c['ENERGY_BASE']*c['ELECTRICITY_PRICE']*
                 (active+quicksum(load_terms)/c['ENERGY_WEIGHT_REF']))

        late={}
        for i in range(n+1,2*n+1):
            max_late=max(0.,60*(upper[i]-hi[i]))
            late[i]=m.addVar(f'late_minutes_{i}',lb=0,ub=max_late)
            m.addCons(late[i]>=60*(a[i]-hi[i])-max_late*(1-choose(i)))
            m.addCons(late[i]<=max_late*choose(i))
        pd=quicksum(l for i,l in late.items() if s['node_type'][i-1]==1)*c['PASSENGER_DELAY_COST']
        cd=quicksum(l for i,l in late.items() if s['node_type'][i-1]==0)
        cc=m.addVar('cargo_instance_piecewise_cost',lb=0)
        b1,b2=c['CARGO_DELAY_TIER1_MIN'],c['CARGO_DELAY_TIER2_MIN']
        r1,r2,r3=c['CARGO_DELAY_COST'],c['CARGO_DELAY_COST_30_60'],c['CARGO_DELAY_COST_60_PLUS']
        assert 0<=r1<=r2<=r3
        m.addCons(cc>=r1*cd)
        m.addCons(cc>=r2*cd+(r1-r2)*b1)
        m.addCons(cc>=r3*cd+(r1-r2)*b1+(r2-r3)*b2)
        objective=(c['ALPHA_ENERGY']*quicksum(energy_terms)/p['energy_cost_raw']
            +c['ALPHA_DELAY']*(pd/p['passenger_delivery_delay_cost_raw']+cc/p['cargo_delay_cost_raw'])
            +c['ALPHA_VEHICLE']*trips*c['VEHICLE_COST']/max(1.,p['vehicle_cost_norm'])
            +c['ALPHA_REJECT']*(n-quicksum(z.values())))
        m.setObjective(objective,'minimize')
        self.variables=dict(a=a,t=t,w=w,label=label,ds=ds,loads=loads,late=late,
                            cc=cc,arc_loads=arc_loads,route_assignment=q,visit_flow=visit_flow,
                            completed_count=completed_count)
        self.original_variables=m.getNVars()
        self.original_constraints=m.getNConss()
        self.build_seconds=time.monotonic()-start
        return m

    def add_route_start(self,actions):
        """Complete primal start; checked by SCIP, independently audited by caller."""
        m=self.model;s=self.s;n=self.n;c=self.c;v=self.variables;sol=m.createSol()
        active_edges=set();values={};accepted=set();cur=0;route_label=0;lp=lc=opened=0.;t=c['OPERATION_START'];depart=t
        d,tr,_=arc_matrices(s,c);order_route={}
        for node in actions:
            if node==2*n+1:continue
            if cur==0 and node==0:continue
            active_edges.add((cur,node))
            travel=tr[cur,node]
            if node==0:cur=0;t=c['OPERATION_START'];lp=lc=opened=0.;continue
            lo=s['time_windows'][node-1][0]
            if cur==0:
                depart=max(c['OPERATION_START'],lo-travel);t=depart;route_label=node
            arrival=t+travel;service=max(arrival,lo);t=service+c['SERVICE_TIME']
            lp+=s['demand_passenger'][node-1];lc+=s['demand_cargo'][node-1];opened+=1 if node<=n else -1
            accepted.add((node-1)%n+1);order_route[(node-1)%n+1]=route_label
            values[node]=dict(a=arrival,t=service,w=int(arrival<lo),label=route_label,ds=depart,loads=(lp,lc,opened))
            cur=node
        if not active_edges.issubset(self.x):raise ValueError('Warm start uses a pruned arc')
        for edge,var in self.x.items():m.setSolVal(sol,var,int(edge in active_edges))
        for i,var in self.z.items():m.setSolVal(sol,var,int(i in accepted))
        for i in range(1,2*n+1):
            value=values.get(i,dict(a=max(c['OPERATION_START'],s['time_windows'][i-1][0]),t=max(c['OPERATION_START'],s['time_windows'][i-1][0]),w=0,label=0,ds=c['OPERATION_START'],loads=(0.,0.,0.)))
            for key in ('a','t','w','label','ds'):m.setSolVal(sol,v[key][i],value[key])
            for r in range(3):m.setSolVal(sol,v['loads'][r][i],value['loads'][r])
            if i>n:m.setSolVal(sol,v['late'][i],max(0.,value['a']-s['time_windows'][i-1][1])*60 if i in values else 0.)
        for (r,i,j),var in v['arc_loads'].items():m.setSolVal(sol,var,values[i]['loads'][r] if (i,j) in active_edges else 0.)
        for (i,r),var in v['route_assignment'].items():m.setSolVal(sol,var,int(order_route.get(i)==r))
        remaining = {}
        route = []
        for node in actions:
            if node==2*n+1:
                continue
            if node==0:
                previous=0
                for pos,visit in enumerate(route):
                    remaining[previous,visit]=len(route)-pos
                    previous=visit
                route=[]
            else:
                route.append(node)
        assert not route
        for edge,var in v['visit_flow'].items():
            m.setSolVal(sol,var,remaining.get(edge,0))
        finished=0
        delivery_counts={}
        for node in actions:
            if node==0:
                finished=0
            elif node!=2*n+1:
                finished+=int(node>n)
                delivery_counts[node]=finished
        for node,var in v['completed_count'].items():
            m.setSolVal(sol,var,delivery_counts.get(node,0))
        m.setSolVal(sol,v['cc'],scalar_cost(s,actions,c,self.profile)['cargo_delay_cost'])
        if not m.checkSol(sol,printreason=False,completely=True):
            # Re-run only the failed check with reasons enabled.  This does not
            # alter the model or accept an invalid warm start, but makes a
            # large-instance mapping failure diagnosable and reproducible.
            m.checkSol(sol,printreason=True,completely=True)
            raise ValueError('SCIP rejected complete route start')
        return m.addSol(sol,free=True)


class TightenedSCIP(StrengthenedSCIP):
    """Keep tightened bounds and route equations, omit the optional visit flow.

    Integral disconnected cycles remain excluded by positive service/travel
    time propagated along every active arc. This ablates only a valid relaxation
    strengthening, not a business constraint.
    """
    use_visit_flow = False


class CompactSCIP(TightenedSCIP):
    """Use a per-node delivery count instead of binary route assignment."""
    use_route_assignment = False

