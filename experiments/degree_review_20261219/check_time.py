"""Re-estimate route-time summaries without exporting driver identifiers or trajectories."""

import sys

sys.path.insert(0, "experiments/sz_time_20261212")
import calibrate as c, numpy as np

x = c.clean(c.measure(c.a))
l = x[x.end <= 46800]
r = x[x.start >= 46800]
print(
    len(x),
    len(l),
    len(r),
    l.car.nunique(),
    r.car.nunique(),
    len(set(l.car) & set(r.car)),
    np.polyfit(x.km, x.time, 1),
)
pred = x.base.copy()
for fold in np.array_split(
    np.random.default_rng(261212).permutation(sorted(x.car.unique())), 5
):
    m = x.car.isin(fold)
    pred.loc[m] = np.polyval(np.polyfit(x[~m].km, x[~m].time, 1), x[m].km)
for z, y in [(x, pred), (r, np.polyval(np.polyfit(l.km, l.time, 1), r.km))]:
    print(abs(z.base - z.time).mean(), abs(y - z.time).mean(), (y - z.time).mean())
