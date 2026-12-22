from pathlib import Path
source=Path(__file__).with_name('lock.py').read_text()
source=source.replace("flexdir/'retimed.csv'","flexdir/'cases.csv'").replace("v['field']!='pax'","v['prior']!='pass' or not int(v['old_pax'])").replace("set(json.loads(v['required']))","{j for j in trips[-1]if j<=n and s['node_type'][j-1]}")
exec(source)
