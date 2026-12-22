#!/bin/bash
cd "$(dirname "$0")"
d=$PWD/logs
mkdir -p "$d"
cd ../../thesis_research_20261107
export PYTHONPATH="$PWD:$PWD/..:$PWD/../experiments/audit_v2_20261126"
for i in check_dynamic*.py check_stochastic*.py ../experiments/audit_v*/check_static_certificate_oracle.py; do
 name=$(basename "$i")
 sed -E "s@^([ ]*)([[:alnum:]_.]+).write_text\(@\1(Path('$d')/Path(\2).name).write_text(@g" "$i" > "$d/$name"
 python -c 'import sys; p=sys.argv.pop(1);sys.argv[0]=p;exec(compile(open(sys.argv.pop(1)).read(),p,"exec"),{"__name__":"__main__","__file__":p})' "$i" "$d/$name" > "$d/$name.log" 2>&1
 echo "$name $?"
done
cd ../experiments/audit_v*
python -m unittest test_validated_audit >"$d/../unittest.log" 2>&1
echo "test_validated_audit.py $?"
