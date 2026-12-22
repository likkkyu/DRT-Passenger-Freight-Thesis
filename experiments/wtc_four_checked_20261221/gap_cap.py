"""Isolated sensitivity test on rejected teacher-forced prefixes. No policy search or re-ranking."""
import csv
from collections import Counter
from gap_check import OUT, DEST, table
from gap_masks import walk
from protocol import read, record_path, config, dataset, verify_inputs


def main():
    import decoder as drl
    verify_inputs()
    rows=list(csv.DictReader((OUT/'mask_replay_25.csv').open(encoding='utf-8-sig')))
    assert len(rows)==401
    data=dataset(25)
    cfg=config(25)
    drl.ac.Config.set_normalization_profile(25,cfg['profile'])
    ref=drl.lazy.reference
    assert ref.MAX_SEARCH_NODES==2000
    checks=[]
    with drl.torch.no_grad():
        try:
            ref.MAX_SEARCH_NODES=20000
            for row in rows:
                if row['status']=='pass' or int(row['r'])!=0:
                    continue
                i,m=int(row['i']),row['method']
                rec=read(record_path(DEST,25,i,m,0))
                assert rec['audit']['plan_sha']==row['plan']
                post=walk(drl,data[i],rec,cfg['kwargs'])
                post.update(original_status=row['status'],original_step=int(row['step']),
                            original_node=int(row['node']),original_calls=int(row['search_delta']))
                checks.append(post)
        finally:
            ref.MAX_SEARCH_NODES=2000
    print('Diagnostic cap only', Counter(x['status'] for x in checks))
    table('cap_sensitivity_25.csv',checks)


if __name__=='__main__':
    main()
