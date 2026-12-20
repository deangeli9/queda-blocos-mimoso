
import sys, json, numpy as np
from osgeo import gdal, ogr, osr
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
c=json.load(open(sys.argv[1]))
B='C:/Users/adm/Desktop/Mestrado/01_GIS/'
OUT=B+'09_raster/MDT/'
def log(*a):
    print(*a, flush=True)
mds=gdal.Open(c['out']+'/MDS_base_preparado.tif'); gt=mds.GetGeoTransform(); W,H=mds.RasterXSize,mds.RasterYSize; res=gt[1]
srs=osr.SpatialReference(); srs.ImportFromEPSG(31984); wkt=srs.ExportToWkt()
bounds=(gt[0],gt[3]+H*gt[5],gt[0]+W*res,gt[3])
base=gdal.Warp('',c['base_mdt'],format='MEM',outputBounds=bounds,width=W,height=H,resampleAlg='near',srcNodata=-9999,dstNodata=np.nan,outputType=gdal.GDT_Float32,srcSRS='EPSG:31984',dstSRS='EPSG:31984').ReadAsArray().astype(np.float64)
topo=gdal.Warp('',B+'09_raster/MDT/mdt_topo.tif',format='MEM',outputBounds=bounds,width=W,height=H,resampleAlg='cubic',srcNodata=-9999,dstNodata=np.nan,outputType=gdal.GDT_Float32,srcSRS='EPSG:31984',dstSRS='EPSG:31984').ReadAsArray().astype(np.float64)
log('grade comum',W,H,'res',res)
# mascara da area total
def raster_poly(wkts):
    m=gdal.GetDriverByName('MEM').Create('',W,H,1,gdal.GDT_Byte); m.SetGeoTransform(gt); m.SetProjection(wkt)
    ds=ogr.GetDriverByName('Memory').CreateDataSource('m'); l=ds.CreateLayer('l',srs)
    for w in wkts:
        f=ogr.Feature(l.GetLayerDefn()); f.SetGeometry(ogr.CreateGeometryFromWkt(w)); l.CreateFeature(f)
    gdal.RasterizeLayer(m,[1],l,burn_values=[1],options=['ALL_TOUCHED=TRUE']); return m.ReadAsArray().astype(bool)
AREA=raster_poly(c['area_all'])
# 2 limpeza de bordas e picos
def nanmean(a,size):
    v=np.isfinite(a); s=ndi.uniform_filter(np.where(v,a,0),size); n=ndi.uniform_filter(v.astype(float),size); return s/np.maximum(n,1e-9)
def limpa(a,tb,tg,nome):
    v=np.isfinite(a); mloc=nanmean(a,41); dist=ndi.distance_transform_edt(v)*res
    dev=np.abs(a-mloc); rem=v&(dist<=15)&(dev>tb)
    a=a.copy(); a[rem]=np.nan; v=np.isfinite(a)
    v2=ndi.binary_erosion(v,iterations=2,border_value=0); a[v&~v2]=np.nan; v=v2
    lab,n=ndi.label(v); sz=ndi.sum(np.ones_like(lab),lab,range(1,n+1))*res*res
    small=np.isin(lab,np.where(sz<200)[0]+1); a[small]=np.nan
    log(nome,'removidos (borda/pico)',int(rem.sum()),'px | fragmentos <200 m2',int(small.sum()),'px'); return a
base=limpa(base,2.5,10,'Base'); topo=limpa(topo,2.0,8,'Topo')
# 2b picos residuais da Topo revisados pelo autor: removidos e preenchidos com a superficie do entorno (etapa 4)
if c.get('topo_picos'):
    PK=raster_poly(json.load(open(c['topo_picos'])))&np.isfinite(topo); topo[PK]=np.nan
    log('picos da Topo removidos',int(PK.sum()),'px =',round(PK.sum()*res*res),'m2')
vb=np.isfinite(base); vt=np.isfinite(topo)
# 3 degrau: pontos de contato (equidistantes das duas superficies, ate 10 m)
db=ndi.distance_transform_edt(~vb)*res; dt=ndi.distance_transform_edt(~vt)*res
contato=(np.abs(db-dt)<=res)&(db<=10)&(dt<=10)&AREA
yy,xx=np.nonzero(contato); sel=np.arange(0,len(yy),8); yy,xx=yy[sel],xx[sel]
log('pontos de contato',len(yy))
Yb,Xb=np.nonzero(vb); Yt,Xt=np.nonzero(vt)
tb_=cKDTree(np.c_[Yb,Xb]); tt_=cKDTree(np.c_[Yt,Xt])
r=8/res
def plano(tree,Y,X,A,y,x):
    idx=tree.query_ball_point([y,x],r)
    if len(idx)<20: return np.nan
    yi,xi=Y[idx],X[idx]; zi=A[yi,xi]
    M=np.c_[np.ones(len(yi)),yi-y,xi-x]; coef=np.linalg.lstsq(M,zi,rcond=None)[0]; return coef[0]
