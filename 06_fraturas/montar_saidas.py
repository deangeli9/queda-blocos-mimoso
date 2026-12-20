import csv, collections, numpy as np, pandas as pd, geopandas as gpd, os
from shapely.geometry import LineString
from sklearn.cluster import DBSCAN
j=pd.read_pickle('planos.pkl')
lab=DBSCAN(eps=40,min_samples=5).fit_predict(j[['cx','cy']].values); j['g']=lab
mapa={}
for g,s in j[j.g>=0].groupby('g'):
    mapa[g]=(int(s['paredao'].mode()[0]),s['cx'].mean())
nomes={}
for g,(p,x) in mapa.items():
    irm=sorted([gg for gg,(pp,xx) in mapa.items() if pp==p],key=lambda q:mapa[q][1])
    nomes[g]=f'P{p}' if len(irm)==1 else f'P{p}{"ab"[irm.index(g)]}'
ok=j.g>=0
for i in j[~ok].index:
    d=(j.loc[ok,'cx']-j.loc[i,'cx'])**2+(j.loc[ok,'cy']-j.loc[i,'cy'])**2; j.loc[i,'g']=j.loc[d.idxmin(),'g']
j['afloramento']=j.g.map(nomes); j['usar']=(j.nao_colinear>=0.05).astype(int)
O='/home/claude/fraturas/saida/'; os.makedirs(O+'openstereo',exist_ok=True)
cols=['afloramento','paredao','origem','trace_id','dip_dir','dip','cx','cy','cz','comprimento_m','n_pontos','nao_colinear','rms_m','usar']
j=j.sort_values(['afloramento','origem','trace_id'])
j[cols].round({'cx':3,'cy':3,'cz':3}).to_csv(O+'planos_fraturas_todos.csv',index=False)
for a,s in j[j.usar==1].groupby('afloramento'):
    s[['dip_dir','dip']].to_csv(O+f'openstereo/{a}_dipdir_dip.csv',index=False)
j[j.usar==1][['dip_dir','dip']].to_csv(O+'openstereo/TODOS_dipdir_dip.csv',index=False)
print(j.groupby('afloramento').agg(tracos=('dip','size'),usados=('usar','sum'),comp_med=('comprimento_m','median'),z=('cz','mean'),x=('cx','mean'),y=('cy','mean')).round(1))
j.to_pickle('planos2.pkl')
D='/mnt/user-data/uploads/Mestrado/01_GIS/10_claudcompare/teste_fraturas_traces_traces_traces_COMmergulho_traces/'
key=j.set_index(['origem','trace_id']); geoms=[]; att=[]
for orig,f in (('teste_nov','teste_fraturas_traces_traces_traces_COMmergulho_traces.csv'),('final_dez','fraturas_final_2026-12-07_traces.csv')):
    tr=collections.defaultdict(list)
    for x in csv.DictReader(open(D+f,encoding='utf-8',errors='ignore')):
        tr[x['Trace_id']].append((int(x['Point_id']),float(x['Start_x']),float(x['Start_y']),float(x['Start_z']),float(x['End_x']),float(x['End_y']),float(x['End_z'])))
    for k,v in tr.items():
        if (orig,k) not in key.index: continue
        v.sort(); pts=[(a[1],a[2],a[3]) for a in v]+[(v[-1][4],v[-1][5],v[-1][6])]
        pts=[p for i,p in enumerate(pts) if i==0 or p!=pts[i-1]]
        if len(pts)<2: continue
        r=key.loc[(orig,k)]; geoms.append(LineString(pts)); att.append({c:(r[c] if c in r.index else None) for c in cols}|{'origem':orig,'trace_id':k})
g=gpd.GeoDataFrame(att,geometry=geoms,crs='EPSG:31984')
g.to_file(O+'fraturas_tracos_final.gpkg',layer='tracos',driver='GPKG'); print('linhas',len(g))
