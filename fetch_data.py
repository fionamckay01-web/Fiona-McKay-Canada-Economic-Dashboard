"""Official-source retrieval. Run python fetch_data.py to publish an atomic snapshot."""
import io, json, zipfile, re, os
from pathlib import Path
from datetime import datetime, timezone
import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ROOT=Path(__file__).resolve().parent
START='2015-01-01'
WDS='https://www150.statcan.gc.ca/t1/wds/rest/getFullTableDownloadCSV'
STAT='https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid='
BOC='https://www.bankofcanada.ca/'
META={
'gdp':('Real GDP growth','% YoY','Monthly',STAT+'3610043401','36-10-0434-01','Seasonally adjusted real GDP; 100 × (level / level 12 months earlier − 1).'),
'cpi':('CPI inflation','% YoY','Monthly',STAT+'1810000401','18-10-0004-01','All-items CPI, unadjusted; 100 × (index / index 12 months earlier − 1).'),
'unemployment':('Unemployment rate','%','Monthly',STAT+'1410028701','14-10-0287-01','Canada, age 15+, all genders, seasonally adjusted; no transformation.'),
'policy':('Overnight policy rate','%','Daily / business days',BOC+'rates/interest-rates/canadian-interest-rates/','V39079','Target overnight rate; no transformation.'),
'yield':('10-year bond yield','%','Daily / business days',BOC+'rates/interest-rates/lookup-bond-yields/','BD.CDN.10YR.DQ.YLD','Government of Canada benchmark yield; no transformation.'),
'fx':('USD/CAD exchange rate','CAD per USD','Daily / business days',BOC+'rates/exchange/daily-exchange-rates/','FXUSDCAD','One USD in CAD; rising rate = CAD depreciation. Current methodology starts in 2017; no splice.'),
 'trade':('Merchandise trade balance','CAD billions','Monthly',STAT+'1210001101','12-10-0011-01','All countries, seasonally adjusted, balance of payments basis; exports minus imports in CAD billions.')}

def session():
 s=requests.Session(); s.mount('https://',HTTPAdapter(max_retries=Retry(total=3,backoff_factor=1,status_forcelist=[429,500,502,503,504]))); return s

def get(s,url,**kw):
 r=s.get(url,timeout=(15,180),**kw); r.raise_for_status(); return r

def norm(x): return str(x).strip().lower().replace('–','-').replace('’',"'")

def select(df, criteria):
 for col, pattern in criteria.items():
  if col not in df: raise ValueError(f'Missing dimension {col}; columns: {list(df)}')
  mask=df[col].astype(str).map(norm).str.fullmatch(pattern,na=False)
  if not mask.any(): raise ValueError(f'No match for {col}: {pattern}; options: {df[col].unique()[:40]}')
  df=df.loc[mask]
 return df

def table(s,pid,criteria):
 j=get(s,f'{WDS}/{pid}/en').json()
 if j.get('status')!='SUCCESS': raise ValueError(j)
 z=zipfile.ZipFile(io.BytesIO(get(s,j['object']).content))
 name=next(n for n in z.namelist() if n.endswith('.csv') and 'MetaData' not in n and 'metadata' not in n.lower())
 parts=[]
 with z.open(name) as f:
  for chunk in pd.read_csv(f,chunksize=100000,low_memory=False,encoding='utf-8-sig'):
   # Do not require every chunk to contain the selected dimensions.
   mask=chunk['REF_DATE'].astype(str).ge('2014-01')
   for col,pat in criteria.items():
    if col not in chunk: raise ValueError(f'{pid}: missing {col}; {list(chunk)}')
    mask &= chunk[col].astype(str).map(norm).str.fullmatch(pat,na=False)
   if mask.any(): parts.append(chunk.loc[mask].copy())
 if not parts: raise ValueError(f'{pid}: no rows matched {criteria}')
 return pd.concat(parts,ignore_index=True)

def raw_series(df, unit, scalar=None):
 if df['VECTOR'].nunique()!=1: raise ValueError(f'Ambiguous vectors: {df.VECTOR.unique()}')
 if not df['UOM'].astype(str).map(norm).str.contains(unit,regex=True).all(): raise ValueError(f'Unexpected units: {df.UOM.unique()}')
 if scalar and not df['SCALAR_FACTOR'].astype(str).map(norm).eq(scalar).all(): raise ValueError(f'Unexpected scale: {df.SCALAR_FACTOR.unique()}')
 x=pd.Series(pd.to_numeric(df.VALUE,errors='coerce').to_numpy(),index=pd.to_datetime(df.REF_DATE),name='raw').sort_index()
 if x.index.has_duplicates: raise ValueError('Duplicate dates')
 return x, str(df.VECTOR.iloc[0]), str(df.UOM.iloc[0])+' / '+str(df.SCALAR_FACTOR.iloc[0])

def yoy(x):
 x=x.asfreq('MS'); return 100*(x/x.shift(12)-1),x.shift(12)

