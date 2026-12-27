import duckdb, re, numpy as np, pandas as pd
from scipy import stats
db = duckdb.connect()
db.execute(open('clean.sql').read())
one = lambda q: db.sql(q).fetchall()[0][0]

md = "# Answer table\n"
for block in re.split(r'(?m)^(?=-- Q\d)', open('questions.sql').read())[1:]:
    title, q = block.split('\n', 1)
    md += f"\n## {title[3:]}\n```\n{db.sql(q).df().to_string(index=False)}\n```\n```sql\n{q.strip()}\n```\n"
open('ANSWERS.md','w').write(md)

n = {t: one(f"SELECT count(*) FROM {t}") for t in ['raw','no_test','dedup','orders']}
st = db.sql("SELECT status,count(*) n FROM dedup GROUP BY 1").df().to_string(index=False)
dq = f"""# Data quality log
| Issue | Rows | Fix |
|---|---|---|
| City spellings (non-canonical) | {one("SELECT count(*) FROM raw WHERE city NOT IN ('Bengaluru','Mumbai','Gurugram','Hyderabad')")} | Mapped to 4 cities |
| UTC timestamps | {one("SELECT count(*) FROM raw WHERE created_at LIKE '%Z'")} | +5:30 to IST, before dedup and hour bands |
| Test orders | {n['raw']-n['no_test']} | Removed |
| Duplicate rows (order_id + status) | {n['no_test']-n['dedup']} | Kept one |
| Refund rows (negative) | {one("SELECT count(*) FROM dedup WHERE status='REFUNDED'")} | Netted to the original order by order_id |

Counts: raw {n['raw']} -> without test {n['no_test']} -> deduplicated {n['dedup']} -> delivered {n['orders']}.

```
{st}
```
Check: duplicate copies that still disagree on time, city or GMV after fixes: {one("SELECT count(*) FROM (SELECT order_id,status FROM no_test GROUP BY 1,2 HAVING count(DISTINCT ts)>1 OR count(DISTINCT city)>1 OR count(DISTINCT gmv)>1)")}
Refunds with no delivered order: {one("SELECT count(*) FROM refunds WHERE order_id NOT IN (SELECT order_id FROM orders)")}
"""
open('DATA_QUALITY.md','w').write(dq)

df = db.sql("SELECT * FROM orders").df()
df.to_parquet('data/orders_clean.parquet')
db.sql("SELECT * FROM store_cost").df().to_csv('data/store_cost.csv', index=False)

# experiment, per assigned user
u = pd.read_csv('data/experiment_assignment.csv').merge(pd.read_csv('data/customers.csv'), on='customer_id').set_index('customer_id')
df['cm'] = df.net_revenue - df.rider - df.packaging
night, pre = df[df.post & df.is_night], df[~df.post]
u['orders'] = night.groupby('customer_id').size()
u['cm'] = night.groupby('customer_id').cm.sum()
u['aov'] = night.groupby('customer_id').gmv.mean()
u['day_orders'] = df[df.post & ~df.is_night].groupby('customer_id').size()
u['pre_orders'] = pre.groupby('customer_id').size()
u['pre_gmv'] = pre.groupby('customer_id').gmv.sum()
u = u.fillna({k:0 for k in ['orders','cm','day_orders','pre_orders','pre_gmv']})
u['converted'] = (u.orders>0).astype(float)
f, c = u[u.experiment_group=='free_delivery'], u[u.experiment_group=='control']
def test(m):
    a, b = f[m].dropna(), c[m].dropna()
    d = a.mean()-b.mean(); se = np.sqrt(a.var()/len(a)+b.var()/len(b))
    return dict(metric=m, free=a.mean(), control=b.mean(), diff=d, lo=d-1.96*se, hi=d+1.96*se, p=stats.ttest_ind(a,b,equal_var=False).pvalue)
res = pd.DataFrame([test(m) for m in ['pre_orders','pre_gmv','converted','orders','aov','cm','day_orders']])
res.to_csv('data/experiment.csv', index=False)
srm = stats.binomtest(len(f), len(u)).pvalue
city = stats.chi2_contingency(pd.crosstab(u.city,u.experiment_group)).pvalue
night = night.assign(wk=((night.ts-pd.Timestamp('2026-09-28')).dt.days//7)+1)
w = night.groupby(['wk','grp']).size().unstack()
w['lift_pct'] = 100*((w.free_delivery/len(f))/(w.control/len(c))-1)
w.to_csv('data/weekly_lift.csv')
slope = stats.linregress(w.index, w.lift_pct)
fee = night.groupby('grp').delivery_fee.value_counts().to_string()
out = f"""# Experiment readout
Sizes: free {len(f)}, control {len(c)}. Sample-ratio p={srm:.3f}; city balance p={city:.3f}. pre_* rows are balance checks.
cm = variable contribution per assigned user (store cost excluded: it does not differ by arm). aov is among buyers only.
```
{res.round(4).to_string(index=False)}
```
## Novelty check (weekly lift)
```
{w.round(2).to_string()}
```
Slope {slope.slope:.2f} points/week, p={slope.pvalue:.3f}
## Night delivery fees actually charged
```
{fee}
```
"""
open('EXPERIMENT.md','w').write(out)

hb = db.sql("""SELECT city, CASE WHEN hr<4 THEN '00-04' WHEN hr<10 THEN '04-10' WHEN hr<16 THEN '10-16' WHEN hr<22 THEN '16-22' ELSE '22-24' END AS band,
 count(*) orders, sum(net_revenue-rider-packaging) v, any_value(s.cost) sc FROM orders JOIN store_cost s USING(city) WHERE post GROUP BY ALL ORDER BY ALL""").df()
hb['cm_per_order'] = (hb.v - np.where(hb.band=='00-04', hb.sc, 0))/hb.orders
x = df[df.post & df.is_night]; sc = db.sql("SELECT sum(cost) FROM store_cost").fetchall()[0][0]
extra = f"""# Unit economics since launch (city x hour band)
```
{hb[['city','band','orders','cm_per_order']].round(2).to_string(index=False)}
```
Night build-up per order: GMV {x.gmv.mean():.2f}, discount {x.discount.mean():.2f}, net revenue {x.net_revenue.mean():.2f}, rider {x.rider.mean():.2f}, packaging {x.packaging.mean():.2f}, store {sc/len(x):.2f}
If refunds were also deducted at full value: {(x.net_revenue-x.rider-x.packaging-x.refunded).sum()/len(x)-sc/len(x):.2f}
Night orders/store-night needed to break even: {(sc/len(x))*len(x)/(x.net_revenue-x.rider-x.packaging).sum() if x.cm.sum()>0 else float('nan'):.2f} x current (nan = variable margin is already negative)
"""
open('UNIT_ECONOMICS.md','w').write(extra)

# bonus: day orders, night users vs others, pre vs post (association, not causal)
nu = u.orders>0
print("day orders pre/post night users", u[nu].pre_orders.mean(), u[nu].day_orders.mean(), "others", u[~nu].pre_orders.mean(), u[~nu].day_orders.mean())
