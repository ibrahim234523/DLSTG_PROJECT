# %% [markdown]
# Study-period options and source tradeoffs
#
# Annual filenames hide changing coverage. Compare exact expected hours in full and partial-year windows. A 2026 period can support a broader network but cannot support contemporaneous supplied fire/CAMS features: those files stop in 2025. Missing source years are unavailable, never zero activity.
# %%
from pathlib import Path
import pandas as pd,numpy as np,duckdb
R=Path.cwd();O=R/'outputs/tables';c=duckdb.connect();c.execute("SET memory_limit='2GB'");c.execute("SET TimeZone='UTC'");c.execute("CREATE VIEW h AS SELECT * FROM read_parquet('data/regional_hourly_pm25.parquet')");s=pd.read_csv(O/'canonical_station_registry.csv');c.register('stations',s)
periods=[('2025_full','2025-01-01','2026-01-01'),('2026_Jan_Oct','2026-01-01','2026-11-01'),('2026_Aug_Oct','2026-08-01','2026-11-01'),('2025_Jun_Nov','2025-06-01','2025-12-01'),('2025_Aug_Nov','2025-08-01','2025-12-01'),('2025_smog','2025-10-01','2025-12-01'),('2026_smog_partial','2026-10-01','2026-11-21')];rows=[]
for label,start,end in periods:
 expected=int((pd.Timestamp(end)-pd.Timestamp(start)).total_seconds()/3600)
 d=c.execute(f"SELECT location_id,count(*) observed_hours,avg(pm25) mean_pm25 FROM h WHERE time>=TIMESTAMPTZ '{start}' AND time<TIMESTAMPTZ '{end}' GROUP BY location_id").df().merge(s[['location_id','country','provider','is_monitor']],on='location_id',validate='one_to_one');d['period']=label;d['start_utc']=start;d['end_exclusive_utc']=end;d['expected_hours']=expected;d['completeness']=d.observed_hours/expected;rows.append(d)
panel=pd.concat(rows);panel.to_csv(O/'candidate_period_station_options.csv',index=False);summ=[]
for threshold in [.5,.7,.9]:
 z=panel[panel.completeness>=threshold].groupby(['period','country']).agg(stations=('location_id','nunique'),hours=('observed_hours','sum')).reset_index();z['minimum_completeness']=threshold;summ.append(z)
summary=pd.concat(summ);summary.to_csv(O/'candidate_period_panel_comparison.csv',index=False);print(summary.to_string(index=False))
# %% [markdown]
# A later-network chronological protocol
#
# Count 2026 origins with contiguous 24-hour histories and available endpoints, requiring target timestamps within the same split. Training is January–July, validation August–September, testing October–20 November (end exclusive 21 November UTC). This leaves a smog-season test and provider shift visible. Use India-only training and hold Pakistani sites out for transfer; counts do not represent fitted model results. A 2026 feature ablation must omit contemporaneous fire/CAMS or obtain those missing years in a subsequent project stage.
# %%
c.execute("CREATE TABLE windows AS SELECT *,count(*) OVER(PARTITION BY location_id ORDER BY time RANGE BETWEEN INTERVAL '23 hours' PRECEDING AND CURRENT ROW) history FROM h")
ids=panel[(panel.period=='2026_Jan_Oct')&(panel.completeness>=.7)][['location_id']];c.register('panel_ids',ids);rows=[]
for split,start,end in [('train','2026-01-01','2026-08-01'),('validation','2026-08-01','2026-10-01'),('test','2026-10-01','2026-11-21')]:
 for horizon in [24,48,72]:
  z=c.execute(f"SELECT s.country,s.provider,s.is_monitor,count(*) eligible_origins,count(DISTINCT a.location_id) stations,median(b.pm25) target_median,quantile_cont(b.pm25,.95) target_p95 FROM windows a JOIN h b ON a.location_id=b.location_id AND b.time=a.time+INTERVAL '{horizon} hours' JOIN panel_ids p ON a.location_id=p.location_id JOIN stations s ON a.location_id=s.location_id WHERE a.history=24 AND a.time>=TIMESTAMPTZ '{start}' AND b.time<TIMESTAMPTZ '{end}' GROUP BY ALL").df();z['split']=split;z['horizon']=horizon;rows.append(z)
pd.concat(rows).to_csv(O/'chronological_2026_crossborder_option.csv',index=False)
# %% [markdown]
# All-source 2025 option
#
# To retain contemporaneous supplied weather, fire and optional CAMS, use June–November 2025. The ≥70% coverage panel is evaluated with June–August training, September validation, October–November testing. This is only six months and creates a seasonal distribution shift; it cannot support a multi-year generalization claim. Country holdouts and split-specific target distributions are explicit.
# %%
ids=panel[(panel.period=='2025_Jun_Nov')&(panel.completeness>=.7)][['location_id']];c.unregister('panel_ids');c.register('panel_ids',ids);rows=[]
for split,start,end in [('train','2025-06-01','2025-09-01'),('validation','2025-09-01','2025-10-01'),('test','2025-10-01','2025-12-01')]:
 for horizon in [24,48,72]:
  z=c.execute(f"SELECT s.country,s.provider,s.is_monitor,count(*) eligible_origins,count(DISTINCT a.location_id) stations,median(b.pm25) target_median,quantile_cont(b.pm25,.95) target_p95 FROM windows a JOIN h b ON a.location_id=b.location_id AND b.time=a.time+INTERVAL '{horizon} hours' JOIN panel_ids p ON a.location_id=p.location_id JOIN stations s ON a.location_id=s.location_id WHERE a.history=24 AND a.time>=TIMESTAMPTZ '{start}' AND b.time<TIMESTAMPTZ '{end}' GROUP BY ALL").df();z['split']=split;z['horizon']=horizon;rows.append(z)
pd.concat(rows).to_csv(O/'chronological_2025_allsource_option.csv',index=False)
