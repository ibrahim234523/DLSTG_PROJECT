from pathlib import Path
import pandas as pd,numpy as np,pyarrow as pa,pyarrow.parquet as pq,time
R=Path(__file__).resolve().parents[2];groups={};writer=None;total=0;start=time.time()
cols=['location_id','sensors_id','datetime','lat','lon','parameter','units','value','country']
for chunk in pd.read_csv(R/'data/openaq_in_pk_2023_2026.csv.gz',usecols=cols,chunksize=1000000,dtype={'location_id':'int64','sensors_id':'int64','lat':'float64','lon':'float64','parameter':'str','units':'str','country':'str','value':'str'}):
 chunk['time']=pd.to_datetime(chunk.pop('datetime'),utc=True,format='mixed',errors='coerce');chunk['value']=pd.to_numeric(chunk.value,errors='coerce')
 for key,g in chunk.groupby(['country','parameter','units'],dropna=False):
  a=groups.setdefault(key,dict(rows=0,stations=set(),first=None,last=None,invalid_time=0,null_value=0,negative=0,minimum=np.inf,maximum=-np.inf));a['rows']+=len(g);a['stations'].update(g.location_id.unique());lo=g.time.min();hi=g.time.max()
  if pd.notna(lo):a['first']=lo if a['first'] is None else min(a['first'],lo);a['last']=hi if a['last'] is None else max(a['last'],hi)
  a['invalid_time']+=int(g.time.isna().sum());a['null_value']+=int(g.value.isna().sum());a['negative']+=int(g.value.lt(0).sum());a['minimum']=min(a['minimum'],g.value.min());a['maximum']=max(a['maximum'],g.value.max())
 pm=chunk[chunk.parameter.eq('pm25')];tab=pa.Table.from_pandas(pm,preserve_index=False)
 if writer is None:writer=pq.ParquetWriter(R/'data/openaq_pm25.parquet',tab.schema,compression='zstd')
 writer.write_table(tab);total+=len(chunk)
 if total%10000000==0:print(total,'rows',round(time.time()-start),'seconds',flush=True)
writer.close();rows=[]
for key,a in groups.items():a['stations']=len(a['stations']);rows.append(dict(zip(['country','parameter','units'],key))|a)
pd.DataFrame(rows).to_csv(R/'outputs/tables/openaq_parameter_inventory.csv',index=False);print('Completed',total,flush=True)