deg=np.array([plano(tt_,Yt,Xt,topo,y,x)-plano(tb_,Yb,Xb,base,y,x) for y,x in zip(yy,xx)])
ok=np.isfinite(deg); yy,xx,deg=yy[ok],xx[ok],deg[ok]
log('degrau (Topo - Base) antes: media',round(deg.mean(),2),'mediana',round(np.median(deg),2),'p10/p90',np.round(np.percentile(deg,[10,90]),2))
tc=cKDTree(np.c_[yy,xx]); _,nn=tc.query(np.c_[yy,xx],25); degs=np.median(deg[nn],axis=1)
# campo continuo IDW 12 vizinhos, so ate 60 m do contato
dcont=ndi.distance_transform_edt(~contato)*res
zona=(dcont<=60)
qy,qx=np.nonzero(zona); d,i=tc.query(np.c_[qy,qx],12); w=1/np.maximum(d,1)**2
F=np.zeros((H,W)); F[qy,qx]=(w*degs[i]).sum(1)/w.sum(1)
Fm=zona.astype(float); F=ndi.gaussian_filter(F,15/res)/np.maximum(ndi.gaussian_filter(Fm,15/res),1e-9)
peso=np.clip(1-dcont/50,0,1)
topo_a=topo-peso*F/2; base_a=base+peso*F/2
# 4 sobreposicao e lacunas
over=vb&vt
wb=np.where(over,db*0+ndi.distance_transform_edt(vb)*res,0); wt=np.where(over,ndi.distance_transform_edt(vt)*res,0)
Z=np.where(vt,topo_a,np.nan); Z=np.where(vb&~vt,base_a,Z)
Z[over]=(base_a[over]*wb[over]+topo_a[over]*wt[over])/np.maximum(wb[over]+wt[over],1e-9)
uni=vb|vt; cont=ndi.binary_closing(uni,iterations=30)&AREA
lac=cont&~uni
mem=gdal.GetDriverByName('MEM').Create('',W,H,1,gdal.GDT_Float32); mem.SetGeoTransform(gt); bnd=mem.GetRasterBand(1); bnd.SetNoDataValue(-9999)
bnd.WriteArray(np.where(np.isfinite(Z),Z,-9999).astype(np.float32)); gdal.FillNodata(bnd,None,200,0)
Zf=bnd.ReadAsArray().astype(np.float64); Z=np.where(lac,Zf,Z)
# borda externa da area sem dado: preenche tambem (so dentro da area)
ext=AREA&~np.isfinite(Z); Z=np.where(ext,Zf,Z); Z[Zf==-9999]=np.nan
log('lacunas preenchidas internas',round(lac.sum()*res*res/1e4,2),'ha | borda externa',round(ext.sum()*res*res/1e4,2),'ha | sobreposicao',round(over.sum()*res*res/1e4,3),'ha')
# 5 acabamento: media movel 4 m na faixa de 10 m da emenda e nas areas preenchidas
alvo=((dcont<=10)|lac|ext)&np.isfinite(Z)
Zs=nanmean(Z,9); Z=np.where(alvo,Zs,Z); Z[~AREA]=np.nan
# controle
CTL=np.zeros((H,W),np.uint8); CTL[vt]=1; CTL[vb&~vt]=2; CTL[(peso>0)&(vt|vb)]=3; CTL[over]=4; CTL[lac|ext]=5; CTL[~np.isfinite(Z)]=0
def grava(p,a,tipo,nd):
    d=gdal.GetDriverByName('GTiff').Create(p,W,H,1,tipo,['COMPRESS=LZW']); d.SetGeoTransform(gt); d.SetProjection(wkt); b=d.GetRasterBand(1); b.SetNoDataValue(nd); b.WriteArray(a); d=None
grava(OUT+'MDT_unificado_v6_05m.tif',np.where(np.isfinite(Z),Z,-9999).astype(np.float32),gdal.GDT_Float32,-9999)
grava(OUT+'MDT_unificado_v6_controle.tif',CTL,gdal.GDT_Byte,0)
# verificacao
gy,gx=np.gradient(np.where(np.isfinite(Z),Z,np.nan),res); sl=np.hypot(gx,gy)
fx=(dcont<=10)&np.isfinite(sl); rest=(dcont>10)&np.isfinite(sl)&AREA
log('declividade (m/m) faixa da emenda: mediana',round(np.nanmedian(sl[fx]),2),'p99',round(np.nanpercentile(sl[fx],99),2),'| resto: mediana',round(np.nanmedian(sl[rest]),2),'p99',round(np.nanpercentile(sl[rest],99),2))
gdal.Warp(OUT+'MDT_unificado_v6_2m.tif',OUT+'MDT_unificado_v6_05m.tif',outputBounds=(252996,7667462,255232,7669208),xRes=2,yRes=2,resampleAlg='average',srcNodata=-9999,dstNodata=-9999,creationOptions=['COMPRESS=LZW'])
d=gdal.Open(OUT+'MDT_unificado_v6_2m.tif'); a=d.ReadAsArray(); v=a[a!=-9999]
log('MDT 2 m:',d.RasterXSize,d.RasterYSize,'cotas',round(float(v.min()),1),round(float(v.max()),1),'area ha',round(v.size*4/1e4,2))
log('FIM')
