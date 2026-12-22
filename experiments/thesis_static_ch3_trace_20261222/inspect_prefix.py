from recompute import *
import state_mcvrptw_v2 as st
def check_prefix(x,path,tol=.006):
    s=MCVRPPDTW.make_state(src.select_batch([x],[0]),**STATE_KWARGS)
    tw=x['time_windows'].double().numpy()*60-600;tm=x['road_travel_time_matrix_hours'].double().numpy()*60
    pax=x['node_type'].tolist()
    rec=[];live={};d=0;u=0;beg=0;track=[]
    def step(u,d,live,k):
        arr=d+tm[u,k];b=max(arr,tw[k-1,0])
        err=b-tw[k-1,1] if k<=50 else b-live[k-50]-3-min(70,tm[k-50,k]+30) if pax[k-1] else -1000.
        return b,arr,err
    for j,k in enumerate([*path,None]):
        legal=s.get_mask()
        avail=[a for a in range(102) if not legal[0,0,a]]
        options=[]
        for seq in itertools.permutations([v+50 for v in live]):
            t=d;pos=u;viol=list(track)
            for node in seq:
                b,arr,e=step(pos,t,live,node);viol.append((node,e));pos=node;t=b+3
            end=t+tm[pos,0]
            viol.extend([('trip',end-beg-180),('close',end-360)])
            peak=max(viol,key=lambda z:z[1])
            options.append(dict(seq=seq,excess=peak[1],cause=peak[0]))
        best=min(options,key=lambda q:q['excess'])
        rec.append(dict(j=j,u=u,chosen=k,clock=d,model=float(s.current_time.item())*60-600,start=beg,
            legal=avail,live=list(live),count=len(options),possible=int(sum(q['excess']<=tol+1e-7 for q in options)),
            first=sorted(set(q['seq'][0]for q in options if q['excess']<=tol+1e-7 and q['seq'])),best=best))
        if k is None or k not in avail:break
        if k==0:live={};d=0;u=0;beg=0;track=[]
        elif k<=100:
            if not u:beg=d=max(0.,tw[k-1,0]-tm[0,k])
            b,arr,e=step(u,d,live,k)
            if k<=50:live[k]=b
            else:live.pop(k-50)
            track.append((k,e));d=b+3;u=k
        s=s.update(torch.tensor([k]),current_mask=legal)
    return rec
if __name__=='__main__':
    samples=data();src.verify_files()
    failures=[r for r in map(json.loads,(HERE/'policies_b/raw.jsonl').read_text().splitlines())if 'error' in r]
    out=start()
    for r in failures:
        a=check_prefix(samples[r['i']],r['act'])
        write(out/f"case_{r['i']}_{r['seed']}_{r['role']}.json",a)
        for v in a[-7:]:print(r['i'],v['j'],v['u'],v['chosen'],round(v['clock'],5),round(v['model'],5),v['live'],v['first'],[k for k in v['legal']if k>50],v['best'])
