from pathlib import Path
import sys,tempfile,os
from multiprocessing import Pool
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'model_audit_20261212'))
from road_control import *
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as temp:
        os.chdir(temp);Path('extra_events').mkdir()
        with Pool(3) as workers:
            res=pd.DataFrame([r for rs in workers.map(case,range(32)) for r in rs])
        prev=pd.read_csv(exp/'model_audit_20261212/road_control.csv')
        pd.testing.assert_frame_equal(res,prev,check_exact=False,atol=1e-7,rtol=0,check_dtype=False)
        print('96 legacy runs verified',res.groupby('arm')[['dyn','allOK']].sum())
