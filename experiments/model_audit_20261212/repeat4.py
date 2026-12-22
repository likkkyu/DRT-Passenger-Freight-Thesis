from audit_static import *
import multiprocessing as mp
file=exp/'ch4_factorial_20261211/run_factorial.py'
ctx={'__file__':str(file)}
prog=file.read_text().split('\nrows=[]')[0].replace('20261211+scene','20261211+scene+1000*repetition')
exec(compile(prog,str(file),'exec'),ctx)
X=read(file.with_name('runs.json'))
def job(arg):
 rep,k=arg;x=X[k];ctx['repetition']=rep;i=x['scene'];s=ctx['pool'][i]
 result=ctx['run'](i,s,list(map(tuple,x['ref'])),x['cargo'],x['add'],x['reorder'])
 if not rep:assert list(map(list,result['routes']))==x['routes']
 y,z,g,*_=replay(arrays(s),result['routes'])
 assert len(g)==result['old'][0]+result['new'][0]
 return dict(rep=rep,scene=i,add=x['add'],reorder=x['reorder'],old=result['old'][0],new=result['new'][0],n=len(g),km=y['distance'],pwait=np.mean(result['delta'],axis=0)[0],routes=json.dumps(result['routes']))
if __name__=='__main__':
 with mp.Pool(3) as workers:
  d=pd.DataFrame(workers.map(job,[(rep,k) for rep in range(10) for k in range(128)]))
  d.to_csv('factorial10.csv',index=False)
  print(d.groupby(['rep','add','reorder']).n.sum().unstack([1,2]))
