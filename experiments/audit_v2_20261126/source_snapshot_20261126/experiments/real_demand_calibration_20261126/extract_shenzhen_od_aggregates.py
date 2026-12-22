"""Conservative trip-proxy extraction from the public TransBigData Shenzhen demo.
No raw vehicle identifiers or individual endpoint records are emitted.
"""
from collections import Counter, defaultdict
from pathlib import Path
import csv, hashlib, math, json
import numpy as np

ROOT=Path(__file__).resolve().parent
SOURCE=ROOT/'shenzhen_taxi_sample.csv'
BBOX=(114.02,22.50,114.117,22.59)
GRID=0.02 # coarse angular grid, approx 2.05 km x 2.22 km
MARGIN=.007 # sensitivity to coordinate-reference uncertainty (not a datum transformation)

def seconds(value):
    h,m,s=map(int,value.split(':'))
    if not (0<=h<24 and 0<=m<60 and 0<=s<60): raise ValueError(value)
    return 3600*h+60*m+s

def km(a,b):
    x,y=np.radians([a[1],a[2]]);u,v=np.radians([b[1],b[2]])
    q=math.sin((v-y)/2)**2+math.cos(y)*math.cos(v)*math.sin((u-x)/2)**2
    return 6371.0088*2*math.asin(min(1,math.sqrt(q)))

def inside(a,margin):
    west,south,east,north=BBOX
    return west+margin<=a[1]<=east-margin and south+margin<=a[2]<=north-margin

def grid(a):
    return (int((a[1]-BBOX[0])//GRID),int((a[2]-BBOX[1])//GRID))

def read():
    groups=defaultdict(list); raw=Counter()
    with SOURCE.open(newline='') as f:
        for row in csv.reader(f):
            raw['input_rows']+=1
            try:
                vehicle,t,lon,lat,status,speed=row; t=seconds(t);lon=float(lon);lat=float(lat);status=int(status);speed=float(speed)
                if not (math.isfinite(lon) and math.isfinite(lat) and math.isfinite(speed) and 113.5<=lon<=115 and 22.2<=lat<=23.2 and status in (0,1) and 0<=speed<=150): raise ValueError('domain')
            except (ValueError,TypeError):
                raw['invalid_rows']+=1;continue
            groups[vehicle].append((t,lon,lat,status,speed))
    raw['unique_valid_vehicles']=len(groups)
    return groups,raw

def extract(groups,max_gap):
    all_trips=[]; audit=Counter()
    for vehicle,records in groups.items():
        by_t=defaultdict(set)
        for a in records: by_t[a[0]].add(a)
        audit['duplicate_rows']+=len(records)-sum(len(v) for v in by_t.values())
        prior=None; pickup=None
        for t,options in sorted(by_t.items()):
            if len(options)>1:
                audit['conflicting_timestamps']+=1;prior=None;pickup=None;continue
            a=next(iter(options))
            if prior is None or not 0<a[0]-prior[0]<=max_gap:
                if prior is not None:audit['gap_breaks']+=1
                prior=a;pickup=None;continue
            if prior[3]==0 and a[3]==1:
                pickup=a; audit['pickup_transition']+=1
            if prior[3]==1 and a[3]==0 and pickup is not None:
                audit['paired_transition']+=1
                duration=(a[0]-pickup[0])/60;distance=km(pickup,a)
                if 2<=duration<=70 and .5<=distance<=40 and distance/(duration/60)<=100:
                    all_trips.append((vehicle,pickup,a,duration,distance));audit['physical_proxy_trips']+=1
                else:audit['filtered_duration_distance']+=1
                pickup=None
            prior=a
    return all_trips,audit

def describe(trips,margin):
    t=[r for r in trips if 10*3600<=r[1][0]<16*3600 and r[2][0]<=16*3600 and inside(r[1],margin) and inside(r[2],margin)]
    half=Counter((r[1][0]-36000)//1800 for r in t); od=Counter((grid(r[1]),grid(r[2])) for r in t)
    return t,{'trips':len(t),'vehicles_with_retained_trips':len({r[0] for r in t}),'pickup_halfhour_counts':[half[i] for i in range(12)],'distance_km_p10_p50_p90':np.quantile([r[4] for r in t],[.1,.5,.9]).tolist() if t else None,'duration_min_p10_p50_p90':np.quantile([r[3] for r in t],[.1,.5,.9]).tolist() if t else None,'distinct_coarse_od_pairs':len(od),'od_groups_ge5':sum(n>=5 for n in od.values()),'trips_in_od_groups_ge5':sum(n for n in od.values() if n>=5)}

def main():
    groups,raw=read(); results={}; primary=[]
    for gap in (60,120,180):
        trips,audit=extract(groups,gap); row={'transition_audit':dict(audit)}
        for margin in (0,MARGIN):
            selected,summary=describe(trips,margin);row[f'margin_{margin}']=summary
            if gap==120 and margin==0:primary=selected
        results[str(gap)]=row
    # Save only coarse OD marginal cells with at least five proxy trips; no dates,
    # individual coordinate, vehicle, trip key, or cross-table individual join keys.
    od=Counter((grid(r[1]),grid(r[2])) for r in primary)
    with (ROOT/'shenzhen_coarse_od_counts.csv').open('w') as f:
        w=csv.writer(f);w.writerow(['origin_col','origin_row','destination_col','destination_row','proxy_count']);
        for (o,d),n in sorted(od.items()):
            if n>=5:w.writerow([*o,*d,n])
    result={'source':'https://github.com/ni1o1/transbigdata/blob/main/docs/source/gallery/data/TaxiData-Sample.csv','sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),'input':dict(raw),'primary_gap_seconds':120,'coarse_grid_degrees':GRID,'bbox_as_reported_coordinates':BBOX,'reference_datum_unverified':True,'date_unverified':True,'filter':'complete in-window occupied episodes; transition bracketing <= max_gap; break at ambiguities/missing samples; duration 2–70 min, straight line 0.5–40 km, speed <=100 km/h','sensitivity':results,'privacy':'no individual coordinates or IDs emitted; OD count cells below five suppressed'}
    (ROOT/'shenzhen_od_summary.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))

if __name__=='__main__':main()
