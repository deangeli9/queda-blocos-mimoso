
import numpy as np, os
from osgeo import gdal, ogr
from scipy import ndimage
B='C:/Users/Arthur/Desktop/Mestrado/01_GIS/11_rockyfor3d/'
def rd(p): return gdal.Open(p).ReadAsArray().astype(float)
_rhoP=rd(B+'02_ref_paredao_P95/rockdensity.asc')>0
_dist=ndimage.distance_transform_edt(~_rhoP)*2.0
def setores_mask():
    ds=gdal.Open(B+'02_ref_paredao_P95/dem.asc'); gt=ds.GetGeoTransform()
    mem=gdal.GetDriverByName('MEM').Create('',ds.RasterXSize,ds.RasterYSize,1,gdal.GDT_Byte)
    mem.SetGeoTransform(gt); mem.SetProjection(ds.GetProjection())
    v=ogr.Open('C:/Users/Arthur/Desktop/Mestrado/01_GIS/03_projetos_GIS/qfield_export_hq/minhasreas_risco.shp')
    gdal.RasterizeLayer(mem,[1],v.GetLayer(),burn_values=[1],options=['ALL_TOUCHED=FALSE'])
    return mem.ReadAsArray()>0
SET=setores_mask()
def stats(folder):
    rp=rd(folder+'/Reach_probability.asc'); rp[rp<0]=0
    a=4/1e4
    env=rp>=1.5
    r=dict(total_ha=(rp>0).sum()*a, env_ha=env.sum()*a,
       c1_5=((rp>=1.5)&(rp<5)).sum()*a, c5_10=((rp>=5)&(rp<10)).sum()*a, c10_30=((rp>=10)&(rp<30)).sum()*a, c30=(rp>=30).sum()*a,
       set_env_ha=(env&SET).sum()*a, set_env_pct=100*(env&SET).sum()/SET.sum(),
       dist_p95=np.percentile(_dist[env&~_rhoP],95), dist_max=_dist[env&~_rhoP].max())
    return r, env, rp
def compare(f1,f2):
    r1,e1,p1=stats(f1); r2,e2,p2=stats(f2)
    iou=(e1&e2).sum()/(e1|e2).sum()
    only1=(e1&~e2).sum()*4/1e4; only2=(e2&~e1).sum()*4/1e4
    both=(p1>0)|(p2>0)
    diff=np.abs(p1-p2)[e1|e2]
    return r1,r2,dict(IoU=iou,so_1_ha=only1,so_2_ha=only2,abs_diff_med=np.median(diff),abs_diff_p95=np.percentile(diff,95))
