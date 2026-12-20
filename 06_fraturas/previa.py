import numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt, mplstereonet
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
j=pd.read_pickle('planos2.pkl'); j=j[j.usar==1]
O='/home/claude/fraturas/saida/'
def polo_vec(dd,dp):
    # polo (para baixo) do plano
    t=np.radians((dd+180)%360); p=np.radians(90-dp)
    return np.c_[np.sin(t)*np.cos(p),np.cos(t)*np.cos(p),-np.sin(p)]
afl=sorted(j.afloramento.unique()); fam_rows=[]
fig=plt.figure(figsize=(4.2*len(afl),8.6))
for i,a in enumerate(afl):
    s=j[j.afloramento==a]; dd=s.dip_dir.to_numpy(dtype=float,copy=True); dp=s.dip.to_numpy(dtype=float,copy=True); strike=(dd-90)%360
    ax=fig.add_subplot(2,len(afl),i+1,projection='equal_area_stereonet')
    ax.density_contourf(strike.copy(),dp.copy(),measurement='poles',method='kamb',cmap='Reds',alpha=0.8)
    ax.pole(strike.copy(),dp.copy(),'k.',ms=2); ax.grid(True,lw=0.3); ax.set_azimuth_ticks([]); ax.text(0.5,1.01,'N',transform=ax.transAxes,ha='center',va='bottom',fontsize=10); ax.set_title(f'{a} (n={len(s)})',fontsize=11,y=1.10)
    # familias (previa): kmeans axial nos polos
    V=polo_vec(dd,dp); V2=np.r_[V,-V]
    best=None
    for k in (2,3,4):
        km=KMeans(k,n_init=10,random_state=0).fit(np.abs(V) if False else V*np.sign(V[:,2:3]+1e-9))
        sc=silhouette_score(V*np.sign(V[:,2:3]+1e-9),km.labels_)
        if best is None or sc>best[0]: best=(sc,k,km)
    sc,k,km=best; X=V*np.sign(V[:,2:3]+1e-9)
    for f in range(k):
        m=km.labels_==f; c=X[m].mean(0); c/=np.linalg.norm(c)
        if c[2]>0: c=-c
        pdp=np.degrees(np.arcsin(-c[2])); ptr=np.degrees(np.arctan2(c[0],c[1]))%360
        fdd=(ptr+180)%360; fdp=90-pdp
        R=np.linalg.norm(X[m].sum(0)); kap=(m.sum()-1)/(m.sum()-R) if m.sum()>R else np.inf
        fam_rows.append(dict(afloramento=a,familia=f'F{f+1}',n=int(m.sum()),pct=round(100*m.sum()/len(s)),dip_dir_medio=round(fdd),dip_medio=round(fdp),kappa_fisher=round(kap,1)))
        ax.plane((fdd-90)%360,fdp,lw=1.2)
    axr=fig.add_subplot(2,len(afl),len(afl)+i+1,projection='polar'); axr.set_theta_zero_location('N'); axr.set_theta_direction(-1)
    b=np.arange(0,361,10); h,_=np.histogram(np.r_[strike,(strike+180)%360],b)
    axr.bar(np.radians(b[:-1]+5),h,width=np.radians(10),color='0.4',edgecolor='k',lw=0.3); axr.set_yticklabels([]); axr.set_title('roseta (direção)',fontsize=9)
fig.suptitle('PRÉVIA (validação): polos com contornos de Kamb, hemisfério inferior, Schmidt. Figura oficial: OpenStereo',fontsize=11)
plt.tight_layout(); plt.savefig(O+'PREVIA_estereogramas_por_afloramento.png',dpi=150)
f=pd.DataFrame(fam_rows); f.to_csv(O+'PREVIA_familias_por_afloramento.csv',index=False); print(f.to_string(index=False))
