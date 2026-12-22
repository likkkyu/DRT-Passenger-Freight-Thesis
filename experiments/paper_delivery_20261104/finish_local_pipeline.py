"""Single finite local dependency chain, not a recurring task or scheduler.

Wait for the already running frozen experiment. A scientific failure halts.
No successful or running experiment is launched again. Rendered files still
require an agent's visual review before being described as final delivery.
"""
import json,os,subprocess,time
from pathlib import Path
P=Path(__file__).resolve().parent;ROOT=P.parents[1];Q=P/'confirmation_v1'
PYTHON='/opt/anaconda3/bin/python'
BUNDLED='/Users/researcher/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3'
RENDER='/Users/researcher/.codex/plugins/cache/openai-primary-runtime/documents/26.1026.10807/skills/documents/render_docx.py'
status_file=P/'pipeline_status.json'
def main():
 lock=P/'pipeline.lock'
 fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY);os.write(fd,str(os.getpid()).encode());os.close(fd)
 started=time.monotonic();state={'status':'waiting_for_existing_confirmation','visual_review':'pending'}
 def save():status_file.write_text(json.dumps(state,ensure_ascii=False,indent=2))
 def run(name,cmd,limit):
  state.update(status='running',stage=name);save();print('STAGE',name,flush=True)
  subprocess.run(cmd,cwd=ROOT,check=True,timeout=limit)
 try:
  save()
  while True:
   s=json.loads((Q/'status.json').read_text())
   if s['status']!='running':break
   assert time.monotonic()-started<14400,'Original run status did not terminate within bounded wait'
   time.sleep(10)
  if s['status']=='failed':
   # This helper rejects scientific/worker failures and checks frozen hashes.
   assert s.get('seconds',0)>=10700 and ('TimeoutExpired' in s.get('error','') or 'AssertionError' in s.get('error','')),s.get('error')
   assert not (Q/'continuation_1').exists(),'An existing continuation must be reviewed, not launched twice'
   run('one_bounded_administrative_continuation',[PYTHON,str(P/'resume_confirmation_timeout.py')],3800)
  else:assert s['status']=='completed'
  run('audit_and_analyze_all_frozen_results',[PYTHON,str(P/'analyze_confirmation.py')],900)
  run('populate_existing_manuscript_from_evidence',[PYTHON,str(P/'finalize_paper.py')],300)
  run('build_existing_word_manuscript',[BUNDLED,str(P/'build_submission.py')],180)
  state.update(stage='render_word_for_visual_review');save();print('STAGE render_word_for_visual_review',flush=True)
  env=dict(os.environ,FONTCONFIG_FILE=str(ROOT/'wtc2027_zh/preliminary_research/render-fonts.conf'))
  subprocess.run([BUNDLED,RENDER,str(ROOT/'wtc2027_zh/WTC2027_客货协同调度_中文工作稿.docx'),'--output_dir',str(P/'final_render'),'--emit_pdf'],cwd=ROOT,env=env,check=True,timeout=600)
  state.update(status='rendered_pending_visual_review',stage='agent_must_inspect_every_page',math='editable OMML; author accepts MathType conversion note',seconds=time.monotonic()-started);save()
  print('All frozen experiments and rendering complete. Visual review remains required.',flush=True)
 except BaseException as exc:
  state.update(status='failed',error=repr(exc),seconds=time.monotonic()-started);save();raise
if __name__=='__main__':main()
