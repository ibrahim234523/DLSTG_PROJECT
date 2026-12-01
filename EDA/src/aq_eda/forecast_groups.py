# %% [markdown]
# Forecast-relevant groups: seasonality, gaps, spikes and changing wind
#
# This companion explores the proposal's temporal groups and wind-dependent relationships using the screened regional hourly table. Thresholds are explicit exploratory definitions, not finalized evaluation criteria. No imputation or sensor calibration is performed.
# %%
from pathlib import Path
import pandas as pd,numpy as np,duckdb
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
R=Path.cwd();O=R/'results'
c=duckdb.connect();c.execute("SET memory_limit='4GB'");c.execute('SET threads=3');c.execute("SET TimeZone='UTC'")
hp=str(R/'data/regional_hourly_pm25.parquet');wp=str(R/'data/era5_station_winds.parquet')
c.execute(f"CREATE VIEW h AS SELECT * FROM read_parquet('{hp}')")
c.execute(f"CREATE VIEW w AS SELECT * FROM read_parquet('{wp}')")
s=pd.read_csv(R/'data/openaq_in_pk_stations.csv');c.register('stations',s)
def q(sql):return c.execute(sql).df()
def fig(name):
 from IPython.display import display,Image
 plt.tight_layout();plt.savefig(O/(name+'.png'));plt.close();display(Image(filename=str(O/(name+'.png'))))
# %% [markdown]
# 1. Temporal groups with equal station weighting
#
# Seasons are DJF, MAM, JJA and SON; country-local hours are Pakistan UTC+5 and India UTC+5:30. Profiles first average within a station and group, then summarize stations. Counts make changing coverage visible. Group labels describe seasons and do not establish agricultural burning periods.
# %%
a=q('''SELECT h.location_id,s.country,month(h.time) AS calendar_month,avg(pm25) pm25,count(*) n FROM h LEFT JOIN stations s USING(location_id) GROUP BY ALL''')
a.to_csv(O/'station_month_profiles.csv',index=False)
for country,color in [('IN','#d97706'),('PK','#0f766e')]:
 z=a[a.country.eq(country)].groupby('calendar_month').pm25.mean();plt.plot(z.index,z.values,label=country,c=color,marker='o')
plt.ylabel('Equal-station mean PM2.5 (µg/m³)');plt.xlabel('Calendar month');plt.legend();plt.title('Monthly patterns across available station histories');fig('15_month_profiles')
b=q('''SELECT h.location_id,s.country,CASE WHEN s.country='PK' THEN hour(time+INTERVAL '5 hours') ELSE hour(time+INTERVAL '330 minutes') END local_hour,avg(pm25) pm25,count(*) n FROM h LEFT JOIN stations s USING(location_id) GROUP BY ALL''');b.to_csv(O/'station_local_hour_profiles.csv',index=False)
for country,color in [('IN','#d97706'),('PK','#0f766e')]:
 z=b[b.country.eq(country)].groupby('local_hour').pm25.mean();plt.plot(z.index,z.values,label=country,c=color)
plt.xlabel('Country-local hour');plt.ylabel('Equal-station PM2.5 (µg/m³)');plt.legend();plt.title('Local daily cycles');fig('16_country_daily_cycles')
# %% [markdown]
# 2. Gaps, flatlines and forecast-window availability
#
# Repeated identical hourly values can be real or sensor artifacts; they are flagged rather than removed. Forecast windows below require all 24 past hourly observations including the origin and a valid target exactly at the requested horizon. This is more restrictive than checking the future endpoint alone; it still does not require a fully observed 24/48/72-hour output trajectory.
# %%
gaps=q('''WITH x AS (SELECT location_id,time,pm25,lag(time) OVER(PARTITION BY location_id ORDER BY time) prev_time,lag(pm25) OVER(PARTITION BY location_id ORDER BY time) prev_pm FROM h) SELECT location_id,count(*) n,count(*) FILTER(WHERE date_diff('hour',prev_time,time)>1) gaps,count(*) FILTER(WHERE date_diff('hour',prev_time,time)>24) gaps_over_24h,max(date_diff('hour',prev_time,time)) max_gap_hours,count(*) FILTER(WHERE prev_pm=pm25 AND date_diff('hour',prev_time,time)=1) consecutive_equal_values FROM x GROUP BY location_id''');gaps.to_csv(O/'regional_gap_flatline_flags.csv',index=False)
print('Gap summaries:',gaps[['gaps','gaps_over_24h','max_gap_hours','consecutive_equal_values']].describe().to_string())
c.execute('''CREATE TABLE origins AS SELECT *,count(*) OVER(PARTITION BY location_id ORDER BY time RANGE BETWEEN INTERVAL '23 hours' PRECEDING AND CURRENT ROW) input_hours FROM h''')
rows=[]
for lag in [24,48,72]:
 d=q(f'''SELECT s.country,count(*) origin_hours,count(*) FILTER(WHERE a.input_hours=24) complete_input_origins,count(*) FILTER(WHERE a.input_hours=24 AND b.pm25 IS NOT NULL) complete_input_and_target FROM origins a LEFT JOIN h b ON a.location_id=b.location_id AND b.time=a.time+INTERVAL '{lag} hours' LEFT JOIN stations s ON a.location_id=s.location_id GROUP BY s.country''');d['horizon_hours']=lag;rows.append(d)
