"""Reassemble the two independent n=200 read-only passes."""
from directions import *
def main(out):
    for face in ('cases','events'):
        parts=[]
        for e in [6,7]:
            path=D/f'act{e}'
            assert read(path/'code.json')==read(D/'check200/code.json')
            with (path/f'{face}.csv').open(encoding='utf-8-sig')as stream:
                a=list(csv.DictReader(stream))
            assert all(int(x['e'])==e for x in a)
            parts+=a
        table(out/f'{face}.csv',parts)
    (out/'code.json').write_bytes((D/'act6/code.json').read_bytes())
if __name__=='__main__':
    out=D/'act200';out.mkdir();main(out)
