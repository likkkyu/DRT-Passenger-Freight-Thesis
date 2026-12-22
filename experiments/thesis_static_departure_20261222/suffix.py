"""Exact finite tree when exhausted. Unknown on budget. Time in minutes."""
from math import dist
EPS=6e-11
class Budget(Exception):pass
class Search:
    def __init__(self,s,available):
        self.s=s;self.n=n=len(s['loc'])//2
        self.pool=set(available)
        self.pax={i for i in available if s['node_type'][i-1]}
        self.xy=[s['depot']]+s['loc']
        self.tw=[(600,960)]+[(60*a,60*b) for a,b in s['time_windows']]
        self.load={i:(round(15*s['demand_passenger'][i-1]),round(20*s['demand_cargo'][i-1]))for i in available}
        nodes=[0]+list(available)+[i+n for i in available]
        self.d={u:{v:dist(self.xy[u],self.xy[v])*24 for v in nodes} for u in nodes}
    def query(self,prefix,required=(),limit=200000):
        n=self.n;d=self.d;w=self.tw;px=self.pax
        assert set(required)<=self.pool
        self.count=0
        def dfs(route,t,end,pending,active,h,f,must):
            if self.count>=limit:raise Budget
            self.count+=1
            a=route[-1] if route else 0
            if t+d[a][0]>end+EPS:return
            taken=(len(route)+len(active))//2
            forced=prefix[len(route)] if len(route)<len(prefix) else None
            if forced is None and taken>=4 and not active and not must:return route
            # Triangle inequality bounds earliest possible pickup and earliest drop.
            for j,latest in active.items():
                drop=j+n
                eta=max(t+d[a][drop],w[drop][0])
                if eta>latest+EPS or eta+3+d[drop][0]>end+EPS:return
            viable={j for j in pending if t+d[a][j]<=w[j][1]+EPS}
            if not must<=viable or taken+len(viable)<4:return
            if forced is not None:
                opts=[forced]
            else:
                opts=[j+n for j in sorted(active,key=lambda j:(active[j],j))]
                if h<15 or f<20:
                    opts+=sorted(viable,key=lambda j:(j not in must,j not in px,w[j][1],j))
            for v in opts:
                first=max(600,w[v][0]-d[0][v]) if not route else t
                close=min(960,first+180) if not route else end
                start=max(w[v][0],first+d[a][v])
                if start+3+d[v][0]>close+EPS:continue
                if v<=n:
                    if v not in viable or len(active)>=6 or start>w[v][1]+EPS:continue
                    dh,df=self.load[v]
                    if h+dh>15 or f+df>20:continue
                    last=min(w[v+n][1],start+3+min(70,30+d[v][v+n])) if v in px else 960
                    r=dfs(route+[v],start+3,close,viable-{v},{**active,v:last},h+dh,f+df,must-{v})
                else:
                    j=v-n
                    if j not in active or start>active[j]+EPS:continue
                    dh,df=self.load[j]
                    carry=active.copy();del carry[j]
                    r=dfs(route+[v],start+3,close,viable,carry,h-dh,f-df,must)
                if r is not None:return r
        try:
            r=dfs([],600,960,self.pool,{},0,0,set(required))
        except Budget:return 'unknown',None,self.count
        return ('yes' if r else 'no'),r,self.count
