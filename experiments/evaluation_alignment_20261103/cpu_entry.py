import sys,runpy
from pathlib import Path
import torch
torch.set_num_threads(1)
script=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(script.parent));sys.path.insert(0,str(Path.cwd()))
sys.argv=[str(script),*sys.argv[2:]]
runpy.run_path(str(script),run_name='__main__')
