from typing import Optional
from fastapi import FastAPI
from fastapi.responses import FileResponse
import pandas as pd
from core import D, load, kpi

app = FastAPI(title='Zippto Night Owl API')
d, _ = load()

def clean(row):  # NaN is not valid JSON
    return {k: (None if pd.isna(v) else v if isinstance(v, (str, int)) else round(float(v), 2)) for k, v in row.items()}

@app.get('/')
def home():
    return FileResponse(D.parent/'static'/'index.html')

@app.get('/api/options')
def options():
    return {k: sorted(str(v) for v in d[k].dropna().unique()) for k in ['city','band','week','grp']}

@app.get('/api/summary')
def summary(city: Optional[str]=None, band: Optional[str]=None, week: Optional[str]=None,
            grp: Optional[str]=None, launch: bool=True):
    f = d[d.post] if launch else d
    for col, val in [('city',city),('band',band),('week',week),('grp',grp)]:
        if val: f = f[f[col].astype(str)==val]
    if f.empty: return {'kpi': None, 'trend': [], 'drill': []}
    trend = [clean({'week':str(w), 'type':'Night' if n else 'Day', **kpi(g)}) for (w,n), g in f.groupby(['week','is_night'])]
    level = 'store_id' if city else 'city'   # all cities, then stores inside one city
    drill = [clean({level:n, **kpi(g)}) for n, g in f.groupby(level)]
    return {'kpi': clean(kpi(f)), 'trend': trend, 'drill': drill}

@app.get('/api/experiment')
def experiment():
    return {'metrics': pd.read_csv(D/'experiment.csv').round(4).to_dict('records'),
            'weekly': pd.read_csv(D/'weekly_lift.csv').round(2).to_dict('records')}