def pack(key,x,raw,prior=None,identifier='',raw_units=''):
 d=pd.DataFrame({'value':x,'raw_value':raw,'comparison_value':prior if prior is not None else float('nan')}).dropna(subset=['value'])
 d=d.loc[START:].copy(); d.index.name='date'; d=d.reset_index(); d['indicator']=key; d['source_id']=identifier; d['raw_units']=raw_units
 if d.empty or d.date.duplicated().any() or not d.value.map(lambda v: abs(v)<1e12).all(): raise ValueError(f'Invalid series {key}')
 if len(d)<100: raise ValueError(f'Insufficient history {key}: {len(d)}')
 if key!='fx' and d.date.min()>pd.Timestamp('2015-03-01'): raise ValueError(f'Unexpected start {key}')
 if key=='fx' and (d.value<=0).any(): raise ValueError('Nonpositive FX')
 if key=='unemployment' and not d.value.between(0,100).all(): raise ValueError('Invalid unemployment rate')
 if (pd.Timestamp.now().normalize()-d.date.max()).days>(120 if META[key][2]=='Monthly' else 14): raise ValueError(f'Stale observations {key}: {d.date.max()}')
 return d

def boc(s,key,code):
 j=get(s,BOC+f'valet/observations/{code}/json',params={'start_date':START}).json()
 rows=[(r['d'],r.get(code,{}).get('v')) for r in j['observations']]
 x=pd.Series([pd.to_numeric(v,errors='coerce') for _,v in rows],index=pd.to_datetime([d for d,_ in rows])).sort_index()
 if x.index.has_duplicates: raise ValueError('Duplicate Bank of Canada dates')
 return pack(key,x,x,identifier=code,raw_units=META[key][1])

def fetch_all():
 s=session(); out=[]
 def add(d):
  out.append(d); print(f"OK {d.indicator.iloc[0]}: {len(d)} observations; latest {d.date.max():%Y-%m-%d}; {d.source_id.iloc[0]}",flush=True)
 g=table(s,'36100434',{'GEO':'canada','Seasonal adjustment':'seasonally adjusted(?: at annual rates)?','Prices':r'.*chained.*dollars.*','North American Industry Classification System (NAICS)':r'all industries.*'})
 x,v,u=raw_series(g,'dollars','millions'); y,p=yoy(x); add(pack('gdp',y,x,p,v,u))
 c=table(s,'18100004',{'GEO':'canada','Products and product groups':'all-items'}); x,v,u=raw_series(c,r'index|[0-9]{4}\s*=\s*100'); y,p=yoy(x); add(pack('cpi',y,x,p,v,u))
 l=table(s,'14100287',{'GEO':'canada','Labour force characteristics':'unemployment rate','Age group':'15 years and over','Gender':r'(total - gender|both sexes|total, gender|total gender)','Data type':'seasonally adjusted'}); l=select(l,{'Statistics':'estimate'}) if 'Statistics' in l else l; x,v,u=raw_series(l,'percent'); add(pack('unemployment',x,x,identifier=v,raw_units=u))
 for key,code in [('policy','V39079'),('yield','BD.CDN.10YR.DQ.YLD'),('fx','FXUSDCAD')]: add(boc(s,key,code))
 # Table labels are discovered from the official CSV, then strictly checked.
 t=table(s,'12100011',{'GEO':'canada'})
 dims=[c for c in t.columns if c not in ['REF_DATE','GEO','DGUID','UOM','UOM_ID','SCALAR_FACTOR','SCALAR_ID','VECTOR','COORDINATE','VALUE','STATUS','SYMBOL','TERMINATED','DECIMALS']]
 def dimension(pattern):
  matches=[c for c in dims if t[c].astype(str).map(norm).str.fullmatch(pattern).any()]
  if len(matches)!=1: raise ValueError(f'Trade dimension ambiguous {pattern}: {matches}; {dims}')
  return matches[0]
 for pat in [r'(all countries|total, all countries|world|total, all trading partners)',r'seasonally adjusted',r'(balance of payments(?: basis)?|balance of payments-based)']:
  col=dimension(pat); t=select(t,{col:pat})
 ep=r'(export|exports|total exports|merchandise exports)'; ip=r'(import|imports|total imports|merchandise imports)'; col=dimension(ep)
 e,ev,eu=raw_series(select(t,{col:ep}),'dollars','millions'); i,iv,iu=raw_series(select(t,{col:ip}),'dollars','millions'); add(pack('trade',(e-i)/1000,e,i,ev+' / '+iv,eu))
 return pd.concat(out,ignore_index=True)

def publish():
 folder=ROOT/'data'; folder.mkdir(exist_ok=True); target=folder/'snapshot.json'; log=folder/'refresh_log.jsonl'
 try:
  data=fetch_all(); now=datetime.now(timezone.utc).isoformat(); payload={'last_successful_refresh':now,'rows':json.loads(data.to_json(orient='records',date_format='iso'))}
  if target.exists():
   old=pd.DataFrame(json.loads(target.read_text())['rows']); latest=data.groupby('indicator').date.max(); prev=pd.to_datetime(old.date).groupby(old.indicator).max()
   if (latest<prev).any(): raise ValueError('Latest observation regressed; refusing overwrite')
  tmp=target.with_suffix('.tmp'); tmp.write_text(json.dumps(payload,separators=(',',':'))); os.replace(tmp,target)
  entry={'timestamp':now,'status':'success','counts':data.groupby('indicator').size().to_dict()}
 except Exception as exc:
  entry={'timestamp':datetime.now(timezone.utc).isoformat(),'status':'failure','error':str(exc)}
  with log.open('a') as f: f.write(json.dumps(entry)+'\n')
  raise
 with log.open('a') as f: f.write(json.dumps(entry)+'\n')
 print(json.dumps(entry),flush=True)

if __name__=='__main__': publish()
