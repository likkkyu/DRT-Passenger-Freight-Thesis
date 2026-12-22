from pathlib import Path
import sys
src=Path(__file__).resolve().parents[2]/'thesis_research_20261107'
sys.path.insert(0,str(src))
path=src/'verify_dynamic_stochastic_confirmation.py'
exec(compile(path.read_text().replace('output = HERE /','output = Path.cwd() /'),str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
