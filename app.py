import pandas as pd, numpy as np, streamlit as st, plotly.express as px
from core import D, load, kpi
from email_report import PROJECT_DIR, build_report, read_config, send_report
st.set_page_config(page_title='Zippto Night Owl', layout='wide')

d, sc = st.cache_data(load)()

@st.cache_data(ttl=300)
def downloadable_report():
    report_path = PROJECT_DIR / 'REPORT.pdf'
    build_report()
    return report_path.read_bytes()

if "report_email_attempted" not in st.session_state:
    st.session_state.report_email_attempted = True
    try:
        report_config = read_config(st.secrets)
    except Exception:
        report_config = read_config()
    if report_config["host"] and report_config["recipients"]:
        try:
            send_report(report_config)
        except Exception as exc:
            st.warning(f"PDF email delivery failed: {exc}")

st.title('Which nights pay?')
st.caption('Zippto Night Owl. Cleaned, delivered orders, IST. Margin excludes refunds.')
f = d
with st.sidebar:
    st.download_button(
        'Download PDF report',
        data=downloadable_report(),
        file_name='Zippto-Night-Owl-Report.pdf',
        mime='application/pdf',
    )
    if st.toggle('Since launch only', True): f = f[f.post]
    for col, label in [('city','City'),('band','Hour band'),('week','Week'),('grp','Experiment group')]:
        pick = st.multiselect(label, sorted(d[col].dropna().unique()))
        if pick: f = f[f[col].isin(pick)]

t1,t2,t3,t4 = st.tabs(['Dashboard','Experiment','What if','Forecast'])
with t1:
    if f.empty: st.info('No orders match. Remove a filter.')
    else:
        for c,(k,v) in zip(st.columns(6), kpi(f).items()): c.metric(k, f'{v:,.0f}' if k=='Orders' else f'{v:,.1f}')
        m = st.selectbox('Trend metric', list(kpi(f)))
        w = pd.DataFrame([{'week':a,'type':'Night' if b else 'Day',**kpi(g)} for (a,b),g in f.groupby(['week','is_night'])])
        st.plotly_chart(px.line(w, x='week', y=m, color='type', markers=True))
        st.subheader('Drill down')
        city = st.selectbox('City', sorted(f.city.unique()))
        x = f[f.city==city]
        st.dataframe(pd.DataFrame([{'store':s,**kpi(g)} for s,g in x.groupby('store_id')]).round(2), hide_index=True)
        store = st.selectbox('Store', sorted(x.store_id.unique()))
        st.dataframe(x[x.store_id==store][['order_id','ts','gmv','discount','delivery_fee','margin','on_time','refunded']].head(500), hide_index=True)
with t2:
    st.write('Per assigned user since launch, free delivery minus control, with 95% intervals. Sidebar filters do not apply. pre_ rows check randomisation.')
    st.dataframe(pd.read_csv(D/'experiment.csv').round(4), hide_index=True)
    w = pd.read_csv(D/'weekly_lift.csv')
    st.plotly_chart(px.line(w, x='wk', y='lift_pct', markers=True, title='Night order lift fades by week', labels={'wk':'Week since launch','lift_pct':'Lift (%)'}))
with t3:
    st.write('A scenario for 8 weeks of nights, not a measured result. Only ₹25 and ₹0 fees were tested. Per-order margin and demand come from the matching experiment arm.')
    fee = st.radio('Night delivery fee', ['₹25 (control)','₹0 (free delivery)'], horizontal=True)
    arm = 'control' if fee.startswith('₹25') else 'free_delivery'
    keep = st.slider('Orders retained from a closed store (%)', 0, 100, 70)/100
    share = {'control':20902/42000,'free_delivery':21098/42000}[arm]
    rows = []
    for city, col in zip(sorted(sc.index), st.columns(len(sc))):
        k = col.slider(city+' night stores', 0, 4, 4)
        x = d[d.post & d.is_night & (d.city==city) & (d.grp==arm)]
        base = len(x)/share
        orders = 0 if k==0 else base*(1-(4-k)/4*(1-keep))
        v = (x.net_revenue-x.rider-x.packaging).mean()
        profit = orders*v - sc[city]*k/4
        rows.append({'city':city,'night orders':round(orders),'margin ₹':round(profit),'margin per order ₹':round(profit/orders,2) if orders else 0})
    r = pd.DataFrame(rows)
    st.metric('Total night margin, 8 weeks (₹)', f"{r['margin ₹'].sum():,.0f}")
    st.dataframe(r, hide_index=True)
with t4:
    x = d[d.post & d.is_night]
    daily = x.groupby(['city', x.ts.dt.normalize()]).size().unstack(0).asfreq('D', fill_value=0).tail(28)
    dates = pd.date_range(daily.index.max()+pd.Timedelta(days=1), periods=28)
    prof = daily.groupby(daily.index.day_of_week).mean()
    fc = prof.loc[dates.day_of_week].set_axis(dates)
    st.write('Night orders for the next 4 weeks: average of the same weekday over the last 4 weeks. It assumes no trend, price change or holiday effect.')
    st.plotly_chart(px.line(pd.concat([daily,fc]), labels={'value':'Night orders','index':'Date'}))
    st.dataframe(fc.groupby((np.arange(28)//7)+1).sum().round().rename_axis('forecast week'))
