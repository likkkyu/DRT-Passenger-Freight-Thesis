from flex_probe import *
def run(out,what):
    t0=time.monotonic()
    runs=readruns(['scan_a'])
    count=0
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/what
        src=build(exe,what)
        with (out/'trials.jsonl').open('x') as f:
            for s,b,plans,p,t in dataset():
                choices={}
                for r in plans:
                    o=needed(r)
                    if o and (o not in choices or (r['extra'],r['extra_km'])<(choices[o]['extra'],choices[o]['extra_km'])):choices[o]=r
                for tag,row in runs[s.i]:
                    r=choices[tuple(row['orders'])]
                    a=explore(exe,s,b,r,row['k'],450,26122291,what=='free')
                    if what=='first':
                        check([v['orders'] for v in a['details']]==row['routes'] and a['at']==row['found_at'] and a['calls']==row['calls'],'engine reproducibility')
                    print(json.dumps(a,separators=(',',':')),file=f)
                    count+=1
                f.flush()
                if s.i%8==7:print(s.i,count,time.monotonic()-t0,flush=True)
    check(count==590,'size')
    write(out/'run.json',dict(seconds=time.monotonic()-t0,source=src,old=sha(OLD/'SHA256SUMS'),jobs=count,
        clock=what,compiler=subprocess.check_output(['clang++','--version'],text=True).splitlines()[0]))
if __name__=='__main__':run(fresh(sys.argv[1]),sys.argv[2])
