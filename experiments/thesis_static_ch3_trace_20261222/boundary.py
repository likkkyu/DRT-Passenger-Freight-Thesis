from inspect_prefix import *
def advance(x,acts,double=False):
    s=MCVRPPDTW.make_state(src.select_batch([x],[0]),**STATE_KWARGS)
    if double:
        s=s._replace(**{k:v.double() for k,v in s._asdict().items() if torch.is_tensor(v) and v.is_floating_point()})
    records=[]
    for j,k in enumerate(acts+[None]):
        mask=s.get_mask()
        if j>=9:
            candidate=62
            # Use the state clock and matrix of this very prefix.
            arrive=s.current_time+s.travel_time_matrix_static[0,int(s.prev_a.item()),candidate]
            length=arrive+s.SERVICE_TIME+s.travel_time_matrix_static[0,candidate,0]-s.trip_start_time
            records.append(dict(j=j,k=k,dtype=str(s.current_time.dtype),current=s.current_time.item(),depart=s.trip_start_time.item(),
                seconds=(length.item()-3)*3600,allowed=[int(v) for v in torch.where(~mask[0,0].bool())[0]]))
        if k is None or mask[0,0,k]:break
        s=s.update(torch.tensor([k]),current_mask=mask)
    return s,records
if __name__=='__main__':
    out=start();src.verify_files()
    r=next(z for z in map(json.loads,(HERE/'policies_b/raw.jsonl').read_text().splitlines()) if z.get('error') and z['i']==16)
    x=data()[16];seq=r['act'];assert seq==[46,34,36,12,96,8,26,86,58,76,84]
    res={}
    for mode in [False,True]:
        s,z=advance(x,seq,mode)
        res[str(mode)]=z;print(mode,z)
    s,z=advance(x,seq)
    print('dtype tests')
    for opt in ['cast','shift']:
        q=s._replace(current_time=s.current_time.double(),trip_start_time=s.trip_start_time.double())
        if opt=='shift':
            s2,_=advance(x,seq,True)
            q=q._replace(current_time=s2.current_time,trip_start_time=s2.trip_start_time)
        res[opt]=torch.where(~q.get_mask()[0,0].bool())[0].tolist();print(opt,res[opt])
    eng=src.RoadRouteEngine(x,physical,profile,vehicles=9)
    for path in [seq+[62],seq[:9]+[62,84,76]]:
        assert eng.cost([tuple(path)]) is not None
        print('eval',path[-3:],eng.route(path)['distance'])
    st.FEASIBILITY_TOLERANCE=0.
    for path in [seq+[62],seq[:9]+[62,84,76]]:
        s,z=advance(x,path,True)
        res['strict_'+str(path[9])]=z
        print('strict',z)
    write(out/'trace.json',res)
