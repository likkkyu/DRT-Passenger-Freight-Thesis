set -e
cd "$(dirname "$0")"
mkdir -p interim
sed -e 's/if cv==20:files.append/if False:files.append/' -e 's/==11200/==8320/' -e "s|out/'runs.csv'|out/'interim/runs.csv'|" -e "s|out/'tails.json'|out/'interim/tails.json'|" audit.py > joint_audit.py
sed -e "s/parent$/parent\/'interim'/" -e 's/if cv==20/if False/g' summarize.py > joint_summary.py
python joint_audit.py
OPENBLAS_NUM_THREADS=1 python joint_summary.py
