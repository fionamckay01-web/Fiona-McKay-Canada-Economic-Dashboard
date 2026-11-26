import json, subprocess, re, os
from pathlib import Path
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import pandas as pd
import plotly.express as px
import streamlit as st
import requests
from fetch_data import META, fetch_all

st.set_page_config(page_title='Canada Economic Monitor',page_icon='🇨🇦',layout='wide')
ROOT=Path(__file__).resolve().parent
ET=ZoneInfo('America/Toronto')
st.markdown('''<style>.block-container{padding-top:2rem;max-width:1450px} [data-testid="stMetric"]{border:1px solid #c8cdd4;border-radius:10px;padding:13px} </style>''',unsafe_allow_html=True)
st.title('🇨🇦 Canada Economic Monitor')
st.caption('MACROECONOMICS  /  INTERNATIONAL FINANCE')
st.write('How is Canada’s economy performing, and how are growth, inflation, labour market conditions and monetary policy evolving alongside the Canadian dollar?')

def repo_default():
 try:
  remote=subprocess.check_output(['git','config','--get','remote.origin.url'],cwd=ROOT,text=True).strip()
  m=re.search(r'github\.com[:/]([^/]+/[^/]+?)(?:\.git)?$',remote)
  return m.group(1) if m else ''
 except Exception: return ''

@st.cache_data(ttl=300,show_spinner=False)
def read_snapshot(repo):
 errors=[]; payload=None; log=[]
 if repo:
  if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',repo): raise ValueError('Use owner/repository format.')
  base=f'https://raw.githubusercontent.com/{repo}/main/data/'
  try:
   r=requests.get(base+'snapshot.json',timeout=20); r.raise_for_status(); payload=r.json()
   r=requests.get(base+'refresh_log.jsonl',timeout=20); r.raise_for_status(); log=[json.loads(x) for x in r.text.splitlines() if x.strip()]
  except Exception as e: errors.append(str(e))
 if payload is None:
  p=ROOT/'data/snapshot.json'
  if p.exists(): payload=json.loads(p.read_text())
  p=ROOT/'data/refresh_log.jsonl'
  if p.exists(): log=[json.loads(x) for x in p.read_text().splitlines() if x.strip()]
 return payload,log,errors

def timestamp(t): return datetime.fromisoformat(t).astimezone(ET).strftime('%Y-%m-%d %H:%M:%S %Z')

with st.sidebar:
 st.header('Dashboard controls')
 repo=st.text_input('GitHub repository (owner/name)',value=os.getenv('DASHBOARD_REPO',repo_default()),help='Public repository, main branch. Set this if automatic detection fails.')
 period=st.selectbox('Historical window',['Full history (2015–present)','Last 5 years','Last 3 years','Last 12 months'])
 if st.button('Check for scheduled update',use_container_width=True): read_snapshot.clear()
 if st.button('Refresh data from sources',use_container_width=True):
  try:
   with st.spinner('Retrieving and validating official data…'):
    df=fetch_all(); now=datetime.now(timezone.utc).isoformat()
    st.session_state['manual']={'last_successful_refresh':now,'rows':json.loads(df.to_json(orient='records',date_format='iso'))}
    st.session_state['manual_status']={'timestamp':now,'status':'success','mode':'session only'}
  except Exception as e: st.session_state['manual_status']={'timestamp':datetime.now(timezone.utc).isoformat(),'status':'failure','error':str(e)}
 st.caption('Scheduled retrieval: every six hours. Open dashboard checks every five minutes. Manual source refresh is session-only; GitHub Actions publishes shared data.')
 if repo and re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',repo): st.link_button('Open GitHub refresh workflow',f'https://github.com/{repo}/actions')

