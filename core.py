"""Shared by the API (api.py) and Streamlit (app.py), so both show the same numbers."""
from pathlib import Path
import numpy as np, pandas as pd
D = Path(__file__).parent/'data'

def load():
    d = pd.read_parquet(D/'orders_clean.parquet')
    sc = pd.read_csv(D/'store_cost.csv').set_index('city').cost
    night = d.post & d.is_night
    # night store cost spread over each city's night orders (empty store-nights included)
    d['store_cost'] = np.where(night, d.city.map(sc/d[night].groupby('city').size()), 0)
    d['margin'] = d.net_revenue - d.rider - d.packaging - d.store_cost
    d['band'] = pd.cut(d.hr, [-1,3,9,15,21,23], labels=['00-04','04-10','10-16','16-22','22-24']).astype(str)
    d['week'] = pd.to_datetime(d.week).dt.date
    return d, sc

def kpi(x):
    return {'Orders':len(x),'GMV (₹ lakh)':x.gmv.sum()/1e5,'AOV (₹)':x.gmv.mean(),'Margin/order (₹)':x.margin.mean(),
            'Repeat rate (%)':100*x.customer_id.value_counts().ge(2).mean(),'On-time (%)':100*x.on_time.mean()}
