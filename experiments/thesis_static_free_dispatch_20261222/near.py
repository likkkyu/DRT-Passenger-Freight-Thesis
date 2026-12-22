from flex_probe import *
def run(out):
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/'long'
        src=build(exe,'free')
        for s,b,g,p,t in sorted(dataset(),key=lambda row:-row[0].i):
            if s.i not in (26,12):continue
            seen=set()
            for w in g:
                manifest=needed(w)
                if manifest in seen:continue
                seen.add(manifest)
                for k in (2,3):
                    a=explore(exe,s,{**b,'limits':t},w,k,4000,26122390,True)
                    write(out/f"{s.i}_{len(seen)}_{k}.json",dict(**a,src=src))
                    print(s.i,len(seen),len(manifest),k,a['km'],flush=True)
if __name__=='__main__':run(fresh(sys.argv[1]))
