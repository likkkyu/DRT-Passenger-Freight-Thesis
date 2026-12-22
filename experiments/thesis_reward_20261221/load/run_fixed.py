"""Resolve project module names before loading the candidate runner."""
from create import *
import importlib.util
for f in ('evaluate','audit'):
 spec=importlib.util.spec_from_file_location(f,R/(f+'.py'))
 mod=importlib.util.module_from_spec(spec)
 sys.modules[f]=mod
 spec.loader.exec_module(mod)
 assert Path(mod.__file__).resolve()==R/(f+'.py')
if sys.argv[1]=='check':
 import recheck
else:
 from compare_load import main
 main(int(sys.argv[1]))
