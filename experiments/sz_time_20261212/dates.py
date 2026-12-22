from pathlib import Path
import pandas as pd
import re,zipfile,json
d=Path.home()/'个人/深度强化学习/深圳市数据'
report={}
for f in d.glob('*.xlsx'):
    with zipfile.ZipFile(f) as z:
        dates=set()
        for n in z.namelist():
            if n.startswith('xl/worksheets/sheet') or n=='xl/sharedStrings.xml':
                dates.update(re.findall(rb'20\d\d-\d\d-\d\dT',z.read(n)))
        report[f.name]={'ISO_dates':sorted(t.decode()[:10] for t in dates)}
for name,cols in [('guang.csv',['time']),('20161022_sample.csv',['destination_time']),('出租车订单OD数据.csv',['O_time','D_time'])]:
    v=pd.read_csv(d/name,usecols=cols)
    report[name]={k:v[k].str[:10].value_counts().to_dict() for k in cols}
    if name=='guang.csv':
        t=pd.to_datetime(v.time,utc=True).dt.tz_convert('Asia/Shanghai')
        report[name]['local_10_16']=t[(t.dt.hour>=10)&((t.dt.hour<16)|(t.dt.strftime("%H:%M:%S")=="16:00:00"))].dt.strftime('%F').value_counts().to_dict()
sample=pd.read_csv(Path(__file__).resolve().parents[1]/'real_demand_calibration_20261126/shenzhen_taxi_sample.csv',header=None,usecols=[1])[1]
report['shenzhen_taxi_sample.csv']={'time_only':int(sample.str.fullmatch(r'\d\d:\d\d:\d\d').sum()),'n':len(sample)}
Path(__file__).with_name('dates.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