@st.fragment(run_every='5m')
def dashboard():
 try: payload,log,errors=read_snapshot(repo)
 except Exception as e: st.error(str(e)); return
 if errors: st.warning('Repository update check failed; using available snapshot if possible. '+ '; '.join(errors))
 manual=st.session_state.get('manual')
 if manual and (not payload or manual['last_successful_refresh']>payload['last_successful_refresh']): payload=manual; mode='Manual session refresh'
 else: mode='Scheduled / repository snapshot'
 ms=st.session_state.get('manual_status')
 if ms and ms['status']=='failure': st.warning('Manual refresh failed: '+ms['error'])
 if log and log[-1]['status']=='failure': st.warning('Latest scheduled refresh failed; last valid snapshot retained. '+log[-1].get('error',''))
 if not payload: st.info('No successful data retrieval yet. Run the GitHub Actions workflow first, or use Refresh data from sources. No placeholder economic values are shown.'); return
 stamp=payload['last_successful_refresh']; st.success(f'Last successful refresh: {timestamp(stamp)} · {mode}')
 if (datetime.now(timezone.utc)-datetime.fromisoformat(stamp)).total_seconds()>86400: st.warning('Snapshot is more than 24 hours old. Check refresh workflow.')
 df=pd.DataFrame(payload['rows']); df['date']=pd.to_datetime(df.date); df=df.sort_values('date'); latest=df.groupby('indicator').tail(1).set_index('indicator')
 end=df.date.max(); offsets={'Last 5 years':5,'Last 3 years':3,'Last 12 months':1}; start=end-pd.DateOffset(years=offsets[period]) if period in offsets else pd.Timestamp('2015-01-01')
 tab,verify,method=st.tabs(['Economic overview','Verification & refresh log','Sources & methodology'])
 with tab:
  for keys in [list(META)[:4],list(META)[4:]]:
   cols=st.columns(len(keys))
   for col,key in zip(cols,keys):
    name,unit,freq,url,source,desc=META[key]; r=latest.loc[key]; val=r.value
    with col:
     st.metric(name,f'{val:,.4f}' if key=='fx' else f'{val:,.2f}'+('%' if unit.startswith('%') else ' B'))
     st.caption(f'{r.date:%Y-%m-%d} · {unit}')
  for keys in [['gdp','cpi'],['unemployment','policy'],['yield','fx'],['trade']]:
   cols=st.columns(len(keys))
   for col,key in zip(cols,keys):
    name,unit,freq,url,source,desc=META[key]; d=df[(df.indicator==key)&(df.date>=start)]; r=latest.loc[key]
    with col:
     st.subheader(name)
     fig=(px.bar(d,x='date',y='value',color_discrete_sequence=['#a82236']) if key=='trade' else px.line(d,x='date',y='value',color_discrete_sequence=['#a82236']))
     fig.update_layout(height=280,margin=dict(l=0,r=10,t=8,b=0),xaxis_title=None,yaxis_title=unit,hovermode='x unified')
     if key in ['gdp','trade','cpi']: fig.add_hline(y=2 if key=='cpi' else 0,line_dash='dot',line_color='#64748b')
     if key=='policy': fig.update_traces(line_shape='hv')
     st.plotly_chart(fig,use_container_width=True,key='chart_'+key)
     st.caption(f'{unit} · {freq} · [{source}]({url}) · Latest: {r.date:%Y-%m-%d}')
     st.caption(desc)
  st.download_button('Download economic data (CSV)',df.to_csv(index=False),'canada_economic_data.csv','text/csv')
 with verify:
  st.subheader('Independent source verification')
  st.write('Use the same observation date, units and source vintage. Enter the independently calculated source value; raw source values below are retrieved by the app and are not independent evidence.')
  rows=[]
  for key,(name,unit,freq,url,source,desc) in META.items():
   r=latest.loc[key]; rows.append({'Indicator':name,'Date':r.date.strftime('%Y-%m-%d'),'Dashboard value':r.value,'Raw value':r.raw_value,'Prior year / imports':r.comparison_value,'Raw units':r.raw_units,'Series ID':r.source_id,'Source':url,'Independent value':None,'Notes':''})
  v=pd.DataFrame(rows); v['Independent value']=pd.to_numeric(v['Independent value']); edited=st.data_editor(v,hide_index=True,disabled=[c for c in v if c not in ['Independent value','Notes']],column_config={'Source':st.column_config.LinkColumn('Original source'), 'Independent value':st.column_config.NumberColumn(format='%.6f')},key='verification_'+stamp)
  edited['Difference']=edited['Dashboard value']-edited['Independent value']; edited['Status']=edited.apply(lambda r:'Pending' if pd.isna(r['Independent value']) else ('Match (within rounding)' if abs(r['Difference'])<= (0.00005 if 'USD/CAD' in r['Indicator'] else 0.05) else 'Investigate'),axis=1)
  st.dataframe(edited[['Indicator','Difference','Status']],hide_index=True); st.download_button('Download verification worksheet',edited.to_csv(index=False),'verification.csv','text/csv')
  st.subheader('Refresh history'); records=log+([ms] if ms else []); st.dataframe(pd.DataFrame(records[-20:]),hide_index=True); st.download_button('Download refresh log','\n'.join(json.dumps(x) for x in records),'refresh_log.jsonl')
 with method:
  st.write('Historical window begins January 2015; FX begins in 2017. Monthly dates represent the reference month, not release dates. Daily observations omit non-published days; no forward filling or interpolation. Data may be revised by providers.')
  for key,(name,unit,freq,url,source,desc) in META.items():
   st.markdown(f'**{name}** — [{source}]({url})  \n{unit}; {freq}. {desc}')
  st.caption('Statistics Canada Web Data Service full-table CSV downloads; Bank of Canada Valet API. No paid APIs or credentials.')

dashboard()
