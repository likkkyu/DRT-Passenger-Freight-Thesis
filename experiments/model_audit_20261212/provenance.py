from explore import *
import hashlib,difflib,csv
def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()
records=[]
with open('version_differences.diff','w') as file:
 for k,v in read(exp/'shenzhen_low_carbon_20261119/matched_formal_20261126/protocol.json')['sources'].items():
  cur=exp.parent/k
  hist=cur if digest(cur)==v else next(z for z in exp.parent.rglob(cur.name) if digest(z)==v)
  records.append([k,digest(cur),str(hist.relative_to(exp.parent)),digest(hist)])
  if hist!=cur:file.writelines(difflib.unified_diff(hist.read_text().splitlines(True),cur.read_text().splitlines(True),str(hist.relative_to(exp.parent)),k))
with open('versions.csv','w') as f:
 w=csv.writer(f);w.writerow(['current','sha256','frozen','sha256']);w.writerows(records)
