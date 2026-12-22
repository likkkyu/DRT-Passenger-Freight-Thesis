"""Describe observed positive road-speed records; zeros are missing per T-GCN §4.6."""
import csv, hashlib, json
from datetime import date, timedelta
from pathlib import Path
import numpy as np

root = Path(__file__).resolve().parent
source = root / 'sz_speed.csv'
with source.open() as f:
    r = csv.reader(f)
    ids = next(r)
    x = np.asarray([[float(v) for v in line] for line in r])
assert x.shape == (31 * 96, 156) and len(set(ids)) == 156
assert np.isfinite(x).all() and (x >= 0).all()
x = x.reshape(31, 96, 156)
weekdays = np.array([(date(2015,1,1)+timedelta(days=i)).weekday() < 5 for i in range(31)])
positive = np.where(x > 0, x, np.nan)
# Equal weight per day; median across observed road records within time of day.
weekday_median = np.nanmedian(positive[weekdays], axis=2)
assert np.isfinite(weekday_median).all()
profile = np.median(weekday_median, axis=0)
base = np.median(weekday_median[:,40:64])
with (root/'weekday_profile.csv').open('w') as f:
    writer = csv.writer(f)
    writer.writerow(['time_start','days','positive_fraction','day_median_q25','day_median_q50','day_median_q75','relative_to_offpeak_median','unit'])
    for i in range(96):
        writer.writerow([f'{i//4:02d}:{15*(i%4):02d}',int(weekdays.sum()),float((x[weekdays,i,:]>0).mean()),*np.quantile(weekday_median[:,i],[.25,.5,.75]).tolist(),float(profile[i]/base),'source_speed_units_unverified'])
result = {'source':'https://raw.githubusercontent.com/lehaifeng/T-GCN/master/data/sz_speed.csv', 'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'shape':[31,96,156],'weekday_count':int(weekdays.sum()),'all_zero_fraction':float((x==0).mean()),'weekday_offpeak_zero_fraction':float((x[weekdays,40:64,:]==0).mean()),'weekday_offpeak_positive_value_quantiles':np.nanquantile(positive[weekdays,40:64,:],[.1,.25,.5,.75,.9]).tolist(),'weekday_offpeak_slot_median_quantiles':np.quantile(weekday_median[:,40:64],[.1,.25,.5,.75,.9]).tolist(),'relative_slot_median_range':[float((profile[40:64]/base).min()),float((profile[40:64]/base).max())],'limitations':['road column to current OSM edge crosswalk unavailable','source speed unit not explicitly verified in original paper','zero means no taxi record, not stopped road; conditional statistics of positive records','calendar weekday excludes weekends but does not exclude holidays','15 minute record order assumes January 1 00:00 first row based on published 31 day duration and source processing convention; no explicit timestamps in CSV','not passenger demand or actual vehicle availability']}
(root/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