windows=pd.concat(rows);windows.to_csv(O/'forecast_complete_window_availability.csv',index=False);print(windows.to_string(index=False))
# %% [markdown]
# 3. Pollution spikes as exploratory episodes
#
# A spike day is above a station's own 95th percentile of qualifying daily means (≥18 hours). Consecutive qualifying dates define episodes. These thresholds use the full observed record solely for EDA; model evaluation thresholds must be fixed using training data or a documented external criterion. Missing dates break episodes.
# %%
d=pd.read_parquet(R/'data/regional_station_daily.parquet');d['date']=pd.to_datetime(d.date)
d['threshold']=d.groupby('location_id').pm25.transform(lambda x:x.quantile(.95));sp=d[d.pm25>d.threshold].sort_values(['location_id','date']).copy()
sp['new']=sp.location_id.ne(sp.location_id.shift())|sp.date.diff().ne(pd.Timedelta(days=1));sp['episode']=sp.new.cumsum()
episodes=sp.groupby(['location_id','episode']).agg(first=('date','min'),last=('date','max'),duration_days=('date','size'),peak_daily_pm25=('pm25','max'))
episodes.to_csv(O/'station_spike_episodes.csv');print('Exploratory station episodes:',len(episodes));print(episodes.duration_days.describe().to_string())
# %% [markdown]
# 4. Wind-conditioned lag relationships for overlapping cross-border pairs
#
# Choose up to five cross-border pairs with the greatest daily overlap. Compare source PM2.5 at time t with receiver PM2.5 at t+lag. Wind is evaluated at the receiver and target time. Calm means speed <1 m/s; windy means ≥3 m/s. Wind-aligned additionally means the flow vector points within 45° of the source-to-receiver direction. The choice of receiver is identifier order, not a demonstrated transport direction. Sample counts and correlations are descriptive; common seasonal cycles, sensor biases and multiple comparisons prevent a causal interpretation.
# %%
pairs=pd.read_csv(O/'station_pair_correlations.csv');pairs=pairs[pairs.cross_border].sort_values('overlap_days',ascending=False).head(5)
meta=s.set_index('location_id');rows=[]
for _,pair in pairs.iterrows():
 a=int(pair.station_a);b=int(pair.station_b)
 east=(meta.loc[b,'longitude']-meta.loc[a,'longitude'])*np.cos(np.radians((meta.loc[a,'latitude']+meta.loc[b,'latitude'])/2))
 north=meta.loc[b,'latitude']-meta.loc[a,'latitude'];length=np.hypot(east,north)
 if length==0:continue
 for lag in [0,6,12,24]:
  z=q(f'''SELECT a.pm25 source,b.pm25 receiver,w.u10,w.v10 FROM h a JOIN h b ON b.location_id={b} AND b.time=a.time+INTERVAL '{lag} hours' JOIN w ON w.location_id=b.location_id AND w.time=CAST(b.time AS TIMESTAMP) WHERE a.location_id={a}''')
  speed=np.hypot(z.u10,z.v10);alignment=(z.u10*east+z.v10*north)/(speed*length)
  for group,mask in [('all',speed.notna()),('calm',speed<1),('windy',speed>=3),('wind_aligned',(speed>=3)&(alignment>=np.cos(np.pi/4)))]:
   t=z[mask];rows.append((a,b,lag,group,len(t),t.source.corr(t.receiver) if len(t)>=100 else np.nan))
lagged=pd.DataFrame(rows,columns=['source_station','receiver_station','lag_hours','wind_group','paired_hours','correlation']);lagged.to_csv(O/'wind_conditioned_pair_lags.csv',index=False)
print(lagged.to_string(index=False))
# %% [markdown]
# Interpretation
#
# Together with the integrated notebook, these results document the available station panel, temporal groupings, missing-data burden, spike episodes and examples relevant to wind-dependent graphs. They support experiment design but do not establish an optimal model or prove cross-border pollution transfer. The supplemental notebooks assess deseasonalized associations and station-specific fire exposure; directional comparisons here remain an exploratory five-pair example. Evaluation thresholds must be selected independently of held-out outcomes.
