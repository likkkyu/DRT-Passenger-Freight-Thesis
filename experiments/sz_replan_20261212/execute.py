from common import *
import pandas as pd
from multiprocessing import Pool
def process(job):
    scenario,plan=job
    i=plan['scene'];arm=plan['arm'];x=next(v for v in scenes if v['scene']==i)
    d,tt,old,a=setup(x)
    real={'old':old,'affine':tt,'wide':tt,'half':(tt+old)/2,'early':d*(aff['earlier'][1]+aff['earlier'][0]/np.clip(d,l,h))}[scenario].tolist()
    planned=(old if arm in ['frozen','old','oldbuf'] else tt).tolist()
    d=d.tolist();a=a.tolist();old=old.tolist()
    ref=plan['ref'];mix=plan['routes']
    arms={'P':[False]*len(ref),'M0':[True]*len(ref)}
    def trip(r,k,m,field=None,scale=1.):
        depart=max(0,a[r[0]][0]-m[0][r[0]])
        t=depart;u=0;pick={};board={};ride={};on={}
        km=0.;pu=cargo=freight=both=latecargo=0;load=goods=0
        for j,v in enumerate(r+[0]):
            dist=d[u][v];km+=dist
            dt=field.draw(real[u][v],t,u,v,k,k,j).actual if field else m[u][v]*scale
            arr=t+dt
            if not v:break
            u=v;start=max(a[v][0],arr);t=start+3
            load+=a[v][2];goods+=a[v][3]
            assert 0<=load<=15 and 0<=goods<=20
            if v<=50:
                assert v not in pick
                pick[v]=t
                assert len(pick)<=6
                on[v]=start<=a[v][1]+.006;pu+=not on[v]
                if a[v][2]:board[v]=start
                else:cargo+=1
            else:
                duration=start-pick.pop(v-50)
                if a[v][2]:ride[v-50]=duration
                else:
                    freight+=t<=360+.006
                    latecargo+=arr>a[v][1]+.006
                    both+=t<=360+.006 and on[v-50] and arr<=a[v][1]+.006
        assert not pick and not load and not goods
        slack=min(360-arr,180-(arr-depart))
        persons={v:(board[v],ride[v],not on[v],ride[v]>a[v][4]+.006) for v in board}
        flag=slack<-.006 or pu>0 or any(z[-1] for z in persons.values())
        return [1,cargo,freight,both,km,int(arr-depart>180+.006),int(arr>360+.006),latecargo,arr-depart],persons,slack,flag
    orig={v:z[0] for k,r in enumerate(x['ref']) for v,z in trip(r,k,old)[1].items()}
    target={v:z[0] for k,r in enumerate(ref) for v,z in trip(r,k,planned)[1].items()}
    assert orig.keys()==target.keys()
    nom=[];cust=[]
    for k,(r,t) in enumerate(zip(ref,mix)):
        for mode,seq in [('P',r),('M0',t)]:
            b,z,slack,viol=trip(seq,k,planned)
            assert not viol and len(seq)>=8 and max(w[0]-target[v] for v,w in z.items())<=5.006
            if scenario=='affine':
                nom.append([arm,i,k,mode,len(z),b[1],b[4],slack,b[8],max(0,a[seq[0]][0]-planned[0][seq[0]])])
                for v,w in z.items():cust.append([arm,i,k,mode,v,w[0],w[1],orig[v],target[v]])
        for val in (5,10):arms.setdefault('M'+str(val),[]).append(slack>=val-.006)
        for val in (5,10,20):
            b,z,u,viol=trip(t,k,planned,scale=1+val/100)
            arms.setdefault('T'+str(val),[]).append(u>=-.006)
            arms.setdefault('A'+str(val),[]).append(not viol)
    rows=[]
    for rep in range(30):
        field=LognormalTravelField(26121100+i,rep,aff['residual_cv'] if scenario=='wide' else .20,.50,30)
        batch=[]
        for k,(r,t) in enumerate(zip(ref,mix)):
            pair=[]
            for seq in (r,t):
                if seq==r and pair:pair.append(pair[0]);continue
                b,z,_,_=trip(seq,k,planned,field)
                a1=a2=a3=a4=a5=a6=0
                for v,(start,ride,late,long) in z.items():
                    a1+=late;a2+=long;a3+=late or long
                    a4+=start>target[v]+5.006;a5+=start>orig[v]+5.006
                    a6+=(start>target[v]+5.006 or long)
                pair.append([*b,len(z),a1,a2,a3,a4,a5,a6])
            batch.append(pair)
        mat=np.array(batch)
        for mode,sel in arms.items():
            y=mat[np.arange(len(sel)),np.array(sel,dtype=int)].sum(0)
            assert y[9]==len(orig)
            rows.append([scenario,arm,i,rep,mode,*y])
    return rows,nom,cust
if __name__=='__main__':
    plans=read(out/'plans.json')
    jobs=[(sc,plan) for sc in ['affine','early','half','wide','old'] for plan in plans if sc!='old' or plan['arm']=='frozen']
    with Pool(3) as proc: results=proc.map(process,jobs,chunksize=8)
    for pos,f,cols in [(0,'runs','scenario arm scene rep mode trips planned cargo both km overtime late_return late_cargo duration pax pickup ride either own5 original5 ownEither'),(1,'trips','arm scene trip mode pax planned km slack duration depart'),(2,'bookings','arm scene trip mode order start ride original target')]:
        df=pd.DataFrame([r for R in results for r in R[pos]],columns=cols.split())
        print(f,len(df))
        if f=='runs':
            for case,tag in [('old','orig'),('affine','affine'),('wide','wide'),('early','early'),('half','half')]:
                ids=['scene','rep','mode']
                prev=pd.read_csv(src/'runs.csv').rename(columns={'plan':'mode','long':'overtime'}).query('case==@tag').set_index(ids).sort_index()
                cur=df.query("scenario==@case and arm=='frozen'").set_index(ids).sort_index()
                assert prev.index.equals(cur.index)
                for col in ['km','cargo','both','pax','pickup','ride','overtime','late_return','late_cargo']:
                    assert np.allclose(prev[col],cur[col]),(col,case)
        df.to_csv(out/(f+'.csv.gz'),index=False)
