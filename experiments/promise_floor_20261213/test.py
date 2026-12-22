import runpy,pathlib
globals().update(runpy.run_path(str(pathlib.Path(__file__).with_name("run.py"))))
for i,j in [(6,0),(16,4),(118,29)]:
 for (a,r) in [('A2',0),('B3',0),('B2',10),('B3',20)]:
  for lead in [5,0]:
   x=trial(i,j,a,r,lead);y=trial(i,j,a,r,lead,False)
   assert x==y,(i,j,a,r,lead,[k for k in x if x[k]!=y[k]])
   z=record(x,lead)
   print(i,j,a,r,lead,z[0]['tries'],z[0]['held'],z[0]['cargo'],flush=True)
print('matched slow vs fast in 24 full event logs')
