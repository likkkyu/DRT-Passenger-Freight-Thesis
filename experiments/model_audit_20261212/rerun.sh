set -e
python -u controlled.py >control.log 2>&1
python -u order_test.py >order.log 2>&1
for f in baseline/*.csv;do cmp "$f" "${f#baseline/}" && echo "verified $f";done
